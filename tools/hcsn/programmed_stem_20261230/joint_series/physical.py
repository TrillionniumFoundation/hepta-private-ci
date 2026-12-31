"""A single-stream physical write/read/undo exercise. No truth file and no stimulus labels."""
import sys,types,struct,hashlib,json,time
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_union')]
from integer_mix import Q,apportion,bank,means,check,np
from organ import source,Cell,M,sha
from network import remodel,K,project
from forecast import GRID,episode,file_sha,manifest

# Big enough to expose a genuine stored readout, no target policy file.
A=8720
B=A+52
BASE=M['versions']['both']
def packet(w):
    check(w.shape==(16,) and np.issubdtype(w.dtype,np.integer) and int(w.sum())==Q and (w>=Q//512).all())
    return b'SQ24'+b''.join(int(t).to_bytes(3,'little') for t in w)
def read(b):
    check(b[:4]==b'SQ24' and len(b)==52)
    w=np.array([int.from_bytes(b[j:j+3],'little') for j in range(4,52,3)],'<u4')
    check(packet(w)==b)
    return w
def decode(obj,matrix):
    def supply(_,shape):
        check(matrix.shape==shape)
        return matrix
    fn=types.FunctionType(project.__code__,dict(project.__globals__,tensor=supply))
    obj[1][37].fill(0)
    output,y=fn(obj,None,37)
    check(output is matrix)
    return np.packbits(y>0,bitorder='little').tobytes(),float(abs(y).min())
def address(page):
    return np.unpackbits(np.frombuffer(page,'u1'),bitorder='little').reshape(2560,28)
def update(obj,prior,old,new):
    goal=old[:A]+new+old[B:]
    check(len(new)==B-A)
    mask=address(goal)
    changed=np.flatnonzero((mask!=address(old)).any(1))
    cols=np.unique(changed%128)
    expand=(128*np.arange(20)[:,None]+cols).ravel()
    meta,bits,q,inv,c=obj
    bits[37]=mask
    prod=K.Portable()
    response=K.response(mask,inv,c[3],prod)
    out=prior.copy()
    if len(expand):
        for j,piece in enumerate(K.out_pages(q[:,32:],response[:,expand],prod)):
            out[128*j:128*(j+1),expand]=piece
    return out,goal,len(expand)
def record(data):return hashlib.sha256(data).digest()

def attempt(epc,joined,frozen,folder,short=False):
    seal=json.loads((frozen/'FREEZE.json').read_bytes())
    path=frozen/'grid.npz'
    entry=seal['files']['grid']
    check(file_sha(path)==entry['outputs'])
    check(seal['commit']=='6b6b00e7eea4783c110cc838845339c10276052b')
    # Only observations enter decision and proposal. Expected versions are loaded after the run.
    rows=episode(entry['start'],GRID)[0]
    n=4 if short else len(rows)
    folder.mkdir(exist_ok=False)
    obj,_=remodel(epc)
    a,b=source(epc,joined)
    cell=Cell(a,b,'both')
    seed=np.packbits(np.frombuffer(b,'u1'),bitorder='little').tobytes()
    check(not any(seed[A:B]))
    prior=np.fromfile(joined/'both.f32','<f4').reshape(2560,2560)
    pid=sha(prior)
    check(pid==BASE['matrix'])
    link=bytes.fromhex(pid)
    fixed=bytes.fromhex(BASE['page'])
    saved=[(seed[A:B],pid)]
    cached=seed
    pending=packet(np.full(16,Q//16,dtype='<u4'))
    trace=[];weights=[];actions=[];gaps=[];old=[]
    fd=folder/'current.f32'
    t0=time.monotonic()
    for j in range(n+1):
        edited,goal,width=update(obj,prior,cached,pending)
        canonical=j in (0,1,64,128,192,n)
        if canonical:
            full,_=project(obj,None,37)
            check(sha(full)==sha(edited),'full re-encode')
        # Serialize the entire F32 matrix, then use only the bytes read from this file.
        with fd.open('wb' if j else 'xb') as f:edited.tofile(f)
        stored=np.fromfile(fd,'<f4').reshape(2560,2560)
        key=sha(stored)
        check(key==sha(edited))
        recovered,minimum=decode(obj,stored)
        check(recovered==goal and recovered[:A]+bytes(B-A)+recovered[B:]==seed)
        w=read(recovered[A:B])
        weights.append(w)
        diff=(prior.view('<u4')!=stored.view('<u4'))
        count=int(diff.sum())
        check(int(diff.any(axis=0).sum())<=width)
        message=link+fixed+struct.pack('<I',j)+bytes.fromhex(key)
        if j:message+=record(rows[j-1].tobytes())
        link=record(message)
        trace.append(dict(generation=j,scalars=count,columns=width,projection_min=minimum,
                          full=canonical,matrix=key,anchor=link.hex(),state=sha(w)))
        saved.append((recovered[A:B],key))
        prior=stored
        cached=recovered
        if j==n:break
        x=rows[j:j+1]
        l,m=bank(x)
        mass=np.exp(l-l.max())*w
        v=float(means(mass,m)[0])
        h=float(cell.decide(x)['hcsn'][0])
        actions.append(1 if (h if abs(v)<.125 else v)>0 else -1)
        gaps.append(v);old.append(h)
        pending=packet(apportion(mass)[0])
        if j%32==0:print('wrote',j,key,flush=True)
    forward=time.monotonic()-t0
    folded=link
    for j in range(n,-1,-1):
        page,key=saved[j]
        prev,goal,width=update(obj,prior,cached,page)
        check(sha(prev)==key,'undo')
        with fd.open('wb') as f:prev.tofile(f)
        prior=np.fromfile(fd,'<f4').reshape(2560,2560)
        check(sha(prior)==key)
        cached,minimum=decode(obj,prior)
        check(cached==goal and (j==0 or np.array_equal(read(cached[A:B]),weights[j-1])))
        folded=record(folded+struct.pack('<I',j)+bytes.fromhex(key))
        if j%64==0:print('restored',j,flush=True)
    reverse=time.monotonic()-t0-forward
    check(cached==seed and sha(prior)==pid)
    with np.load(path,allow_pickle=False) as f:
        check(np.array_equal(weights,f['weights'][0,:n+1]),'weights')
        check(np.array_equal(actions,f['primary'][0,:n]),'actions')
        error=float(np.max(abs(np.asarray(gaps)-f['pred'][0,:n])))
        base_error=float(np.max(abs(np.asarray(old)-f['h'][0,:n])))
        check(error<1.e-12 and base_error<1.e-12)
    r=dict(first_stream=0,rows=n,measurements=trace,parent=pid,returned=sha(prior),
          stream=sha(rows[:n]),choices=sha(np.asarray(actions,'i1')),sequence=sha(np.stack(weights)),
          forward_seconds=forward,reverse_seconds=reverse,restored_anchor=folded.hex(),
          error=error,base_error=base_error,writes=int(sum(t['scalars'] for t in trace)))
    manifest(folder/'WRITES.json',r)
    print({k:v for k,v in r.items() if k!='measurements'},flush=True)
if __name__=='__main__':attempt(*map(Path,sys.argv[1:5]),'--short' in sys.argv)
