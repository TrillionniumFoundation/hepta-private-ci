"""Produce and cold-verify the complete from-scratch, 1,024-step-equivalent HCSN state."""
import argparse
import gzip
import hashlib
import io
import json
import time
from pathlib import Path
import numpy as np
import torch
from compiler import ROOT,Model,collection,counts_at,log_table,program,code_error,forward_metric

def digest(b):return hashlib.sha256(b).hexdigest()
def execute(data,mode):
    torch.set_num_threads(1);table=json.loads((ROOT.parent/'tables.json').read_text())
    start=time.perf_counter();d=collection(data);loaded=time.perf_counter()
    f=ROOT/'full-1024.pt.gz';count_path=ROOT/'counts-1024.npz';record_path=ROOT/'checkpoint.json'
    if mode=='create':
        slot=counts_at(d['train'],{1024})[1024];v=slot['counts'];encoded=time.perf_counter()
        np.savez_compressed(count_path,counts=v)
        m=program(log_table(v),table);written=time.perf_counter();buf=io.BytesIO();torch.save(m.state_dict(),buf)
        original=buf.getvalue();f.write_bytes(gzip.compress(original,compresslevel=6,mtime=0))
        base=dict(weights=int(sum(q.numel() for q in m.parameters())),nonzero_slots=sum(int((q!=0).sum()) for q in m.parameters()),uncompressed_bytes=len(original),compressed_bytes=f.stat().st_size,compressed_sha256=digest(f.read_bytes()),decompressed_sha256=digest(original),counts_sha256=digest(count_path.read_bytes()),train_indices_sha256=slot['sha'],corpus_read_seconds=loaded-start,count_and_scan_seconds=encoded-loaded,construct_weights_seconds=written-encoded,serialize_and_compress_seconds=time.perf_counter()-written)
        record_path.write_text(json.dumps(base,indent=2)+'\n')
    else:
        base=json.loads(record_path.read_text());blob=f.read_bytes();assert digest(blob)==base['compressed_sha256'];original=gzip.decompress(blob);assert digest(original)==base['decompressed_sha256']
        check=counts_at(d['train'],{1024})[1024]['counts']
        assert digest(count_path.read_bytes())==base['counts_sha256'] and np.array_equal(check,np.load(count_path)['counts'])
        m=Model('full',table);m.load_state_dict(torch.load(io.BytesIO(original),weights_only=True,map_location='cpu'))
        logp=log_table(check);err,port=code_error(m,logp);assert err<1e-4
        r=json.loads((ROOT/'initial.json').read_text())['steps']['1024'];pd={}
        for name in ('validation','test'):
            rows=d[name][torch.linspace(0,len(d[name])-1,512).round().long().numpy()]
            g=forward_metric(m,rows);delta=max(abs(a-b) for a,b in zip(g['per_block_bpb'],r['panel_network'][name]['per_block_bpb'],strict=True));assert delta==0
            pd[name]=dict(bpb=g['bpb'],per_block_difference=delta)
        x=dict(complete_weights=base['weights'],actual_log_probability_error=err,maximum_hidden_identity_error=port,panels=pd,cold_reload_and_evaluation_seconds=time.perf_counter()-start)
        (ROOT/'cold.json').write_text(json.dumps(x,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('data',type=Path);p.add_argument('mode',choices=['create','check']);a=p.parse_args();execute(a.data,a.mode)
