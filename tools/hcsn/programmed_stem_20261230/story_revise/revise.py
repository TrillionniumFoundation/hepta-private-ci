"""Edit the first block of a specific 1B image. Create a new child, never mutate the parent."""
from pathlib import Path
import sys,math,shutil,tempfile,json,base64
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from feedback import D,T,h,pack,MODES,learn,decode,score_file
from write import N,F,P,R,ETA,bank,sources,require
from read import check,oracle
KEY='blocks.0.out.weight'
WIDTH,DEPTH=2560,38
K=N*F
OFFSET=R*WIDTH
def get_weight(reader):
    return reader.read_slice(KEY,OFFSET,P*WIDTH).reshape(P,WIDTH)
def proof(reader):
    def get(key,n):
        return reader.read_slice(key,0,n*WIDTH).reshape(n,WIDTH)
    A,H,bias,tau,_=bank.compile_layout(WIDTH,DEPTH,N)
    for site,w,b in [('drive',A,np.zeros(K)),('gate',H,bias),('time',np.zeros_like(A),tau)]:
        x=get(f'blocks.0.{site}.weight',K)
        assert np.array_equal(x[:,:27],w) and not x[:,27:].any()
        assert np.array_equal(reader.read_slice(f'blocks.0.{site}.bias',0,K),b)
    lift=reader.read_slice('input_projection.weight',0,WIDTH*32).reshape(WIDTH,32)
    assert np.array_equal(lift,np.eye(WIDTH,32)) and not reader.read_slice('input_projection.bias',0,WIDTH).any()
    assert not reader.read_slice('blocks.0.out.bias',R,P).any()
    for i in range(1,DEPTH):
        assert not reader.read_slice(f'blocks.{i}.out.weight',OFFSET,P*WIDTH).any()
        assert not reader.read_slice(f'blocks.{i}.out.bias',R,P).any()
    order=reader.manifest['metadata']['order']
    head=np.vstack([get(f'heads.{k}.weight',4) for k in order])
    bias=np.hstack([reader.read_slice(f'heads.{k}.bias',0,4) for k in order])
    assert np.array_equal(head[:P],np.eye(P,WIDTH,R)/ETA) and not bias[:P].any()
def compact(w):
    assert not w[:,K:].any()
    B,H,s=bank.physical(bank.compile_layout(WIDTH,DEPTH,N),WIDTH,*bank.events(N))
    mix=np.repeat(B,F,axis=0)*np.tile(H,(N,1))
    return ((mix@w[:,:K].T)*(s/ETA)).reshape(N,F,P)
def write_edits(w,orig,actions):
    inv,_=bank.compiler(WIDTH,DEPTH,N,'local')
    amp=ETA*2/float(bank.G[0])
    delta=np.zeros((5,WIDTH),np.float64)
    for i,j in zip(*np.nonzero(orig!=actions),strict=True):
        for k,z in [(orig[i,j],-1),(actions[i,j],1)]:
            delta[k,j:K:F]+=amp*z*inv[:,i]
    new=w.copy()
    new[:5]=w[:5].astype(float)+delta
    assert new[5:].tobytes()==w[5:].tobytes() and not new[:,K:].any()
    return new
def tx(w,v):
    a=w.ravel().view('<u4');b=v.ravel().view('<u4')
    idx=np.flatnonzero(a!=b)
    return dict(before=h(w.tobytes()),after=h(v.tobytes()),
        words=np.stack([idx,a[idx],b[idx]],axis=1).astype('uint64').tolist())
def apply(w,receipt,reverse=False):
    v=w.copy()
    assert h(w.tobytes())==receipt['after' if reverse else 'before']
    b=v.ravel().view('<u4')
    last=-1
    for idx,src,dst in receipt['words']:
        if reverse:src,dst=dst,src
        assert last<idx<5*WIDTH and idx%WIDTH<K and b[idx]==src and src!=dst
        b[idx]=dst;last=idx
    assert h(v.tobytes())==receipt['before' if reverse else 'after']
    assert np.isfinite(v).all()
    return v
