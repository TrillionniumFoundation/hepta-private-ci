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


SHDFUNCS="def reduce_time(a):\n    return a.reshape(len(a),6,8,20,3).mean(2).reshape(len(a),360)\n\ndef encoders(counts,mu,sd,bank):\n    tim={};start=perf_counter()\n    x=np.log1p(counts.astype(float));drive=2*np.tanh((x-mu)/sd)\n    tim['shared_wall_drive']=perf_counter()-start\n    start=perf_counter();c=counts.astype(float)\n    feats={'raw':reduce_time(np.stack([x,np.sqrt(c),c>0],-1))}\n    tim['raw']=perf_counter()-start\n    start=perf_counter();theta=np.array([.75,1.,1.25]);v=np.zeros((len(c),20,3))\n    hard=np.empty((*c.shape,3));mem=np.empty_like(hard)\n    for t,current in enumerate(expit(drive).transpose(1,0,2)):\n        v=.8*v+current[...,None]\n        spike=v>=theta\n        v=v-spike*theta\n        hard[:,t]=spike\n        mem[:,t]=spike+.25*np.tanh(v/theta)\n    feats['hard_lif']=reduce_time(hard);feats['residual_lif']=reduce_time(mem)\n    tim['joint_lif_and_membrane']=perf_counter()-start\n    lif_rates=hard.mean((0,1,2));del hard,mem\n    start=perf_counter()\n    table=np.asarray(bank['table']);features=np.asarray(bank['features'])\n    delta=np.diff(table,axis=0);temp={k:[] for k in ('prices','moments','static')}\n    err=0.;firing=0.;num=0;minimum=1.\n    for lo in range(0,len(c),64):\n        z=drive[lo:lo+64]\n        state=np.zeros((len(z),20,6));state[...,2]=1\n        sums={k:np.zeros((len(z),6,20,3)) for k in temp}\n        for t in range(48):\n            pos=(z[:,t]+2)*16;idx=np.minimum(pos.astype(int),63)\n            ker=table[idx]+(pos-idx)[...,None,None]*delta[idx]\n            state=np.einsum('nbi,nbij->nbj',state,ker)\n            err=max(err,float(np.max(abs(state.sum(-1)-1))))\n            minimum=min(minimum,float(state.min()))\n            firing+=state[...,5].sum();num+=state[...,5].size\n            sums['prices'][:,t//8]+=state@features[0]\n            sums['moments'][:,t//8]+=state@features[1]\n            sums['static'][:,t//8]+=ker[...,2,:]@features[0]\n        for k in sums:\n            temp[k].append((sums[k]/8).reshape(len(z),360))\n    for k in temp:feats[k]=np.concatenate(temp[k])\n    tim['joint_financial_moments_static']=perf_counter()-start\n    assert err<1e-12 and minimum>=-1e-13\n    return feats,dict(seconds=tim,lif_firing_rate=lif_rates.tolist(),mean_absorbed_mass=firing/num,mass_conservation_error=err,min_entry=minimum)"
def local_staging():
    import ast
    original=Path('/tmp/hcsn_digits_81306/shd_supervised_81306_ca320027.py').read_text()
    vals={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(original).body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','') in ('EMBEDDED_BANK','EMBEDDED_DATA')}
    root=Path('/tmp/hcsn_digits_81306/shd_compact_rebuild')
    root.mkdir(exist_ok=True)
    (root/'supervised.py').write_text(original[:original.index('EMBEDDED_BANK=')]+original[original.index("if __name__=='__main__':"):])
    (root/'supervision_input.npz').write_bytes(base64.b64decode(vals['EMBEDDED_DATA']))
    (root/'table.json').write_bytes(zlib.decompress(base64.b64decode(vals['EMBEDDED_BANK'])))
    (root/'shd.py').write_text(SHDFUNCS)
    sys.argv=['compact_cloud',str(root),str(root/'table.json')]
    main()

if __name__=='__main__': local_staging()
