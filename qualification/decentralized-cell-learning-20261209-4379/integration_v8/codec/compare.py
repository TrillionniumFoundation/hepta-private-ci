"""Compare fixed 168-key state encoders and an enriched observer on the same held-out profiles."""
from counts import *
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from scipy.sparse import csr_matrix,hstack
import time
REG=(.0003,.003,.03,.3,3.,30.,300.,3000.)
def dictionaries(qwen):
    f=DictVectorizer().fit_transform([{str(i)+'='+str(v):1. for i,v in enumerate(row['projection'])}for row in S])
    c=TfidfVectorizer(analyzer='char',ngram_range=(3,5),use_idf=False,lowercase=True).fit_transform(row['body']['state']for row in S)
    A=dict(identity=np.eye(len(S)),one_hot_fields=normalize(f).toarray(),char3_5_body=normalize(c).toarray())
    if qwen:
        raw=(RD/'q24.bin').read_bytes()
        assert len(raw)==168*1024*4
        h=sha(raw)
        doc=(RD/'VERIFIED.json').read_text()
        assert h in doc
        Z=np.frombuffer(raw,dtype='<i4').reshape(168,1024).astype(float)/2**24
        assert np.max(abs(la.norm(Z,axis=1)-1))<1.e-6
        A['qwen3_0_6b_q24']=normalize(Z)
        A['qwen_plus_fields']=np.hstack([A['one_hot_fields'],A['qwen3_0_6b_q24']])
    return A

def fast(C,F):
    # C contains weighted labels for each code. Eliminate empty rows using a dual normal equation.
    mass=C.sum(1)
    live=mass>0
    r=np.sqrt(mass[live])[:,None]
    A=F[live]*r
    Y=C[live]/r
    K=A@A.T
    val=F@A.T
    return lambda reg:val@direct(K,Y,reg)

def choices(ds,models,with_full):
    dm=ds.dm
    M,meta=collect(ds)
    assert meta['aggregate_sha']==json.loads((HERE/'counts.json').read_text())[dm]['aggregate_sha']
    C=M.astype(float)/2**30
    j=ds.train();X,Y,w=ds.batch(j)
    codes=np.array([code(dm,v[4])for v in ds.rows])
    idx,U,score=ds.judge('dev')
    vocab={};log={};locked={};mismatch={}
    for label,F in models.items():
        pred=fast(C,F)
        pred_by_reg={a:pred(a) for a in REG}
        log[label]={a:score(pred_by_reg[a][codes[idx]].argmax(1))['score'] for a in REG}
        reg=max(log[label],key=log[label].get)
        locked[label]=reg
        V=pred_by_reg[reg]
        vocab[label]=('map',V)
        # Independent ordinary row-wise training on the exact same encoder. Full payload never transmitted.
        g,h=mass(csr_matrix(F[codes[j]]),Y,w)
        ref=F@direct(g,h,reg)
        mismatch[label]=dict(max_abs_logit=float(abs(ref-V).max()),argmax_all_states=int((ref.argmax(1)!=V.argmax(1)).sum()))
    for label in (['teacher_v8','qwen_plus_full_v8'] if with_full else ['teacher_v8']):
        Z=ds.X if label=='teacher_v8'else hstack([ds.X,csr_matrix(models['qwen3_0_6b_q24'][codes])],format='csr')
        # Use a 168x768 cross coefficient for repeated states to avoid expanding raw matrix products.
        if label=='teacher_v8':
            G,H=mass(X,Y,w)
        else:
            F=models['qwen3_0_6b_q24'];K=csr_matrix((np.ones(len(j)),(np.arange(len(j)),codes[j])),shape=(len(j),len(F)))
            g,h=mass(X,Y,w)
            A=(X.T@K.multiply(w[:,None])).toarray()@F
            FC=K.T@(w[:,None]*Y)
            G=np.block([[g,A],[A.T,F.T@(FC.sum(1)[:,None]*F)]])
            H=np.vstack([h,F.T@FC])
        log[label]={a:score((Z[idx]@direct(G,H,a)).argmax(1))['score']for a in REG}
        reg=max(log[label],key=log[label].get)
        locked[label]=reg
        vocab[label]=('matrix',direct(G,H,reg))
    return vocab,dict(choices=locked,validation=log,precision=mismatch)
def run(qwen):
    Fs=dictionaries(qwen)
    label='full'if qwen else 'controls'
    dev,_=dataset('dev')
    frozen={};heads={}
    for dm,d in dev.items():
        heads[dm],frozen[dm]=choices(d,Fs,qwen)
        print(dm,frozen[dm]['choices'],flush=True)
    dv=HERE/(label+'_dev.json')
    dv.write_text(json.dumps(frozen,sort_keys=True,indent=1)+'\n')
    del dev
    sets,_=dataset('test')
    out={};profiles=defaultdict(dict)
    for dm,d in sets.items():
        ids,U,score=d.judge('test')
        idx=np.array([code(dm,d.rows[i][4])for i in ids])
        out[dm]={}
        for method,(group,W) in heads[dm].items():
            if group=='map':pred=W[idx].argmax(1)
            else:
                A=U if method=='teacher_v8'else hstack([U,csr_matrix(Fs['qwen3_0_6b_q24'][idx])],format='csr')
                pred=(A@W).argmax(1)
            z=score(pred)
            profiles[method].update(z.pop('by'))
            out[dm][method]=z
    full={m:float(np.mean(list(v.values())))for m,v in profiles.items()}
    diffs={m:paired(profiles[m],profiles['one_hot_fields'])for m in full}
    sets={m:paired(profiles[m],profiles['teacher_v8'])for m in full}
    info=dict(score=full,by_domain=out,vs_fields=diffs,vs_full=sets,dev_sha256=sha(dv.read_bytes()),plan_sha256=sha((HERE/'plan.json').read_bytes()))
    if qwen:
        info.update(q24_sha=sha((RD/'q24.bin').read_bytes()),raw_table_bytes=168*4096,
            compressed_table_bytes=len(zlib.compress((RD/'q24.bin').read_bytes(),6)))
    print(full,flush=True)
    (HERE/(label+'.json')).write_text(json.dumps(info,indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run('--qwen'in sys.argv)
