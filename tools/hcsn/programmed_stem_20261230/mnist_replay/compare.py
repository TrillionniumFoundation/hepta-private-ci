"""Apply the same pre-specified transformations to MNIST and QMNIST50K."""
import gzip,hashlib,struct,sys,json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from geometry import ARMS,convert,target,D,quant,need,sha
from mnist_replay.replay import fixtures,choices
from rehearsal import edit as E


def load(root,part,x):
    if part=='mnist':
        return fixtures(root,x)
    name,md,shape,fmt=(('qmnist-test-images-idx3-ubyte.gz','1394631089c404de565df7b7aeaf9412',(60000,28,28),'u1')
                       if x else ('qmnist-test-labels-idx2-int.gz','5b5b05890a5e13444e108efe57b788aa',(60000,8),'>i4'))
    raw=(root/name).read_bytes()
    need(hashlib.md5(raw).hexdigest()==md)
    a=gzip.decompress(raw)
    head=(2051 if x else 3074,*shape)
    need(struct.unpack_from('>'+'I'*len(head),a)==head)
    values=np.frombuffer(a,fmt,offset=4*len(head)).reshape(shape)[10000:]
    return (values if x else values[:,0]),sha(raw)


def run(folder,weights,part):
    need(part in ('mnist','qmnist'))
    bank=choices(weights)
    which=('parent','path_optical','greedy','helper_13','complete')
    ref=target()
    images,s1=load(folder,part,True)
    guesses={}
    grid_ids={}
    for arm in ARMS:
        blocks=[]
        arrays=[]
        for start in range(0,len(images),400):
            grid=convert(images[start:start+400],ref,arm)
            arrays.append(grid)
            blocks.append(quant(D.field(D.optical(grid),'full')))
        grid_ids[arm]=sha(np.concatenate(arrays).tobytes())
        x=np.vstack(blocks)
        guessed={}
        for key in which:
            model=bank[key]
            guessed[key]=np.concatenate([E.leaders(E.scores(x[i:i+500],*model)) for i in range(0,len(x),500)])
        guesses[arm]=guessed
        print(part,arm,file=sys.stderr,flush=True)
    y,s2=load(folder,part,False)
    need(set(y)==set(range(10)) and len(y)==len(images))
    if part=='mnist':
        old=json.loads((HERE/'RESULTS.json').read_bytes())
        need(old['grid']==grid_ids['whole'])
        need(all(int(np.sum(guesses['whole'][k]==y))==old['results'][k]['correct'] for k in which))
    def compare(a,b):
        gain=(a==y)&(b!=y)
        loss=(a!=y)&(b==y)
        d=np.bincount(y[gain],minlength=10)-np.bincount(y[loss],minlength=10)
        return dict(gain=int(gain.sum()),loss=int(loss.sum()),change=d.tolist(),strict=bool(d.min()>=0 and d.sum()>0))
    results={}
    for arm,current in guesses.items():
        results[arm]={}
        for k,v in current.items():
            out=dict(correct=int((v==y).sum()),tie=int((v==-1).sum()),
                     digest=sha(v.astype('i1').tobytes()),
                     vs_whole=compare(v,guesses['whole'][k]),vs_parent=compare(v,current['parent']))
            results[arm][k]=out
    return dict(source=[s1,s2],rows=len(y),counts=np.bincount(y).tolist(),part=part,
                center=ref[0].tolist(),dispersion=ref[1].tolist(),grids=grid_ids,results=results,
                authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),sort_keys=True,indent=1))
