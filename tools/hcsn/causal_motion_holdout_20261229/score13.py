"""One locked generalization check on 13 captures. No images leave the process."""
from pathlib import Path
import sys,math,json,io
from fractions import Fraction as F
from retrieve import selection,file_name,NAMES,canonical,sha,require,check_jpeg
import numpy as np
from PIL import Image,ImageFile
import PIL

ROOT=Path(__file__).resolve().parent
SUB=ROOT.with_name('causal_subpixel_20261229')
MOTION=ROOT.with_name('causal_motion_eval_20261229')


def sealed(folder,expected):
    pin=(folder/'SHA256SUMS').read_bytes()
    require(sha(pin)==expected,'source commitments')
    for line in pin.decode().splitlines():
        h,name=line.split('  ')
        require(sha((folder/name).read_bytes())==h,'source '+name)


def prepare(entries,private):
    require(PIL.__version__=='13.0.0' and np.__version__=='2.3.5','library versions')
    ImageFile.LOAD_TRUNCATED_IMAGES=False
    jpeg=[]
    decoded=[]
    for row in entries:
        p=private/file_name(row)
        require(not p.is_symlink() and p.is_file(),'complete selection')
        raw=check_jpeg(p.read_bytes(),row)
        with Image.open(io.BytesIO(raw)) as im:
            require(im.format=='JPEG','format')
            im.load()
            rgb=im.convert('RGB').resize((32,32),resample=Image.Resampling.BILINEAR)
            decoded.append(rgb.tobytes())
        jpeg.append(sha(raw))
    buf=b''.join(decoded)
    receipt=dict(ordered_source_hashes=sha(canonical(jpeg)),rgb_sha256=sha(buf),rgb_bytes=len(buf),
                 frames=len(jpeg),entries_sha256=sha(canonical(entries)),pillow=PIL.__version__)
    frames=np.frombuffer(buf,dtype='u1').reshape(13,24,32,32,3).astype(float)/255.
    w=np.stack([c[i:i+8] for c in frames for i in range(17)])
    return w[:,:4].copy(),w[:,4:].copy(),receipt


def sign(w,l):
    n=w+l
    return F(sum(math.comb(n,j) for j in range(w,n+1)),2**n)


def compare(d):
    c=d['model']['0.1B']['scores']
    tests={**d['baselines'],**{k:v for k,v in c.items() if k!='normal'}}
    candidate=c['normal']['capture_mse']
    rows={}
    pv={}
    for k,r in tests.items():
        delta=[r['capture_mse'][s]-candidate[s] for s in NAMES]
        wins=sum(z>0 for z in delta)
        losses=sum(z<0 for z in delta)
        loo=[math.fsum(delta[:j]+delta[j+1:])/12 for j in range(13)]
        p=sign(wins,losses)
        pv[k]=p
        rows[k]=dict(wins=wins,losses=losses,ties=13-wins-losses,
                     mean_reduction=math.fsum(delta)/13,omit=[min(loo),max(loo)],p=str(p))
    top=F(0)
    for i,k in enumerate(sorted(pv,key=pv.get)):
        top=max(top,min(F(1),(len(pv)-i)*pv[k]))
        rows[k].update(holm=str(top),adjusted_p=float(top),significant=top<=F(1,20))
    return rows


def run(index,plan,source,old_subset,private):
    sealed(SUB,'a6461798441b8d5776720f61b64d4f88a583969202595a665bcee7bdc313924e')
    sealed(MOTION,'21728ddf9d9c6b4d71b452f3fb39471f35145b909349903b59e027c60fa0d774')
    sys.path.insert(0,str(SUB))
    import subpixel as sub
    sub.tests()
    r=sub.old.load_motion()
    require(sign(13,0)==F(1,8192) and sign(0,0)==1 and sign(1,1)==F(3,4),'sign')
    rows=selection(index,plan)
    if private is None:
        print('metadata only',len(rows),sha(canonical(rows)))
        return
    _,old,names=sub.old.inputs(source,old_subset)
    require(not {s for g in names.values() for s in g}&set(NAMES),'capture overlap')
    trainmean=old['train'].mean(axis=0)
    x,y,meta=prepare(rows,private)
    require(x.shape==(221,4,32,32,3) and x.shape==y.shape,'full windows')
    ev,g=sub.events(x)
    samples,physical=sub.old.infer(ev,r)
    out=sub.split(x,ev,g,NAMES,y,trainmean,samples,slice(None))
    pairs=compare(out)
    print('controls',{k:v['mse'] for k,v in out['baselines'].items()})
    for k,v in out['model'].items():
        print(k,v['function'],v['utility'],v['advantage'],v['scores']['normal']['mse'])
    print('versus persist',pairs['persist'],'versus explicit',pairs['direct'])
    return dict(data=meta,physical=physical,results=out,comparisons=pairs,
                training_steps=0,optimizer_steps=0,weights=sub.old.PIN,numpy=np.__version__)


if __name__=='__main__':
    paths=list(map(Path,sys.argv[1:6]))
    if len(sys.argv)==3:run(*paths,None,None,None)
    else:
        result=run(*paths)
        data=canonical(result)
        out=ROOT/'HOLDOUT.json'
        if sys.argv[6:]==['--record']:
            with out.open('xb') as f:f.write(data)
        require(out.read_bytes()==data,'replay')
        print(sha(data))
