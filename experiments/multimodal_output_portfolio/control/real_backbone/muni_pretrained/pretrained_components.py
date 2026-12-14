"""Pinned upstream MUNI feature components; unchanged class/function AST bodies.
This loader avoids unrelated Gemma/rendering package imports. It is not a
replacement MUNI implementation or a full official-environment installation.
"""
import ast,collections,hashlib,math
from functools import partial
from itertools import repeat
from pathlib import Path
from typing import Optional,Type,Union,Tuple
import numpy as np
import torch
from torch import nn
BLOBS={
 "MUNI_LICENSE":"70b25de0fad24f73b6163614dc64a7183f25495f",
 "mlp.py":"78250faa1392b28dc4f49c034592a083459ddccb",
 "transformer.py":"493b1dfc93b63dae8d1232e79aaac3177430a743",
 "encoder.py":"bb535df23e50cec6a47790c6ff4afa65b5ac531e",
 "decoder.py":"caa922c30c2974b2cb6eeae9a78b4560d38f8630",
 "timm_mlp.py":"9523ee1631fef14e27d9395ffaf17970e888f4bd",
 "timm_helpers.py":"d2202b2aaf62eb25dc75a6dfd9dc9d09582d8a89",
 "TIMM_LICENSE":"4336819097f8777b9ca64ebe49bc0bc77ae3c5f5",
}
def load_components(folder):
 folder=Path(folder)
 space=dict(torch=torch,nn=nn,np=np,math=math,partial=partial,repeat=repeat,
  collections=collections,Optional=Optional,Type=Type,Union=Union,Tuple=Tuple)
 for name,expected in BLOBS.items():
  data=(folder/name).read_bytes()
  actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
  if actual!=expected: raise AssertionError("Pinned source identity: "+name)
 selections=[
  ("timm_helpers.py",["_ntuple"]),
  ("timm_mlp.py",["Mlp"]),
  ("transformer.py",["modulate","zero_module","TimestepEmbedder","LabelEmbedder"]),
  ("mlp.py",["MLPFlowBlock","MLPFlowFinalLayer","MLPFlowDenoiser"]),
  ("encoder.py",["_ResBlockNoTime","ResidualMLPFlatEncoder"]),
  ("decoder.py",["MLPFeatureDecoder"]),
 ]
 receipts={}
 for filename,names in selections:
  tree=ast.parse((folder/filename).read_text())
  nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
  if [n.name for n in nodes]!=names: raise AssertionError("Definition order: "+filename)
  selected=ast.Module(body=nodes,type_ignores=[])
  receipts[filename]=hashlib.sha256(ast.dump(selected,include_attributes=False).encode()).hexdigest()
  exec(compile(ast.fix_missing_locations(selected),str(folder/filename),"exec"),space)
  if filename=="timm_helpers.py": space["to_2tuple"]=space["_ntuple"](2)
 return space,receipts

def feature_models(space):
 """Exact relevant module settings from the pinned MUNI image_text_audio base."""
 with torch.device("meta"):
  models={m+"_encoder_net":space["ResidualMLPFlatEncoder"](feat_dim=768,latent_dim=1536,
       hidden_dim=2048,num_blocks=3,dropout=.1) for m in ("text","image","audio")}
  models["prior_net"]=space["MLPFlowDenoiser"](token_dim=768,hidden_size=768,depth=6,
        num_classes=1,label_drop_prob=0.,context_dim=None)
  models["image_decoder_net"]=space["MLPFlowDenoiser"](token_dim=768,hidden_size=768,depth=10,
        num_classes=1,label_drop_prob=0.,context_dim=768,context_memory_slots=1,
        context_drop_prob=.1,dropout=.1)
  models["audio_decoder_net"]=space["MLPFeatureDecoder"](feat_dim=768,hidden_size=768,depth=6,
        context_dim=768,context_memory_slots=1,dropout=.1)
 return models
