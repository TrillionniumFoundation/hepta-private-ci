"""Post-hoc matched-pixel replay of published video V2 scores and the frozen stem.
No fitting or new split. No calls to the upstream optimizers.
"""
import io,hashlib,json,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageFile
import PIL
HERE=Path(__file__).resolve().parent
HOME=HERE.parent
HOLD=HOME/'causal_motion_holdout_20261229'
SUB=HOME/'causal_subpixel_20261229'
sys.path[:0]=[str(HOLD),str(SUB)]
from retrieve import selection,sha,canonical,check_jpeg,require,file_name,NAMES
import subpixel
from score13 import sealed,MOTION


def source(root,oid,n):
    f=root/oid
    b=f.read_bytes()
    require(not f.is_symlink() and len(b)==n and hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid,'source bytes')
    return json.loads(b)


def panel(index,plan,folder,manifest):
    ImageFile.LOAD_TRUNCATED_IMAGES=False
    require(PIL.__version__=='13.0.0' and np.__version__=='2.3.5','runtime')
    data={}
    full=[]
    for row in selection(index,plan):
        path=folder/file_name(row)
        require(not path.is_symlink(),'JPEG')
        raw=check_jpeg(path.read_bytes(),row)
        with Image.open(io.BytesIO(raw)) as im:
            im.load()
            frame=im.convert('RGB').resize((32,32),Image.Resampling.BILINEAR).tobytes()
        data.setdefault(Path(row['name']).parent.name,[]).append(frame)
        full.append(frame)
    h=json.loads((HOLD/'HOLDOUT.json').read_bytes())
    require(sha(b''.join(full))==h['data']['rgb_sha256'],'same local 13')
    splits=manifest['splits']
    require(sorted(splits['test']+splits['validation'])==NAMES,'13 identity')
    identity={}
    for k in ('validation','test'):
        array=b''.join(v for s in splits[k] for v in data[s])
        identity[k]=sha(array)
        require(identity[k]==manifest['files'][k+'.npz']['raw_tensor_sha256'],'identical raw tensor')
    require(len(splits['test'])==6 and len(array)==6*24*32*32*3,'test set')
    frames=np.frombuffer(array,'u1').reshape(6,24,32,32,3).astype('f')/np.float32(255.)
    windows=np.stack([clip[t:t+8] for clip in frames for t in range(17)]).astype(float)
    return windows[:,:4],windows[:,4:],splits['test'],identity,h


def score(images,y,names):
    p=images.astype('<f4')
    err=(p.astype(float)-y)**2
    rows=err.reshape(6,17,4,-1).mean(3)
    return dict(mse=float(rows.mean()),captures=dict(zip(names,rows.mean((1,2)).tolist(),strict=True)),
                horizons=rows.mean((0,1)).tolist(),prediction_sha256=sha(p.tobytes())),rows


def compare(base,other,names):
    vals=[other['captures'][n]-base['captures'][n] for n in names]
    loo=[float((sum(vals)-v)/5) for v in vals]
    return dict(wins=sum(v>0 for v in vals),ties=sum(v==0 for v in vals),losses=sum(v<0 for v in vals),
                relative_reduction=1-base['mse']/other['mse'],mean_reduction=sum(vals)/6,
                exclude_one=[min(loo),max(loo)])


def run(index,plan,folder,public):
    sealed(HOLD,'b15ae716bc11f03ff1ab2ac2e01c402b4fc129770a197c7c6b639e334c08652e')
    sealed(SUB,'a6461798441b8d5776720f61b64d4f88a583969202595a665bcee7bdc313924e')
    sealed(MOTION,'21728ddf9d9c6b4d71b452f3fb39471f35145b909349903b59e027c60fa0d774')
    m=source(public,'9ae4d90f737a02c54b439cddded1a73df24e6bf8',2858)
    q=source(public,'bccaad8ae3f05d4560eec2a526438e4f2ea17b56',703714)
    x,y,names,pins,h=panel(index,plan,folder,m)
    require(q['passed'] and q['qualification_passed'],'published qualification')
    scores={}
    for k,v in q['test'].items():
        rows=np.asarray(v['window_horizon_mse']).reshape(6,17,4)
        caps=dict(zip(names,rows.mean((1,2)).tolist(),strict=True))
        require(abs(rows.mean()-v['mse'])<=1e-12 and all(abs(caps[n]-v['capture_mse'][n])<1e-12 for n in names),'aggregate')
        scores['V2_'+k]=dict(mse=float(rows.mean()),captures=caps,horizons=rows.mean((0,1)).tolist())
    last=x[:,-1]
    scores['copy'],copy=score(np.repeat(last[:,None],4,1),y,names)
    discrepancy=float(np.abs(copy.reshape(-1,4)-q['test']['copy_last']['window_horizon_mse']).max())
    require(discrepancy<=1e-12,'published copy windows')
    old=subpixel.old
    ev,g=subpixel.events(x)
    samples,physical=old.infer(ev,old.load_motion())
    def predict(k,v):
        scores[k]=score(subpixel.flow.decode(last,v),y,names)[0]
    direct=ev[:,0]/6+ev[:,1]/3+ev[:,2]/2
    predict('direct',direct)
    predict('latest',ev[:,2])
    predict('direct_gain',g*direct)
    for k in old.SIZES:
        predict(k,g*samples[k,'full'])
        predict(k+'_no_gain',samples[k,'full'])
        require(physical[k]['original_unchanged'] and physical[k]['forward_events']==816,'stem')
    comp={name:compare(scores['0.1B'],item,names) for name,item in scores.items() if name!='0.1B'}
    prev=h['results']['model']['0.1B']['scores']['normal']['capture_mse']
    prior={s:prev[s] for s in names}
    print('copy discrepancy',discrepancy)
    for k,v in scores.items():print(k,v['mse'],comp[k]['wins'] if k in comp else None)
    return dict(pins=pins,names=names,discrepancy=discrepancy,scores=scores,physical=physical,
                exploratory=True,new_independent_captures=0,primary_minus_old_input_precision={
                  s:scores['0.1B']['captures'][s]-prior[s] for s in names},comparisons=comp)


if __name__=='__main__':
    record=canonical(run(*map(Path,sys.argv[1:5])))
    out=HERE/'SIX.json'
    if sys.argv[5:]==['--record']:
        with out.open('xb') as f:f.write(record)
    require(out.read_bytes()==record,'matched replay')
    print(sha(record))
