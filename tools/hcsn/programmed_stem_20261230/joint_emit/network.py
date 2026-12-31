"""Rebuild the programmed child and run both pages through the entire network."""
from pathlib import Path
import json,sys,argparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from consume import np,check,digest
from control import read,K,project
from arithmetic import dense
PIN=json.loads((D/'FIELDS.json').read_bytes())
CLOCK=json.loads((D.parent/'joint_books/RESULTS.json').read_bytes())['control']

def install(pft,outdir):
    from edit import build
    outdir.mkdir(exist_ok=False)
    def take(i,w,meta,seen,page):
        check(meta==PIN['versions'][i-5],'declaration')
        with (outdir/(str(i)+'.f32')).open('xb') as fp:fp.write(w.tobytes())
    check(build(pft,take)==PIN,'construction')
    _,w,_,rec=read()
    check(rec==CLOCK,'clock')
    with (outdir/'34.f32').open('xb') as fp:fp.write(w.tobytes())

def remodel(folder):
    import arithmetic,types
    (obj,hashes),clk,_,info=read()
    m,b,q,inv,c=obj
    pin=PIN['versions'][1]
    # Threading changes reduction order in diagnostics. Preserve every weight and recovered bit pin.
    check(info.keys()==CLOCK.keys() and m['target']==PIN['previous'],'backbone')
    for k,v in info.items():
        if k not in ('minimum','scores','norm'):check(v==CLOCK[k],'backbone '+k)
    check(info['minimum']>.9 and abs(info['norm']-CLOCK['norm'])<1e-12,'projection gate')
    check((folder/'34.f32').read_bytes()==clk.tobytes(),'clock file')
    data=(folder/'6.f32').read_bytes()
    check(digest(data)==pin['matrix'],'reader file')
    def supply(_,shape):
        check(shape==(2560,2560),'matrix')
        return np.frombuffer(data,'<f4').reshape(shape)
    probe=types.FunctionType(project.__code__,dict(project.__globals__,tensor=supply))
    b[37].fill(0)
    _,score=probe(obj,None,37)
    b[37]=score>0
    check(K.sha(b[37])==pin['page'] and K.sha(b)==pin['target'],'target')
    w,_=project(obj,None,37)
    check(w.tobytes()==data,'consistent expansion')
    m.update(edition='epc6',parent_target=m['target'],target=pin['target'],adapter='direct-bank-10-epc')
    hashes['blocks.37.out.weight']=pin['matrix']
    return obj,hashes

def test(folder,tag):
    obj,hashes=remodel(folder)
    m,b,q,inv,c=obj
    check(tag in (34,37),'tag')
    rows=np.arange(64*20)
    group=rows//20
    sample=128*rows+(53*group+31*(rows%20)+97)%128
    add=(group!=34)&(group!=37)&(rows%2==int(tag==37))
    ids=np.r_[tag*2560+np.arange(2560),sample[add]].astype('<i8')
    check(len(ids)==len(np.unique(ids))==3180,'sample')
    y=dense(obj,None,ids)
    seen=(y[:2560]>0).astype('u1')
    ok=ids<38*2560
    err=int(((y[ok]>0)!=b.reshape(-1,28)[ids[ok]]).sum())
    lo=float(abs(y[ok]).min())
    hi=float(abs(y[~ok]).max())
    check(lo>.9 and hi<.01 and err==0,'scores')
    pin=PIN['versions'][1] if tag==37 else CLOCK
    check(K.sha(seen)==pin['page'],'page')
    file=folder/(str(tag)+'.dense')
    if file.exists():check(file.read_bytes()==seen.tobytes(),'previous')
    else:
        with file.open('xb') as f:f.write(seen.tobytes())
    return dict(tag=tag,matrix=pin['matrix'],target=m['target'],ids=K.sha(ids),read=K.sha(seen),
                scores=K.sha(y),valid=int(ok.sum()),invalid=int((~ok).sum()),errors=err,minimum=lo,peak=hi)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--install',type=Path)
    g.add_argument('--dense',type=int,choices=[34,37])
    a=p.parse_args()
    if a.install:install(a.install,a.folder)
    else:print(json.dumps(test(a.folder,a.dense),sort_keys=True))
