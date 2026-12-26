"""Read only two pinned BF16 tensor spans. No model execution or publication."""
from verify_sparks import (BASE_REVISION,REVISION,RUNS,P,part,require,load_release,audit_patch,
                            json,hashlib,np,io,Path,replay_and_revert)
import concurrent.futures as cf
import tempfile,time,urllib.request
BASE='https://huggingface.co/Qwen/Qwen3.5-0.8B/resolve/'+BASE_REVISION+'/model.safetensors-00001-of-00001.safetensors'
LOG='https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/'+REVISION+'/exp8_math/'
SIZE=1746942600
def fetch(url,offset=None,n=1_000_000):
    for trial in range(3):
        try:
            h={'Accept-Encoding':'identity'}
            if offset is not None:
                h['Range']=f'bytes={offset}-{offset+n-1}'
            with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=65) as res:
                if offset is not None:
                    require(res.status==206 and res.headers.get('Content-Range')==f'bytes {offset}-{offset+n-1}/{SIZE}','span')
                else:
                    require(res.status==200,'status')
                raw=res.read(n+1)
                require((len(raw)==n if offset is not None else 0<len(raw)<=n),'response size')
                return raw
        except (OSError,TimeoutError) as e:
            if trial==2:
                raise RuntimeError('fetch failed '+str((type(e).__name__,getattr(e,'code',None),offset,n))) from None
            time.sleep(2+trial)
def download(root):
    names=[P+'edit/edit.npz',P+'edit/manifest.json',P+'work_notes/frozen_weights_manifest.json']
    for k in RUNS:
        names+=[f'eval/{k}/merged.json',*(part(k,i) for i in range(10))]
    def worker(name):
        p=root/name
        if not p.exists():
            raw=fetch(LOG+name)
            p.parent.mkdir(exist_ok=True,parents=True)
            with p.open('xb') as fh:
                fh.write(raw)
    with cf.ThreadPoolExecutor(3) as pool:
        list(pool.map(worker,names))
    return load_release(root)
def fp(x):
    a=(x.astype('<u4')<<16).view('<f4').astype(float)
    require(np.isfinite(a).all(),'nonfinite')
    return a
def direction(before,after):
    d=after-before
    u,s,_=np.linalg.svd(d,full_matrices=False)
    a=u[:,0]
    projected=np.outer(a,a@before)
    alpha=-np.vdot(projected,d)/np.vdot(projected,projected)
    norm=np.linalg.norm
    return dict(top_energy=float(s[0]**2/(s@s)),alpha_estimate=float(alpha),
        delta_rel_selected=float(norm(d)/norm(before)),
        alpha6_relative_residual=float(norm(d+6*projected)/norm(d)),
        axis_norm_ratio=float(norm(a@after)/norm(a@before)),
        axis_cosine=float(np.vdot(a@after,a@before)/norm(a@after)/norm(a@before)))
def run(root):
    data=download(root)
    print('bundle verified',flush=True)
    support=audit_patch(data,None)
    desc=json.loads(data[P+'edit/manifest.json'])
    header=fetch(BASE,0,65536)
    size=int.from_bytes(header[:8],'little')
    require(8+size<=len(header),'header')
    index=json.loads(header[8:size+8])
    result={}
    with np.load(io.BytesIO(data[P+'edit/edit.npz']),allow_pickle=False) as patch:
        for j,layer in enumerate(['15','19']):
            meta=desc['tensors'][j]
            info=index[meta['name']]
            start,end=info['data_offsets']
            require(info['dtype']=='BF16' and meta['shape']==info['shape']==[1024,3584],'metadata')
            require(0<=start<end<=SIZE-size-8 and end-start==7340032,'size')
            idx,val=patch[f't{j}_idx'],patch[f't{j}_val']
            cache=root/('span-'+layer)
            if cache.exists():
                raw=cache.read_bytes()
            else:
                raw=fetch(BASE,8+size+start,end-start)
            require(hashlib.sha256(raw).hexdigest()==meta['base_sha256'],'base digest')
            if not cache.exists():
                with cache.open('xb') as f:
                    f.write(raw)
            before=np.frombuffer(raw,dtype='<u2')
            replay_and_revert(before,idx,val,meta)
            arr=before.copy()
            arr[idx]=val
            columns=np.unique(idx%3584)
            get=lambda t:fp(t.reshape(1024,3584)[:,columns])
            result[layer]=dict(base=meta['base_sha256'],edited=meta['edited_sha256'],span_bytes=len(raw),
                reverted=True,support=support[layer],**direction(get(before),get(arr)))
            print('replayed',layer,flush=True)
    print(json.dumps(dict(tensors=result,source=BASE,header_bytes=size,weights_identical_after_restore=True,
                          generation=False,new_agent_search=False)))
if __name__=='__main__':
    import sys
    if len(sys.argv)>1:
        dest=Path(sys.argv[1])
        dest.mkdir(mode=0o700,exist_ok=True)
        run(dest)
    else:
        with tempfile.TemporaryDirectory() as d:
            run(Path(d))
