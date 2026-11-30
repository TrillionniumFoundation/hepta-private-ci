"""Load the sealed bilateral COCO towers using only the files in this repository."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from bilateral import lift
from equity_memory import LocalEquityReadout
from groups import ViewUnion

HERE=Path(__file__).resolve().parent
ORIGINAL=HERE.parents[1]/'hcsn_prospective_walls_20261130/coco_pairs'


class PairedImageReadout(nn.Module):
    def __init__(self,cells,assignment,enabled):
        super().__init__()
        self.cells=cells
        self.register_buffer('assignment',assignment)
        self.register_buffer('enabled',enabled)

    def forward(self,key):
        y=torch.nn.functional.normalize(self.cells.cells.parent(key))
        gates=(self.cells.gates(key)@self.assignment)*self.enabled
        return lift(y,gates,True)


class PairedTextReadout(nn.Module):
    def __init__(self,layer,gates,enabled):
        super().__init__()
        self.layer=layer
        self.gates=gates
        self.register_buffer('enabled',enabled)

    def forward(self,key):
        y=torch.nn.functional.normalize(self.layer(key))
        return lift(y,self.gates.gates(y)*self.enabled,False)


def array_archive(path,checksum):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=checksum:
        raise ValueError(f'{path.name} does not match the sealed state')
    with np.load(path,allow_pickle=False) as data:
        return {k:torch.from_numpy(data[k].copy()) for k in data.files}


def load_bilateral(seed=17):
    """Return a PyTorch Pair taking original 16x12 descriptors and padded caption ids."""
    if seed not in (17,41,73):
        raise ValueError('available checkpoint seeds are 17, 41 and 73')
    sys.path.insert(0,str(ORIGINAL))
    from save_models import load_model
    pack=ORIGINAL/'checkpoints.pt'
    if hashlib.sha256(pack.read_bytes()).hexdigest()!='6c7a317a788fc7a748cfcb433fa3d092fdc92b7e3a660b4cafd0ead7e4582496':
        raise ValueError('original COCO tower archive checksum mismatch')
    pair=load_model(pack,'price',seed)
    report=json.loads((HERE/'bilateral_results.json').read_text())
    image=array_archive(HERE/'group_weights.npz',report['image_state_sha'])
    text=array_archive(HERE/'bilateral_weights.npz',report['weights_sha'])
    raw=json.loads((HERE/'results.json').read_text())
    curve=array_archive(HERE/'compact_weights.npz',raw['weights_sha'])['curve']
    directions=text[f'{seed}_text_center']
    radius=text[f'{seed}_text_radius']
    enabled=radius>0
    assignment=nn.functional.one_hot(text[f'{seed}_class'],num_classes=len(directions)).float()
    cells=ViewUnion(pair.img.readout,image[f'{seed}_center'],image[f'{seed}_radius'],image[f'{seed}_dir'],curve,'equity')
    pair.img.readout=PairedImageReadout(cells,assignment,enabled)
    gates=LocalEquityReadout(nn.Identity(),directions,torch.where(enabled,radius,torch.ones_like(radius)),torch.empty(0),curve,'equity')
    pair.txt.readout=PairedTextReadout(pair.txt.readout,gates,enabled)
    return pair.eval()
