"""Prediction has no access through the scoring interface. Export anonymous streams privately."""
from mass_edit import Extension,source,codes,digest,np,need,sha,save,json,top,read
from mass_store import SIZES
from mass_partition import dump,norm
STORE='1fc568f429657f04002f249c7cb65eb3d7d2ce2131592aa022abe8c5bde3f373'
def infer(d,data,bank,versions):
    b=(versions/'mass_store.json').read_bytes()
    need(sha(b)==STORE,'versions')
    record=json.loads(b)['models']
    lex=Extension()
    x=read(data,'test','x')
    X=lex.batch([s for pair in x for s in pair]).astype('<i4')
    requests={norm(s)for _,s,_,_ in lex.items}
    novel=[all(norm(s)not in requests for s in pair)for pair in x]
    def choose(X,C):
        return top(X@C.astype('<i4')).reshape(-1,2)
    outputs={}
    activations={}
    refs={}
    details={}
    for key in SIZES:
        entry=record[key]
        path=versions/entry['file']
        need(sha(path.read_bytes())==entry['sha256'],'file')
        H,W=source(bank,key,lex.M)
        with np.load(path,allow_pickle=False)as f:
            for name in f.files:
                a=f[name]
                need([digest(a),list(a.shape),a.dtype.str]==entry['arrays'][name],'tensor')
            need(W.tobytes()==f['parent'].tobytes(),'parent')
            checks={}
            for name,compiled in [('parent','before'),('all24','complete'),('selected','after')]:
                current=f[name]
                C=codes(H,current)
                need(np.array_equal(C,f[compiled]),'recompile')
                p=choose(X,C)
                need(np.array_equal(p,outputs.setdefault(name,p)),'cross-size')
                refs[name]=C
                # Pool real hidden rows before reading the 60 unquantized scores.
                f64=[];f32=[]
                for i in range(0,len(X),192):
                    z=X[i:i+192]@H
                    f64.extend(top(z@current.astype(float).T))
                    f32.extend(top(z.astype('<f4')@current.T))
                r=np.array(f64).reshape(-1,2);u=np.array(f32).reshape(-1,2)
                checks[name]=[int((r!=p).sum()),int((r!=u).sum())]
                if name=='selected':
                    outputs[key+'_float']=r
                    outputs[key+'_cast']=u
            current[:]=f['parent']
            need(current.tobytes()==W.tobytes()and np.array_equal(choose(X,codes(H,current)),outputs['parent']),'undo')
            details[key]=checks
    atom=X.copy();atom[:,lex.n:]=0
    masked=X.copy();masked[:,lex.cut:]=0
    outputs['simple']=choose(atom,refs['parent'])
    outputs['permuted']=choose(X,np.roll(refs['selected'],53,axis=0))
    outputs['noalias']=choose(masked,refs['selected'])
    need(np.array_equal(outputs['noalias'],outputs['parent']),'old keys')
    outputs['constant']=np.full((len(x),2),45,dtype='<i8')
    z={k:a.tolist()for k,a in sorted(outputs.items())}
    answer=dump(d,'mass_predictions.json',z)
    clean=dump(d,'mass_novel.json',novel)
    ids=dump(d,'mass_active.json',[np.flatnonzero(r).tolist()for r in X])
    versions={k:entry['sha256']for k,entry in record.items()}
    print('sealed',len(x),sum(novel),answer,flush=True)
    save(d,'mass_seal.json',dict(store=STORE,source=sha(open(__file__,'rb').read()),n=len(x),content=answer,
        active=ids,novel=clean,novel_count=sum(novel),max_active=int(X.sum(1).max()),versions=versions,
        streams={k:digest(v.astype('u1'))for k,v in outputs.items()},raw_vs_code_raw_vs_cast=details))
