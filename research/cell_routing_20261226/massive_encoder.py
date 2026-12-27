"""Fixed multilingual E5 control. Data-only checkpoint with explicit mask and local eager BERT."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from time import perf_counter_ns as now
import zlib

import numpy as np

from massive_capture import PANEL,TEXT,TOTAL,project
from massive_panel import body,require

MODEL = "intfloat/multilingual-e5-small"
VERSION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
FILES = {
    "tokenizer.json":"0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    "tokenizer_config.json":"a1d6bc8734a6f635dc158508bef000f8e2e5a759c7d92f984b2c86e5ff53425b",
    "special_tokens_map.json":"d05497f1da52c5e09554c0cd874037a083e1dc1b9cfd48034d1c717f1afc07a7",
    "model.safetensors":"1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477",
    "config.json":"69137736cab8b8903a07fe8afaafdda25aac55415a12a55d1bffa9f581abf959",
}


def load(src):
    for name,h in FILES.items():
        require(sha256((src/name).read_bytes()).hexdigest()==h,"model file")
    os.environ.update(HF_HUB_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",TRANSFORMERS_OFFLINE="1")
    import torch
    import transformers
    from transformers import BertModel
    from tokenizers import Tokenizer
    torch.set_num_threads(1)
    model,info = BertModel.from_pretrained(str(src),local_files_only=True,use_safetensors=True,
                                          attn_implementation="eager",output_loading_info=True)
    require(not info["missing_keys"] and not info["mismatched_keys"] and not info["error_msgs"]
            and set(info["unexpected_keys"])<={"embeddings.position_ids"},"tensor inventory")
    model.eval()
    tokenizer = Tokenizer.from_file(str(src/"tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    require([tokenizer.token_to_id(a) for a in ["<s>","<pad>","</s>"]]==[0,1,2],"tokens")
    return model,tokenizer,[torch.__version__,transformers.__version__,np.__version__]


def embed(texts,network,tok):
    import torch
    codes = [e.ids for e in tok.encode_batch(["query: "+s for s in texts])]
    require(all(len(v)<=512 and v[0]==0 and v[-1]==2 and 1 not in v for v in codes),"tokens")
    def group(rows):
        width = max(map(len,rows))
        ids = torch.tensor([v+[1]*(width-len(v)) for v in rows],dtype=torch.long)
        mask = ids.ne(1).long()
        require([len(v) for v in rows]==mask.sum(1).tolist(),"mask")
        with torch.inference_mode():
            h = network(input_ids=ids,attention_mask=mask).last_hidden_state
            pooled = (h*mask.unsqueeze(-1)).sum(dim=1)/mask.sum(dim=1,keepdim=True)
            value = torch.nn.functional.normalize(pooled,p=2,dim=1)
        return value.double().numpy()
    # Compute training, development and evaluation batches separately.
    from massive_capture import N
    out = []
    start = now()
    for a,b in [(0,N),(N,N+472),(N+472,TOTAL)]:
        for i in range(a,b,32):
            out.append(group(codes[i:min(i+32,b)]))
        print("encoded",b,flush=True)
    elapsed = now()-start
    matrix = np.vstack(out)
    require(matrix.shape==(TOTAL,384) and np.max(abs(np.linalg.norm(matrix,axis=1)-1))<1e-5,"embedding")
    indices = [0,1,7,31,711,712,891,1183,1184,1359,1674,2301,3017,3503]
    errors = [float(np.max(np.abs(group([codes[i]])[0]-matrix[i]))) for i in indices]
    require(max(errors)<1e-5,"single vs batch")
    return matrix,dict(tokens=sha256(body(codes)).hexdigest(),count=sum(map(len,codes)),
                       maximum=max(map(len,codes)),isolated=errors,elapsed=elapsed)


def run(folder,src):
    catalog = (src/"massive_panel.json").read_bytes()
    phrases = (src/"local_text93.json").read_bytes()
    require(sha256(catalog).hexdigest()==PANEL and sha256(phrases).hexdigest()==TEXT,"inputs")
    texts = json.loads(phrases)
    network,tok,versions = load(folder)
    matrix,info = embed(texts,network,tok)
    t = now()
    x,values = project(matrix)
    elapsed = now()-t
    raw = x.tobytes()
    pkg = zlib.compress(raw,9)
    name = "massive_e_features.z"
    with (src/name).open("xb") as f:
        f.write(pkg)
    r = dict(file=name,shape=list(x.shape),stored_bytes=len(pkg),
             stored_sha256=sha256(pkg).hexdigest(),unpacked_sha256=sha256(raw).hexdigest())
    record = dict(key="e",panel=PANEL,source=VERSION,model=MODEL,versions=versions,
                  profile=info,features=values,compression_ns=elapsed,streams=dict(features=r))
    data = body(record)+b"\n"
    with (src/"massive_e.json").open("xb") as f:
        f.write(data)
    print("massive_e.json",len(data),sha256(data).hexdigest(),flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
