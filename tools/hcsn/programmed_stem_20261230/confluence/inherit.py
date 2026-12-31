"""Differentiate siblings on logical rows. Merge against one immutable ancestor, then recompile planes."""
from pathlib import Path
import tempfile,json,sys,zlib,base64
from dataclasses import replace,dataclass
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assemble import D,h,S,planes,sources,pack,K,L,C
from forward import read
from fields import read_five
from reader import Readout,require
@dataclass(frozen=True)
class Edit:
    base:str
    layer:int
    index:int
    prior:bytes
    new:bytes

def revise(r,layer,index,vector):
    return Edit(r.digest,layer,index,r.array[layer,index].tobytes(),vector.tobytes())
def merge(parent,proposals):
    # Duplicate, stale, malformed, unsupported and cross-domain edits abort the entire batch.
    t=parent.array.copy()
    used=set()
    for e in proposals:
        i,j=e.layer,e.index
        require(type(i)==int and type(j)==int and (i,j) not in used and e.base==parent.digest)
        require((i==19 and 0<=j<1024) or (i==20 and 0<=j<384) or (i==21 and 732<=j<792))
        require(type(e.new)==type(e.prior)==bytes and e.prior==t[i,j].tobytes() and e.prior!=e.new)
        b=np.frombuffer(e.new,'u1')
        require(len(b)==C and b.max()<=1)
        if i==21:
            require((not b[20:].any()) and int(b[:20].sum())<=1)
            kind,src=divmod(j-732,20)
            low,high=[(0,8),(8,12),(12,16)][kind]
            require(low<=src<high and b[high:high+4].sum()==b.sum())
        else:
            require(b[:5].sum()==1 and np.array_equal(b[5:],t[i,j,5:]))
        t[i,j]=b
        used.add((i,j))
    raw=t.tobytes()
    return Readout(raw,h(raw))
def undo(p,after,items):
    return merge(after,[Edit(after.digest,e.layer,e.index,e.new,e.prior) for e in items])
def changes(p):
    d=json.loads((D.parent/'frames_transfer/DEPLOY.json').read_bytes())['primary']
    raw=zlib.decompress(base64.b64decode(d['f32'],validate=True))
    assert h(raw)==d['sha']=='7b6b377d296c772a54d3bf6c96a35398e8edc2f256a8845539c7a5f61c3e4227'
    codes,_=read_five(np.frombuffer(raw,'<f4').reshape(5,11,128))
    replacements=[(5,62,2),(3,5,1),(5,54,2),(5,56,2),(5,5,1),(0,51,2)]
    calc=[]
    for r,j,k in replacements:
        a=19+r//8;b=(r%8)*128+j
        v=p.array[a,b].copy();v[:5]=np.eye(5,dtype='u1')[k]
        calc.append(revise(p,a,b,v))
    assert codes[3,46]==0 and np.array_equal(merge(p,calc).decisions,codes)
    rule=json.loads((D.parent/'fact_cell/EDITS.json').read_bytes())['edits'][0]
    assert (rule['edit'],rule['relation'],rule['source'],rule['target'])==('insert_wave',2,15,19)
    v=np.zeros(C,dtype='u1');v[:20]=rule['new_row']
    assert v.sum()==v[19]==1 and not p.array[21,787].any()
    memory=[revise(p,21,787,v)]
    return calc,memory
def plan(p):
    calc,memory=changes(p)
    a=merge(p,calc);b=merge(p,memory);all_=calc+memory
    both=merge(p,all_)
    assert both.digest==merge(p,list(reversed(all_))).digest
    assert b.fact('wave',1)==both.fact('wave',1) and not a.fact('wave',1)
    assert not np.array_equal(p.decisions,a.decisions) and np.array_equal(b.decisions,p.decisions)
    revert=undo(p,both,all_)
    assert revert.digest==p.digest
    bad=replace(calc[0],new=bytes(28))
    wrong=replace(memory[0],new=bytes([1]+[0]*27))
    conflict=replace(calc[0],new=(np.r_[np.eye(5,dtype='u1')[1],p.array[19,702,5:]]).tobytes())
    assert conflict.new!=calc[0].new
    tests=[(a,memory),(b,calc),(p,calc+calc),(p,[calc[0],conflict]),(p,[bad]),(p,[wrong]),
           (p,[replace(calc[1],layer=23)]),(p,[replace(memory[0],prior=bytes([1]*28))])]
    denied=0
    for model,items in tests:
        try:merge(model,items)
        except ValueError:denied+=1
    assert denied==len(tests)
    return both,dict(parent=p.digest,operation=a.digest,relation=b.digest,joint=both.digest,undo=revert.digest,
       refused_batches=denied,edits=[[e.layer,e.index,np.flatnonzero(np.frombuffer(e.prior,'u1')!=np.frombuffer(e.new,'u1')).tolist()] for e in all_])
def build(store,prog,folder):
    parent=Readout.open(folder/'decoded.u8')
    joint,history=plan(parent)
    src=json.loads((D/'BUILT.json').read_bytes())
    t=read(store,folder/'parent',src)
    patch={};changes={}
    for i in range(L):
        if np.array_equal(joint.array[i],parent.array[i]):continue
        name=f'blocks.{i}.out.weight'
        v=t[name].copy()
        assert v[S].tobytes()==planes(parent.array[i]).tobytes()
        v[S]=planes(joint.array[i])
        patch[name]=v
        diff=v.view('u4')!=t[name].view('u4')
        changes[name]=dict(count=int(diff.sum()),rows=np.where(diff.any(1))[0].tolist(),
            slots=sorted(set((np.where(diff.any(0))[0]%128).tolist())),maximum=float(abs(v-t[name]).max()),
            before=h(t[name].tobytes()),after=h(v.tobytes()))
        # Inverse logical edit restores actual physical bytes.
        restored=v.copy();restored[S]=planes(parent.array[i])
        assert restored.tobytes()==t[name].tobytes()
    def fill(spec,offset,n):
        x=patch.get(spec.name,t[spec.name])
        return x.reshape(-1)[offset:offset+n].copy()
    core=prog.DirectProgram('0.1B')
    specs=[replace(s,assignment='tagged_hcsn_joint_01_child_v1') for s in core.specs]
    meta=dict(src['metadata'],version=h(Path(__file__).read_bytes()),parent=src['manifest'],target=joint.digest)
    path=folder/'child'
    man=store.write_checkpoint(path,specs,fill,metadata=meta,max_chunk_bytes=8<<20)
    return dict(history=history,patches=changes,tensors=len(specs),metadata=meta,counts=man['counts'],
        manifest=h((path/'manifest.json').read_bytes()),payloads=h(pack([[y['name'],y['payload_sha256']] for y in man['tensors']])))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,folder=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        print(json.dumps(build(store,prog,folder),indent=1,sort_keys=True))
