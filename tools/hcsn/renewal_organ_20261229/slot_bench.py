"""Evaluate the precommitted frame-local winner under the same 64-word terminal budget."""
from pathlib import Path
import json,sys,os
os.environ['CUDA_VISIBLE_DEVICES']=''
sys.path.insert(0,str(Path(__file__).resolve().parent))
from slot_core import (np,check,choose,Slots,decode,unpack,frame_words,QUIET,BASE,synthetic,
                       synth,save_load,dct,digest)
from phase_bench import consume,features,score,dataset,extra,torch
from phase_core import ELF,block64,design,Fixed,weights

@torch.inference_mode()
def run(src,parent,raw,dest):
    stem,spec,conf=consume(src,parent,'speech')
    basis=save_load(dest,'frame',matrix=dct(64,range(64)))['matrix']
    old,t=design('speech')
    oldwrite,gain=weights(old,t)
    control=Fixed()
    world=Slots()
    results={}
    passes=True
    for name,data,valid in dataset(raw,'speech',conf):
        x=data.double().numpy()
        mask=valid.numpy()
        h=features(stem,spec,data,valid,'speech')
        y0=torch.tanh(torch.nn.functional.linear(h,*spec[2:]))
        p,errors=score('speech',data,valid,y0)
        p.update(extra(x,mask,y0.double().numpy()))
        details={'parent':p}
        quiet=(x*x*mask).sum(1)
        def measure(key,y):
            q,_=score('speech',data,valid,torch.from_numpy(y),errors)
            q.update(extra(x,mask,y))
            q.update(worse_than_silence=int((((x-y)**2*mask).sum(1)>quiet).sum()))
            details[key]=q
        boundary=save_load(dest,name,b=world.encode(x,basis))['b']
        y=decode(boundary,basis)
        measure('state',y)
        k,a=choose(x.reshape(-1,64,64),basis)
        reference=synth(k,a,basis)
        measure('ideal',reference)
        direct=frame_words(a,k)
        check(np.array_equal(boundary,direct),'direct comparison')
        measure('direct',decode(direct,basis))
        alt=boundary.copy()
        alt[:,::8]=QUIET
        measure('erase_one_in_eight',decode(alt,basis))
        measure('swap_adjacent',decode(boundary.reshape(-1,32,2)[:,:,::-1].reshape(-1,64),basis))
        ix,m=unpack(boundary)
        measure('wrong_address',synth((ix+1)%64,m,basis))
        measure('reverse_sign',-y)
        measure('means',block64(x,'speech'))
        v=x.reshape(-1,64,64)@basis[2]
        measure('fixed_bin_two',decode(frame_words(v,np.full(v.shape,2,dtype=np.int64)),basis))
        measure('zero',np.zeros_like(x))
        narrow=control.encode(x,oldwrite)
        measure('previous',np.clip((narrow/2**24-7/16)@(old*gain),-1.,1.))
        for n in (512,1024):
            f=dct(4096,range(n))
            measure('low_'+str(n),np.clip((x@f.T)@f,-1.,1.))
        e=float(np.max(np.abs(y-reference)))
        q=details['state']
        win=bool(q['global_mse']<min(details[n]['global_mse'] for n in ['parent','zero','means','previous'])
             and q['F']>p['F'] and q['wins']>q['losses'] and q['relative_gain']>=.05 and q['cosine']>.2
             and not q['worse_than_silence'] and e<=.00003)
        if name!='train':passes=passes and win
        results[name]=dict(scores=details,max_deviation=e,passed=win)
    return dict(modality='speech',parameters=digest(basis),splits=results,hia_calls=world.calls,
        control_hia_calls=control.calls,passes_registration=passes)

if __name__=='__main__':
    src,parent,data,save=(Path(k).resolve() for k in sys.argv[1:])
    torch.set_num_threads(3)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    save.mkdir(mode=0o700)
    print(json.dumps(dict(results=[run(src,parent,data,save)],synthetic=synthetic(),backend=ELF,
        numpy=np.__version__,torch=torch.__version__,training_examples_used_for_weights=0,
        gradient_steps=0,existing_splits=True,evaluation_parent_pretrained=True,
        adopted=False),sort_keys=True,indent=2,allow_nan=False))
