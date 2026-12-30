"""Decode only the transformer's materialized key/value projections. Recheck every question."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cross import *
from model import Reader,MODES
from graph import Dictionary,manual,reference_index,reference
from data import inputs,checked,NAME
from native import temporal
def address(x):
    assert x.shape[1]==12 and np.all(abs(x)==1)
    return (x>0).astype('i')@(1<<np.arange(12,dtype='i'))
def decode(k,v,n,relations):
    assert k.shape[0]==25 and v.shape==(k.shape[1],13)
    assert np.array_equal(k[:,-1],np.array([0]*24+[23])) and np.all(v[-1]==-1)
    assert np.all(k[24,:-1]==0)
    addr=address(k[:12,:-1].T)
    rel=address(k[12:24,:-1].T)
    target=address(v[:-1,:12])
    flag=v[:-1,12]
    assert np.all(abs(flag)==1) and np.array_equal(flag==1,target>0)
    assert min(addr)>0 and max(addr)<=n and max(target)<=n
    assert len(np.unique(addr*4096+rel))==len(addr)
    idx=np.full(4096,-1,dtype='<i2')
    idx[relations]=np.arange(len(relations))
    assert np.all(idx[rel]>=0)
    book=np.zeros((n+1,len(relations)),dtype='<u2')
    book[addr,idx[rel]]=target
    return book,idx

class DenseReader:
    def __init__(self,grid,relations,op):
        self.op=op
        self.links={i:tuple((relations[j],int(v)) for j,v in enumerate(row) if v)
                    for i,row in enumerate(grid)}
    def extract(self):
        return {(a,r):(b,) for a,v in self.links.items() for r,b in v}
    def paths(self,a):
        seq=[()]
        for i in range(4):
            new=[]
            for path in seq:
                seen={a,*[b for u,r,b in path]}
                u=a if not path else path[-1][2]
                for r,b in self.links[u]:
                    if b not in seen:
                        chain=path+((u,r,b),)
                        new.append(chain)
                        yield chain
            seq=new
            if not seq:break
class FrozenReader(Reader):
    def lookup(self,a):
        if a not in self.cache:
            z=tuple(self.cell.paths(a))
            assert sorted(z)==sorted(reference(self.ref,a))
            # same tie-breaking order over equal paths ending at the same named object
            self.cache[a]=tuple(sorted(z))
        return self.cache[a]
def main(output,deps,dataset):
    seal=json.loads((D.parent/'fact_path'/'SEAL.json').read_bytes())
    saved=json.loads((D/'RESULT.json').read_bytes())
    r=saved['relations']
    n=seal['lex_size']
    model=Cross(load(output,'combined'),12.)
    pairs=np.array([(i,j) for i in range(1,n+1) for j in r],dtype='i')
    grid,margin=model.read(pairs)
    assert sha(grid.astype('<u4').tobytes())==saved['identity']
    full=np.vstack((np.zeros((1,len(r)),dtype='<u2'),grid.reshape(n,len(r)).astype('<u2')))
    tab,idx=decode(model.K,model.V,n,r)
    assert np.array_equal(tab,full)
    times={'decode':[],'indexed':[],'shuffled':[]}
    order=np.random.default_rng(37).permutation(len(grid))
    shuffled=pairs[order]
    for i in range(11):
        t=time.perf_counter_ns()
        tab,idx=decode(model.K,model.V,n,r)
        times['decode'].append(time.perf_counter_ns()-t)
        for key,z in [('indexed',pairs),('shuffled',shuffled)]:
            t=time.perf_counter_ns()
            v=tab[z[:,0],idx[z[:,1]]]
            times[key].append(time.perf_counter_ns()-t)
            assert np.array_equal(v,grid if key=='indexed' else grid[order])
    data=checked((dataset/NAME).read_bytes())
    edits,questions=inputs(data)
    lex=Dictionary(list(manual())+edits)
    assert lex.digest==seal['lex'] and sha(pack(questions))==seal['inputs']
    trace=(output/'stream.json').read_bytes()
    assert sha(trace)==seal['predictions']
    locked=json.loads(trace)
    with tempfile.TemporaryDirectory() as folder:
        op=Native(deps,Path(folder))
        reader=FrozenReader(lex,DenseReader(full,r,op),temporal())
        count={m:0 for m in MODES}
        hits={m:0 for m in MODES}
        for i,(q,expected) in enumerate(zip(questions,locked,strict=True)):
            obj,anchors,traces=reader.query(q,MODES)
            assert [anchors,traces]==expected['combined_support']
            for k in MODES:
                assert pack(obj.get(k))==pack(expected.get(k)),(i,k)
                count[k]+=1
                hits[k]+=int(bool(obj.get(k)))
        calls=op.calls
    return dict(identity=saved['identity'],table=sha(tab.tobytes()),grid_size=tab.nbytes,idx_size=idx.nbytes,
             compared=count,accepted=hits,keys=grid.size,min_abs_z=margin,calls=calls,
             nanoseconds=times)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(main(*[Path(q).resolve() for q in sys.argv[1:]]),sort_keys=True,indent=1))