def verify(orig,base,cur,target,z):
    expected=oracle()
    expected[:,:,:5]=-1
    np.put_along_axis(expected[:,:,:5],target[:,:,None],1,axis=2)
    assert np.array_equal(decode(cur),target)
    live=expected!=0
    values=(expected*cur)[live]
    assert np.isfinite(cur).all() and values.min()>=.90
    assert base[:,:,5:].tobytes()==cur[:,:,5:].tobytes()
    same=orig==target
    shift=abs(base[:,:,:5]-cur[:,:,:5])
    return dict(min_margin=float(values.min()),changes=int((~same).sum()),verified_bits=int(live.sum()),
       unchanged_max=float(shift[same].max()),unintended=0,digits_exact=True,
       nonzero_collateral=int((shift[same].max(1)>0).sum()),words=len(z['words']),
       policy=h(target.astype('u1').tobytes()),scores=h(cur.tobytes()))
def child(reader,store,path,w,tag):
    src=reader.manifest
    assert shutil.disk_usage(path.parent).free>src['counts']['physical_bytes']+(780<<20)
    specs=[]
    for v in src['tensors']:
        specs.append(store.TensorSpec(v['name'],tuple(v['shape']),owner=v['owner'],
            category=v['category'],assignment=v['assignment'] if v['name']!=KEY else 'joint_story_revise_v1'))
    def fill(spec,start,n):
        a=reader.read_slice(spec.name,start,n)
        if spec.name==KEY:
            lo=max(start,OFFSET);hi=min(start+n,OFFSET+w.size)
            if hi>lo:a[lo-start:hi-start]=w.ravel()[lo-OFFSET:hi-OFFSET]
        return a
    meta=dict(src['metadata'])
    meta.update(parent_planes=meta.pop('weights'),weights=h(w.tobytes()),edit_receipt=tag,
        revision=h(Path(__file__).read_bytes()),schema='hepta.research.joint_story_revised_v1')
    out=store.write_checkpoint(path,specs,fill,metadata=meta,max_chunk_bytes=src['max_chunk_bytes'])
    changes=[x['name'] for x,y in zip(out['tensors'],src['tensors'],strict=True)
             if x['payload_sha256']!=y['payload_sha256']]
    assert changes==[KEY]
    return dict(size='1B',planes=meta['weights'],counts=out['counts'],tensors=len(specs),changed=changes,
          manifest=h((path/'manifest.json').read_bytes()),
          payloads=h(pack([[t['name'],t['payload_sha256']] for t in out['tensors']])))
def main(store,checkpoint,raw,scores,out):
    m=json.loads((T/'WRITE_10.json').read_bytes())
    assert h((checkpoint/'manifest.json').read_bytes())==m['manifest']
    versions,hist=learn(raw,scores)
    assert hist==json.loads((D/'HISTORY.json').read_bytes())
    old=versions['parent']
    out.mkdir()
    events={};records={}
    with store.CheckpointReader(checkpoint) as reader:
        proof(reader)
        w=get_weight(reader)
        base=compact(w)
        assert np.array_equal(decode(base),old)
        diff=float(abs(base-score_file(scores)).max())
        assert diff<.0001
        for k in MODES:
            v=write_edits(w,old,versions[k])
            z=tx(w,v)
            assert apply(w,z).tobytes()==v.tobytes()
            assert apply(v,z,True).tobytes()==w.tobytes()
            cur=compact(v)
            records[k]=verify(old,base,cur,versions[k],z)
            events[k]=z
            with (out/(k+'.f32')).open('xb') as f:f.write(cur.tobytes())
    with (out/'edits.json').open('xb') as f:f.write(pack(events)+b'\n')
    with store.CheckpointReader(checkpoint) as reader:
        v=apply(get_weight(reader),events['two'])
        receipt=child(reader,store,out/'child',v,h(pack(events['two'])))
    with store.CheckpointReader(out/'child') as reader:
        y=get_weight(reader)
        assert v.tobytes()==y.tobytes() and apply(y,events['two'],True).tobytes()==w.tobytes()
    print(json.dumps(dict(parent=m['manifest'],proof=True,compact_difference=diff,
      variants=records,edits=h((out/'edits.json').read_bytes()),child=receipt),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    repo,*args=map(Path,sys.argv[1:])
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(repo,Path(td))
        main(store,*args)
