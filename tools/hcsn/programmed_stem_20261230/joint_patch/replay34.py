"""Local rewriting of complete lane groups and replay from only source + portable seed."""
import json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from mount import E,freeze,test,K,project,require
from run import weights
from quantity_binding import weights as relations
from quantity_roles import role_field
from quantity_entity import entity_field
from quantity_algebra import program
sys.path[:0]=[str(E/'joint_noisy'),str(E/'joint_expiry')]
from field import Program,compile_base,COUNT,START,verify_transition
from robust import Robust,evolve,extend
from host import Hidden

def read(f):return json.loads((E/f).read_bytes())

def change(obj,old,before,after):
    """Return an edited copy. Input old is the intact physical parent."""
    m,b,q,inv,coeff=obj
    d=len(before)
    require(d==2560 and before.shape==after.shape==(d,28) and before.dtype==after.dtype==np.uint8 and
            before.max()<=1 and after.max()<=1 and old.shape==(d,d) and old.dtype==np.float32,'shapes')
    lanes=np.flatnonzero((before!=after).reshape(d//128,128,28).any(axis=(0,2)))
    cols=(128*np.arange(d//128)[:,None]+lanes[None,:]).ravel()
    out=old.copy()
    count=0
    if cols.size:
        op=K.Portable()
        # All source coordinates of a changed lane can couple through the inverse.
        selected=np.ascontiguousarray(K.response(after,inv,coeff[3],op)[:,cols])
        for start,rows in enumerate(K.out_pages(q[:,32:],selected,op)):
            sl=slice(128*start,128*(start+1))
            value=rows.astype('<f4')
            count+=int((old[sl,cols].view('u4')!=value.view('u4')).sum())
            out[sl,cols]=value
    return out,dict(lanes=len(lanes),columns=len(cols),words=int((before!=after).any(axis=1).sum()),
                    target_elements=d*len(cols),changed_elements=count,bit_edits=int((before!=after).sum()))

def stream(bits):
    p=compile_base()
    p[:START]=bits[33,:START]
    a=Program(p,0)
    host=Hidden()
    for i,ref in enumerate(read('joint_expiry/WRITE.json')['steps']):
        if i:
            obs=[host.respond(a.ask(c)) for c in range(COUNT)]
            nxt=Program(a.propose(obs),a.epoch+1)
            verify_transition(a,nxt,obs)
            a=nxt
        yield 'v'+str(i),a.bits,ref
    a=Robust(extend(a),5)
    for i,ref in enumerate(read('joint_noisy/WRITE.json')['rounds']):
        if i:
            obs=[]
            for c in range(COUNT):
                q=a.ask(c)
                if q is not None:
                    _,b=host.respond(q)
                    obs.append((q,b!=(c%6==i-1)))
            a=evolve(a,obs)
        yield 'robust'+str(i),a.bits,ref

def restore(output=None):
    obj,ref=weights('10',2)
    m,b,q,inv,coeff=obj
    detail=read('joint_relations/ALGEBRA.json')
    installed={}
    for index,source in [(37,relations),(36,role_field),(35,entity_field),(34,program),(29,None)]:
        if source:b[index]=source.field().reshape(2560,28)
        out,score=project(obj,None,index)
        require(np.array_equal(score>0,b[index]),'logical bank')
        key='blocks.'+str(index)+'.out.weight'
        require(K.sha(out)==detail['layers'][key],'old matrix')
        installed[key]=K.sha(out)
    require(K.sha(b)==detail['image'],'wrong base')
    if output:
        for sub in ['binding','expiry']:(output/sub).mkdir(exist_ok=True,parents=True)
        freeze(output/'binding/algebra_image.u8',b.tobytes())
    before=b[33].copy()
    base,_=project(obj,None,33)
    pages={}
    out=base
    for name,after,mark in stream(b):
        new,stats=change(obj,out,b[33],after)
        require(K.sha(new)==mark['matrix'] and K.sha(after)==mark['bits'],'patch '+name)
        require(stats['changed_elements']==mark.get('floatWrites',mark.get('F32Changes')),'float mutation')
        b[33]=after
        require(K.sha(b)==mark['image'],'image '+name)
        if output:freeze(output/'expiry'/(name+'.u8'),after.tobytes())
        pages[name]=stats
        out=new
    rollback,rstats=change(obj,out,b[33],before)
    require(K.sha(rollback)==K.sha(base),'failed physical undo')
    repeat,rstats=change(obj,out,b[33],b[33])
    require(K.sha(repeat)==K.sha(out) and not rstats['columns'],'idempotence')
    full,sign=project(obj,None,33)
    require(K.sha(full)==K.sha(out) and np.array_equal(sign>0,b[33]),'physical verify')
    installed['blocks.33.out.weight']=K.sha(out)
    if output:freeze(output/'expiry/robust_dense.u8',(sign>0).astype('u1').tobytes())
    report=test(obj,output/'binding' if output else None)
    installed['blocks.34.out.weight']=report['matrix']
    return obj,dict(edits=pages,editions=len(pages),undo=K.sha(base),final=K.sha(b),
                    mounted=report,matrices=installed,unmodified_repeat=rstats)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    if len(sys.argv)>2:raise SystemExit('at most one destination')
    obj,result=restore(Path(sys.argv[1]) if len(sys.argv)==2 else None)
    print(json.dumps(result,sort_keys=True,indent=1))
