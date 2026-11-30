"""Package the selected weights. Deterministic immutable price tables are stored once."""
import argparse
import hashlib
import json
from pathlib import Path
import torch
from binding import binding,validate, ARM_SET,SEED_SET
from model import Pair
ROOT=Path(__file__).resolve().parent

def pack():
    work=ROOT/'working';expected=binding();quotes=json.loads((ROOT/'quotes.json').read_text())
    meta=json.loads((ROOT/'source.json').read_text());states={};constants={};provenance={}
    for arm in ARM_SET:
        for seed in SEED_SET:
            key=f'{arm}-{seed}';folder=work/key;sealed=validate(folder,arm,seed,expected)
            trained=torch.load(folder/'selected.pt',weights_only=True,map_location='cpu')
            fresh=Pair(arm,meta['vocab'],quotes);fresh.load_state_dict(trained)
            shared=set(dict(fresh.named_buffers()))
            state={k:v.cpu() for k,v in trained.items() if k not in shared}
            for k in shared:
                if k in constants and not torch.equal(constants[k],trained[k]):raise ValueError('inconsistent reusable buffer')
                constants[k]=trained[k]
            restored=Pair(arm,meta['vocab'],quotes);restored.load_state_dict({**state,**{k:constants[k] for k in shared}})
            if not all(torch.equal(v,restored.state_dict()[k]) for k,v in trained.items()):raise ValueError('restored state differs')
            states[key]=state;provenance[key]={'arm':arm,'seed':seed,'step':sealed['selected'],'raw_weights_sha256':sealed['selected_sha256']}
    dst=ROOT/'checkpoints.pt';torch.save(dict(format=1,weights=states,shared=constants,selected=provenance,quotes=quotes,vocab=meta['vocab']),dst)
    print(dst.stat().st_size,hashlib.sha256(dst.read_bytes()).hexdigest())


def load_model(file,arm,seed):
    bank=torch.load(file,weights_only=True,map_location='cpu');key=f'{arm}-{seed}'
    model=Pair(arm,bank['vocab'],bank['quotes'])
    shared={k:bank['shared'][k] for k in dict(model.named_buffers())}
    model.load_state_dict({**bank['weights'][key],**shared});return model.eval()

if __name__=='__main__':
    torch.set_num_threads(1);pack()
