"""Load the assigned split-clock weight patches, without data access or row reconstruction."""
import os,sys,json,io,zlib,base64,time
from hashlib import sha256
from pathlib import Path
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
import torch
import version_probe as vp
vp.torch=torch
torch.set_num_threads(2)
PINS={"1":[498830,"86af4446dc9f24ee6f3cd2b11d04d03afc7ab6f3fce5aa46120179ca4623d374"],"01":[321898,"4872825985a8b8f6c78bca7f2a46357137350fddbf19a7043e4fb062180cb635"],"05":[436327,"a2863b7afebdf4f8e733bf6e149762c307b6893dccd9e51452d3f60ee4ef31b4"]}
SIZES={'0.1B':'01','0.5B':'05','1B':'1'}
ARM=('parent','spectral','first','last')
def check(ok,what):
    if not ok:raise ValueError(what)
def digest(b):return sha256(b).hexdigest()
def unpack(file,size):
    n,pin=PINS[SIZES[size]]
    check(file.stat().st_size==n,'length')
    data=file.read_bytes()
    check(digest(data)==pin,'bundle')
    obj=json.loads(data)
    check(obj['schema']=='hepta.joint.split.replacement.v1' and obj['base']['size']==size,'schema')
    groups={}
    for k,item in obj['replacements'].items():
        check(0<item['bytes']<140000000,'extent')
        raw=zlib.decompress(base64.b64decode(item['data'],validate=True))
        check(len(raw)==item['bytes'] and digest(raw)==item['raw_sha256'],'patch')
        with np.load(io.BytesIO(raw),allow_pickle=False) as f:
            arr={name:f[name] for name in f.files}
        check(all(v.dtype==np.dtype('<f4') and np.isfinite(v).all() for v in arr.values()),'F32')
        groups[k]=arr
        if k=='child':check(digest(raw)==obj['base']['body'],'body')
    check(set(groups)=={'child',*('page_'+k for k in ARM)},'branches')
    return obj['base'],groups

def fingerprint(model,manifest):
    params=dict(model.named_parameters())
    h=sha256()
    for row in manifest['tensors']:
        k=row['name']
        h.update(k.encode()+sha256(memoryview(params[k].detach().numpy()).cast('B')).digest())
    return h.hexdigest()
class Stem:
    """One current physical body. Immutable page choices for independent readouts."""
    def __init__(self,src,directory,size,file=None):
        sys.path.insert(0,str(src.resolve()))
        from tools.hcsn.direct_stem_20261227 import consumer,program
        self.file=file or HERE/'weights'/('stem_patch_'+SIZES[size]+'.json')
        self.spec,groups=unpack(self.file,size)
        check(Path(program.__file__).resolve().is_relative_to(src.resolve()) and
              Path(consumer.__file__).resolve().is_relative_to(src.resolve()),'script origin')
        check(program.compiler_source_hash()==self.spec['compiler'],'compiler')
        raw=(directory/'manifest.json').read_bytes()
        check(digest(raw)==self.spec['manifest'],'manifest')
        self.manifest=json.loads(raw)
        self.model,ticket=consumer.load_direct_stem(directory)
        check(ticket['cpu_rng_unchanged'] and vp.payload(self.model,self.manifest)==self.spec['assigned'],'base')
        self.forward=consumer.forward_checked
        self.patch=groups.pop('child')
        self.pages={}
        for k in ARM:
            v=groups['page_'+k]
            check(v['w'].shape==(20,self.model.config.width) and v['b'].shape==(20,),'readout')
            self.pages[k]=torch.from_numpy(v['w']),torch.from_numpy(v['b'])
        params=dict(self.model.named_parameters())
        self.saved={}
        for name,data in self.patch.items():
            target=params[name][:len(data)]
            check(tuple(target.shape)==data.shape and not target.requires_grad,'site')
            self.saved[name]=target.detach().numpy().copy()
        self.active=False
        self.changed=0
    def switch(self,active):
        check(type(active)==bool and active!=self.active,'transition')
        new=self.patch if active else self.saved
        m=dict(self.model.named_parameters())
        before=self.saved if active else self.patch
        for name,a in before.items():
            check(torch.equal(m[name][:len(a)],torch.from_numpy(a)),'stale rows')
        count=0
        for name,a in new.items():
            t=m[name][:len(a)]
            value=torch.from_numpy(a)
            count+=int((value!=t).sum())
            t.copy_(value)
            check(torch.equal(t,value),'assign')
        self.active=active
        self.changed=count
        check(count==self.spec['changed'],'diff')
        if not active:check(vp.payload(self.model,self.manifest)==self.spec['assigned'],'original')
    def hidden(self,z):
        from joint_split import stream,read
        check(self.active,'inactive')
        seq=stream(z,self.spec['calibration'])
        return torch.cat([read(self.forward(self.model,x)['hidden']) for x in seq.split(40)])
    def classify(self,h,arm):
        check(self.active and arm in self.pages,'inactive readout')
        w,b=self.pages[arm]
        return torch.cat([torch.nn.functional.linear(h,w[i:i+4],b[i:i+4]) for i in range(0,20,4)],1)

@torch.inference_mode()
def verify(src,official,size,data,file):
    import joint_stem as joint
    from joint_split import stream
    started=time.monotonic()
    s=Stem(src,official/size,size,file)
    # The load path is complete before test data is touched.
    s.switch(True)
    identity=fingerprint(s.model,s.manifest)
    z,_,_=joint.inputs(data)
    h=s.hidden(z)
    results={}
    for arm in ARM:
        q=s.classify(h,arm)
        check(q.isfinite().all(),'finite')
        results[arm]=q.reshape(-1,2,10).argmax(2).numpy()
    a=s.classify(h,'first')
    for k in ('last','parent','spectral'):s.classify(h,k)
    check(torch.equal(s.classify(h,'first'),a) and fingerprint(s.model,s.manifest)==identity,'shared read')
    buf=io.BytesIO()
    np.savez(buf,**results)
    test=digest(buf.getvalue())
    reference='b1523605c6fd318c2e48c6553c870f6c6e0ea02aa468ede2289694a1bf7a32c2'
    s.switch(False)
    stopped=False
    try:s.classify(h,'first')
    except ValueError:stopped=True
    check(stopped,'disabled')
    s.switch(True)
    check(fingerprint(s.model,s.manifest)==identity,'reload')
    h2=s.hidden(z[:40])
    exact=torch.equal(h[:40],h2)
    s.switch(False)
    return dict(size=size,changed=s.changed,base=s.spec['assigned'],child=identity,
        count=len(results)*len(z)*2,choices=test,verified_choices=test==reference,
        patch_sha256=digest(s.file.read_bytes()),restore_twice=True,disabled_rejected=stopped,
        bit_exact_first_batch=exact,readout_does_not_modify_body=True,assigned_without_samples=True,
        seconds=time.monotonic()-started,passes=(test==reference and exact))
if __name__=='__main__':
    src,official,size,base=sys.argv[1:5]
    patch=Path(sys.argv[5]).resolve() if len(sys.argv)==6 else None
    print(json.dumps(verify(Path(src),Path(official),size,Path(base),patch),sort_keys=True,indent=2))
