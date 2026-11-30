"""Lossless offline source with exact verified FP32 seeded model states and full data."""
import ast
import base64
import io
import hashlib
import json
import lzma
from pathlib import Path
import sys
import zlib
import numpy as np

REBUILD="""
def regenerate(data,bank):
    from scipy.linalg import solve
    logs=np.log1p(data['train_counts'].astype(float))
    mu=logs.mean((0,1));sd=np.maximum(logs.std((0,1)),.05)
    features,_=encoders(data['train_counts'],mu,sd,bank)
    label=np.eye(20)[data['train_label']]
    for arm in ARMS:
        x=features[arm]
        avg=x.mean(0);s0=np.maximum(x.std(0),1e-5);s1=np.maximum(s0,.05)
        z=(x-avg)/s0;b=label.mean(0)
        w=solve(z.T@z+np.eye(360),z.T@(label-b),assume_a='pos')
        values={'mu':avg,'sd':s1,'w':w*(s1/s0)[:,None],'b':b}
        for key,v in values.items():
            q=arm+'_'+key
            pred=np.ascontiguousarray(v.astype('<f4')).reshape(-1).view('<u4').astype(np.int64)
            suffix=data.pop(q+'_suffix').astype(np.int64)
            corrected=(pred+((suffix-(pred&255)+128)%256-128)).astype('<u4').view('<f4')
            corrected[data.pop(q+'_small_i')]=data.pop(q+'_small_v')
            restored=corrected.reshape(v.shape)
            if sha(restored.tobytes())!=TARGET_SHA[q]:
                raise RuntimeError('Exact seeded tensor reconstruction failed for '+q)
            data[q]=restored
"""

LOADER="""        import lzma
        packed=base64.b85decode(EMBEDDED_DATA)
        if sha(packed)!=EMBEDDED_SHA:raise RuntimeError('Compressed input digest failed')
        data=dict(np.load(io.BytesIO(lzma.decompress(packed))))
        for k in ('train_counts','test_counts'):
            a=data[k].astype(np.uint16)
            a.ravel()[data.pop(k+'_overflow_i')]=data.pop(k+'_overflow_v')
            data[k]=a
        for k,h in INPUT_SHA.items():
            if sha(data[k].tobytes())!=h:raise RuntimeError('Data mismatch '+k)
        regenerate(data,bank)"""

def main():
    root=Path(sys.argv[1]);table=Path(sys.argv[2]).read_bytes()
    dat=dict(np.load(root/'supervision_input.npz'))
    keyset=['train_counts','train_label','test_counts','test_label','test_speaker']+[k+'_reference' for k in ('prices','moments','hard_lif','residual_lif')]
    h=lambda b:hashlib.sha256(b).hexdigest()
    checks={k:h(dat[k].tobytes()) for k in keyset};heads={};encoded={}
    for k in keyset:
        v=dat[k]
        if k.endswith('_counts'):
            encoded[k]=np.minimum(v,255).astype('u1');idx=np.flatnonzero(v.ravel()>255)
            encoded[k+'_overflow_i']=idx.astype('i4');encoded[k+'_overflow_v']=v.ravel()[idx]
        else:encoded[k]=v
    for a in ('prices','moments','hard_lif','residual_lif'):
        sd=dat[a+'_sd'];snew=np.maximum(sd,.05)
        values={'mu':dat[a+'_mu'],'sd':snew,'w':dat[a+'_w']*(snew/sd)[:,None],'b':dat[a+'_b']}
        for field,v in values.items():
            k=a+'_'+field;v=np.ascontiguousarray(v.astype('<f4'));heads[k]=h(v.tobytes())
            flat=v.reshape(-1);ids=np.flatnonzero(abs(flat)<1e-7)
            encoded[k+'_small_i']=ids.astype('<u2');encoded[k+'_small_v']=flat[ids]
            encoded[k+'_suffix']=(flat.view('<u4')&255).astype('u1')
    buf=io.BytesIO();np.savez(buf,**encoded)
    packed=lzma.compress(buf.getvalue(),preset=7)
    main_src=(root/'supervised.py').read_text()
    old="        source=base64.b64decode(EMBEDDED_DATA);assert sha(source)==EMBEDDED_SHA\n        data=dict(np.load(io.BytesIO(source)))"
    assert old in main_src;main_src=main_src.replace(old,LOADER)
    defs=(root/'shd.py').read_text()
    funcs=[ast.get_source_segment(defs,n) for n in ast.parse(defs).body if isinstance(n,ast.FunctionDef) and n.name in ('reduce_time','encoders')]
    helpers='from scipy.special import expit\nfrom time import perf_counter\n'+'\n\n'.join(funcs)+'\n'+REBUILD
    footer=helpers+'\nEMBEDDED_BANK='+repr(base64.b64encode(zlib.compress(table,9)).decode())+'\n'
    footer+='EMBEDDED_DATA='+repr(base64.b85encode(packed).decode())+'\nEMBEDDED_SHA='+repr(h(packed))+'\nINPUT_SHA='+repr(checks)+'\nTARGET_SHA='+repr(heads)+'\n\n'
    src=main_src.replace("if __name__=='__main__':",footer+"if __name__=='__main__':")
    dest=root/'compact_execution.py';dest.write_text(src)
    info={'payload':len(packed),'source_bytes':dest.stat().st_size,'source_sha256':h(dest.read_bytes()),'inputs':checks,'actual_fp32_tensors':heads}
    (root/'compact_receipt.json').write_text(json.dumps(info,indent=2)+'\n')
    print({k:v for k,v in info.items() if k not in ('inputs','actual_fp32_tensors')})


if __name__=='__main__':main()
