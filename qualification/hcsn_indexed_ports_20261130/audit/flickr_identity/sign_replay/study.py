"""Test canonical CCA signs and bipolar first-passage transforms using the unchanged paired retrieval scorer."""
import argparse,hashlib,json,sys
from pathlib import Path

import numpy as np
import scipy


def digest(a):
    return hashlib.sha256(np.asarray(a,dtype='<f8',order='C').tobytes()).hexdigest()


def columns(a):
    i=np.argmax(abs(a),axis=0)
    mag=np.sort(abs(a),axis=0)
    return dict(pivot=i.tolist(),sign=np.sign(a[i,np.arange(a.shape[1])]).astype(int).tolist(),
                margin=(mag[-1]-mag[-2]).tolist(),column_sha256=[digest(a[:,j]) for j in range(a.shape[1])])


def atomic(path,body):
    tmp=path.with_suffix('.writing');tmp.write_bytes(body);tmp.replace(path)


def execute(o):
    sys.path.insert(0,str(o.original))
    import paired as orig
    out=o.output;out.mkdir(exist_ok=True,parents=True)
    frames=np.load(o.frames)
    img=frames['image'].reshape(8000,-1).astype('f8')
    txt=orig.lexical(o.names,o.captions)
    im=orig.center(img,6000);te=orig.center(txt,30000)
    it=im[:6000];tt=te[:30000]
    ia=orig.invroot(it.T@it/6000);ib=orig.invroot(tt.T@tt/30000)
    cov=it.T@tt.reshape(6000,5,-1).mean(1)/6000
    U,s,Vt=np.linalg.svd(ia@cov@ib,full_matrices=False)
    U=U[:,:32];V=Vt[:32].T
    A=ia@U;B=ib@V
    sign=np.array(columns(U)['sign'])
    oldim=orig.center(im@A,6000);oldte=orig.center(te@B,30000)
    info=dict(numpy=np.__version__,scipy=scipy.__version__,singular_values=s[:32].tolist(),
              singular_neighbor_gaps=(s[:32]-s[1:33]).tolist(),left_singular=columns(U),image_loading=columns(A),
              right_singular=columns(V),text_loading=columns(B),canon_column_sha256=columns(U*sign)['column_sha256'],
              canonical_training_image_sha256=digest(oldim[:6000]*sign),
              canonical_training_text_sha256=digest(oldte[:30000]*sign),
              frames_sha256=hashlib.sha256(o.frames.read_bytes()).hexdigest(),
              names_sha256=hashlib.sha256(o.names.read_bytes()).hexdigest(),captions_sha256=hashlib.sha256(o.captions.read_bytes()).hexdigest(),
              code_sha256=hashlib.sha256((o.original/'paired.py').read_bytes()).hexdigest(),
              price_sha256=hashlib.sha256((o.original/'price_table.json').read_bytes()).hexdigest())
    cell=orig.Boundary(json.loads((o.original/'price_table.json').read_bytes()))
    def rep(x,y,name,scale,head):
        function=name.removesuffix('_bipolar')
        a=cell.transform(x,function,scale);b=cell.transform(y,function,scale)
        if name.endswith('_bipolar'):
            a-=cell.transform(-x,function,scale);b-=cell.transform(-y,function,scale)
        if head=='refit':a,b,_=orig.cca(a,b)
        else:a,b=orig.center(a,6000),orig.center(b,30000)
        return a,b
    def score(x,y,name,scale,head,mode):
        vi,vt=rep(x,y,name,scale,head)
        if mode=='fit':return orig.ranks(vi[6000:7000],vt[30000:35000])
        return orig.ranks(vi[7000:],vt[35000:])
    if o.stage=='fit':
        atomic(out/'coordinates.json',(json.dumps(info,indent=2)+'\n').encode())
        np.savez_compressed(out/'train_coordinates.npz',U=U,A=A,B=B,s=s[:33],train_image=oldim[:6000],train_text=oldte[:30000])
        results={}
        for name in ('identity','tanh','finance','brownian','finance_bipolar','brownian_bipolar'):
            all_opts=[]
            for scale in ([1.] if name=='identity' else [.5,1.,2.]):
                for head in ('direct','refit'):
                    metric,_=score(oldim*sign,oldte*sign,name,scale,head,'fit')
                    all_opts.append(dict(scale=scale,head=head,r5=metric['5']['mean'],all=metric))
            results[name]=dict(choices=all_opts,selected=max(all_opts,key=lambda r:r['r5']))
        atomic(out/'selection.json',(json.dumps(results,indent=2)+'\n').encode())
        return
    selection=json.loads((out/'selection.json').read_text())
    assert hashlib.sha256((out/'selection.json').read_bytes()).hexdigest()==o.seal
    original=json.loads((o.original/'lexical/selection.json').read_text())['options']
    signs={}
    for val in o.other:
        env,filename=val.split('=',1);signs[env]=np.array(json.loads(Path(filename).read_text())['left_singular']['sign'])
    panels={}
    for method,v in selection.items():
        chosen=v['selected'];panels['canonical_'+method]=score(oldim*sign,oldte*sign,method,chosen['scale'],chosen['head'],'test')
    for env,desired in ([('original',sign)]+list(signs.items())):
        signed=sign*desired
        for name in ('identity','tanh','finance','brownian'):
            chosen=original[name]['selected'];panels[env+'_'+name]=score(oldim*signed,oldte*signed,name,chosen['scale'],chosen['head'],'test')
    boot=np.random.default_rng(81306).integers(0,1000,size=(5000,1000))
    res={}
    for k,(metric,per) in panels.items():
        rel={}
        for cmp in ('canonical_identity','canonical_tanh','canonical_brownian','canonical_finance','canonical_brownian_bipolar'):
            delta=per[:,1]-panels[cmp][1][:,1]
            rel[cmp]=dict(difference=float(delta.mean()),paired_95=np.quantile(delta[boot].mean(1),[.025,.975]).tolist())
        res[k]=dict(metric=metric,compared=rel)
    np.savez_compressed(out/'held_images.npz',**{k:q for k,(m,q) in panels.items()})
    atomic(out/'test.json',(json.dumps(dict(seal=o.seal,results=res,per_image_sha256=hashlib.sha256((out/'held_images.npz').read_bytes()).hexdigest()),indent=2)+'\n').encode())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('original','frames','names','captions','output'):p.add_argument(key,type=Path)
    p.add_argument('stage',choices=['fit','test']);p.add_argument('--seal');p.add_argument('--other',action='append',default=[])
    execute(p.parse_args())
