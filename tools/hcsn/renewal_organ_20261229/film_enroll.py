"""Training questions only. Assemble a role memory for all 521 templates."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_predict import Roles,project,body,read,check,file
from film_ear import mm,slot,key,number,audio
from film_gallery import gallery,prepare,candidates,domain
from film_seek import Search,frames
from film_role_audio import encode,MODES,short,contexts
from film_context import Context
from theta20_native import Native
BASE=288
N=598
PINS={'train_questions.jsonl':'9cae24a2cf10b6cc25524013aeb1ab96443a8e21d3257360dbda7607385845c7','train.npz':'56065071a22c6a51359dd03a8c3930b590348b4cd611a56babc312be6fc45a42'}
def raw(folder):
    with np.load(folder/'train.npz',allow_pickle=False) as z:
        check(len(z.files)==N,'extent')
        clips=[z['row_%06d'%i]for i in range(N)]
    check(all(x.ndim==2 and x.shape[1]==20 and x.dtype.kind=='f'
        and 4<=len(x)<=4096 and np.isfinite(x).all()for x in clips),'MFCC')
    return clips
def roles(folder,proj,dictionary):
    check(all(file(folder/k)==v for k,v in PINS.items()),'training pins')
    check(file(dictionary)=='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661','dict')
    check(body()[0]=='755e84ff50a49a58d370d2e0de679135182941cb1024a0a20aa8f509e541a7c4','fixed')
    names=[s.split('\t')[1] for s in dictionary.read_text().splitlines()]
    lookup={v:i for i,v in enumerate(names)}
    model=Roles(read(proj,'vanilla_train_templates.txt'),(HERE/'film_routes.txt').read_text(),HERE/'weights'/'mq_synapse.json')
    pairs=[project(json.loads(q)) for q in (folder/'train_questions.jsonl').read_text().splitlines()]
    subjects,forms=zip(*pairs)
    match=np.array([lookup[s] for s in subjects],dtype='i4')
    codes=[None]+sorted(set(model.exact.values()))
    bank=mm.Parent({},mm.CarryNative())
    for i,t in enumerate(forms,1):slot(bank,(key(i),'P123'),codes.index(model.exact[t]))
    labels=[codes[number(bank.get((key(j+1),'P123')))] for j in range(N)]
    check(len(forms)==N and labels==[model.exact[t] for t in forms],'replay')
    check(len(set(forms[:BASE]))==211 and set(forms)==set(model.exact) and len(set(forms))==521,'coverage')
    check(len(set(labels[:BASE]))==45 and len(set(labels))==49,'roles')
    allowed=domain(proj,names)
    check(all(y[0] in allowed[x] for x,y in zip(match,labels)),'domain')
    return names,labels,forms,match,allowed,bank.fingerprint()
def views(native,sounds):
    inp=[prepare(x)for x in sounds]
    return {m:encode(m,inp,native) for m in MODES}
def locate(search,questions,anchors,match):
    d,a,b=search.score(frames(questions,1),frames(anchors,1),.16,match[:,None])
    return np.column_stack((d[:,0],a[:,0],b[:,0]))
def arrays(emissions,bank,subset,locations):
    ctx=Context()
    obs={}
    for k in MODES:
        obs[k]=contexts(ctx,emissions[k],bank[k],subset,{'located':locations[k]})
    mix=obs['raw']*np.float32(.5)
    for k in ('renewal','theta'):mix+=np.float32(.25)*obs[k]
    return dict(raw=obs['raw'],mixed=mix)
def enroll(folder,proj,dictionary,archive,elf,initial,out):
    start=time.monotonic()
    names,labels,forms,match,domain_list,tag=roles(folder,proj,dictionary)
    sounds=raw(folder)
    check([json.loads(q)for q in (folder/'train_questions.jsonl').read_bytes().splitlines()[:BASE]]==
        [json.loads(q)for q in (initial/'train_questions.jsonl').read_bytes().splitlines()],'old forms')
    check(all(np.array_equal(x,y) for x,y in zip(sounds[:BASE],audio(initial,'train.npz'),strict=True)),'old bank')
    words,voice=gallery((archive,dictionary))
    check(words==names,'dictionary order')
    native=Native(elf)
    bank=views(native,sounds)
    targets=[prepare(x)for x in voice]
    subset=short(candidates(Search(),bank['raw'],targets))
    anchors=views(native,[voice[j]for j in match])
    seek=Search()
    loc={m:locate(seek,bank[m],anchors[m],np.arange(N,dtype='i4')) for m in MODES}
    costs=arrays(bank,bank,subset,loc)
    sizes=[len(s) for s in sounds]
    digest=lambda v:sha256(v.tobytes()).hexdigest()
    with out.open('xb') as w:
        np.savez(w,**subset,**costs,**{'loc_'+k:v for k,v in loc.items()})
    return dict(source=file(Path(__file__)),files=PINS,counts=[N,len(set(forms)),len(set(labels))],
        sizes=[min(sizes),max(sizes)],entity_bank=len(targets),candidate16=int((subset['ids']==match[:,None]).sum()),
        tags=tag,anchors={m:digest(loc[m])for m in MODES},theta=native.invocations,
        cost={k:digest(v)for k,v in costs.items()},snapshot=file(out),seconds=time.monotonic()-start)
if __name__=='__main__':print(json.dumps(enroll(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
