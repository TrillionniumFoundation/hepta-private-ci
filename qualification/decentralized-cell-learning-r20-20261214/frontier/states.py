"""Reconstruct the public 209-word edit and cache only numeric, supervised final states."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
SCAN_PACKAGE=HERE.parent/'scan'
if not (SCAN_PACKAGE/'scan_model.py').is_file():SCAN_PACKAGE=HERE.parent/'cand_scan20'
sys.path.insert(0,str(SCAN_PACKAGE.resolve()))
from scan_model import *
from recipe import unpack

def inputs(archive,index):
    parent,_,e,check,select,test=load(archive,index)
    wire=bytes.fromhex(json.loads((SCAN_PACKAGE/'recipes.json').read_text())['picks_257'])
    teacher=unpack(parent,wire)
    assert support(parent,teacher)==209
    files=Files(archive,index)
    source=lines(files.get(SCAN+'tasks.txt'))
    ids={name:i for i,name in enumerate(sorted(source))}
    full=encode(list(ids),source,ids)
    split=np.where(full['part']==2,0,1)
    split[check['idx']]=2
    split[select['idx']]=3
    split[test['idx'][:2568]]=4
    assert np.bincount(split).tolist()==[13203,1,2569,2569,2568]
    return parent,teacher,full,split,test['idx']

def file_sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def build(archive,index,work):
    parent,teacher,d,split,idx=inputs(archive,index)
    work.mkdir(exist_ok=True)
    assert not any(work.iterdir())
    n=len(split)
    x,y=d['x'],d['y']
    assert np.array_equal(x==3,y!=-1)
    H=np.lib.format.open_memmap(work/'activation.npy',mode='w+',dtype='<f8',shape=(n,48,128))
    ref=np.zeros((n,59),dtype='u1')
    truth=y[x==3].reshape(n,48).astype('u1')
    prior=np.empty_like(ref)
    t=time.process_time()
    for i,z in enumerate(batches(x,teacher)):
        rows=slice(i*SIZE,i*SIZE+len(z))
        keep=x[rows]==3
        H[rows]=z[keep].reshape(len(z),48,128)
        ref[rows]=logits(z,teacher).argmax(2)
        # The teacher input edit cannot affect old states. Discard parent-head outputs on changed inputs.
        prior[rows]=logits(z,parent).argmax(2)
        if (i+1)%128==0:print('states',(i+1)*SIZE,flush=True,file=sys.stderr)
    H.flush()
    old=split==0
    assert (x[old]!=7).all() and (x[~old]==7).any(1).all()
    base=prior[x==3].reshape(n,48)
    first=ref[x==3].reshape(n,48)
    forced=truth.copy()
    forced[old]=base[old]
    assert np.array_equal(first[old],base[old])
    assert int(np.count_nonzero((first!=truth).any(1)))==20
    assert int(np.count_nonzero((base[old]!=truth[old]).any(1)))==10
    assert int(np.count_nonzero((first!=forced).any(1)))==10
    assert canonical(dict(new=ref[idx[:2568]].astype('i8'),old=ref[idx[2568:]].astype('i8')))==json.loads(
        (SCAN_PACKAGE/'evaluation.json').read_text())['table']['picks_257']['sha']
    mats=dict(truth=truth,forced=forced,teacher=first,split=split,test_idx=idx)
    np.savez(work/'labels.npz',**mats)
    report=dict(parent=canonical(parent),model=canonical(teacher),count=n,
                shape=list(H.shape),hidden_sha=file_sha(work/'activation.npy'),
                reference_logits_sha=canonical(dict(argmax=ref)),labels_sha=canonical(mats),
                cpu_seconds=round(time.process_time()-t,5))
    (work/'ready.json').write_text(json.dumps(report))
    return report

def cached(work):
    r=json.loads((work/'ready.json').read_text())
    assert r['hidden_sha']==file_sha(work/'activation.npy')
    with np.load(work/'labels.npz',allow_pickle=False) as f:d={k:f[k] for k in f.files}
    assert canonical(d)==r['labels_sha']
    H=np.load(work/'activation.npy',mmap_mode='r',allow_pickle=False)
    assert H.shape==(20910,48,128) and H.dtype==np.float64
    return H,d

def parser():
    p=argparse.ArgumentParser()
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--index',type=Path)
    p.add_argument('--work',type=Path,default=HERE/'cache')
    p.add_argument('--verify',action='store_true')
    return p
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    r=build(a.archive,a.index,a.work)
    if a.verify:
        old=json.loads((HERE/'states.json').read_text())
        for row in (r,old):row.pop('cpu_seconds')
        assert r==old
        print('verified public state reconstruction')
    else:print(json.dumps(r,sort_keys=True,indent=2))
