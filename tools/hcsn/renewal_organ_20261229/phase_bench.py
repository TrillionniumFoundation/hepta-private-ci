"""Reconstruct from a saved 64-word packet. Only aggregate statistics are emitted."""
from pathlib import Path
import os,json,sys
os.environ['CUDA_VISIBLE_DEVICES']=''
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase_core import (Fixed,dct,assign,decode,save_load,block64,check,digest,ELF)
from natural_edit import torch,np,consume,features,dataset,score

def extra(x,mask,y):
    a=x[mask]
    b=y[mask]
    den=float(a@a)
    num=float(b@b)
    return dict(energy_fraction=num/den,cosine=float(a@b)/(num*den)**.5 if num else 0.,
                relative_gain=1.-float((a-b)@(a-b))/den)

@torch.inference_mode()
def exercise(modality,source,weights,inputs,out):
    sound=modality=='speech'
    h=Fixed()
    stem,spec,c=consume(source,weights,modality)
    a,p,metadata=assign(out,modality)
    answer={}
    accepted=True
    for name,data,valid in dataset(inputs,modality,c):
        lat=features(stem,spec,data,valid,modality)
        parent=torch.nn.functional.linear(lat,*spec[2:])
        parent=torch.tanh(parent) if sound else torch.sigmoid(parent)
        initial,errors=score(modality,data,valid,parent)
        x=data.double().numpy()
        mask=valid.numpy()
        initial.update(extra(x,mask,parent.double().numpy()))
        vals={'parent':initial}
        def report(key,y):
            check(y.shape==x.shape and np.isfinite(y).all(),'output')
            result,_=score(modality,data,valid,torch.from_numpy(y),errors)
            result.update(extra(x,mask,y))
            vals[key]=result
        report('zero',np.zeros_like(x))
        report('means',block64(x,modality))
        report('nearest',block64(x,modality,False))
        tag=modality+'_'+name
        packets=save_load(out,tag,main=h.encode(x,p['write']),plain=h.encode(x,p['uncompensated']))
        y=decode(packets['main'],p['read'],modality)
        report('state',y)
        report('no_time_compensation',decode(packets['plain'],p['read'],modality))
        report('wrong_phase',decode(packets['main'],p['read']*((-1.)**np.arange(64))[:,None],modality))
        ref=np.clip((x@a.T)@a,-1. if sound else 0.,1.)
        report('projection',ref)
        err=float(np.max(np.abs(y-ref)))
        check(err<=metadata['rounding_bound']+1e-10,'quantization')
        if sound:
            for n in [512,1024]:
                basis=dct(4096,range(n))
                report('low_'+str(n),np.clip((x@basis.T)@basis,-1.,1.))
        q=vals['state']
        passed=bool(q['global_mse']<min(initial['global_mse'],vals['zero']['global_mse'])
             and q['F']>initial['F'] and q['wins']>q['losses'] and err<=.002
             and (not sound or (q['relative_gain']>=.05 and q['cosine']>.2)))
        if name!='train':accepted=accepted and passed
        answer[name]=dict(scores=vals,max_deviation=err,passed=passed,
                    beats_means=bool(q['global_mse']<vals['means']['global_mse']))
    return dict(modality=modality,parameters=metadata,splits=answer,
                hia_calls=h.calls,active_updates=h.calls*16,passes_registration=accepted)

if __name__=='__main__':
    src,weights,data,save=(Path(k).resolve() for k in sys.argv[1:])
    torch.set_num_threads(3)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    save.mkdir(mode=0o700)
    results=[exercise(k,src,weights,data,save) for k in ('image','speech')]
    print(json.dumps(dict(results=results,backend=ELF,numpy=np.__version__,torch=torch.__version__,
             training_examples_used_for_weights=0,gradient_steps=0,existing_splits=True,
             evaluation_parent_pretrained=True,adopted=False),sort_keys=True,indent=2,allow_nan=False))
