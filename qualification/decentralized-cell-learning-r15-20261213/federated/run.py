"""Three local processes, merging first-tool and suffix moments. No data collection or RPC."""
import sys,struct,zlib,multiprocessing as mp,hashlib,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'sequence'))
from guard import N,w,r,windows,seq,gold,base,E,np,fit,constrained,score,KEYS,summary

T=base.shape[1]+103
C=27
P,Q=np.triu_indices(T)
S=len(P)
M=S+T*C
W=2*w.T+26*M

def moments(rows,lib):
    z=np.zeros(W,dtype='i4')
    ed=w.Editor(lib)
    ed.change(rows,1)
    z[:2*w.T]=ed.z.ravel()
    heads=z[2*w.T:].reshape(26,M)
    collect=[[] for _ in range(26)]
    for j,m in windows(rows):
        y=seq[j]
        for i,t in enumerate(y):
            m.enter(t,gold[j][i][1])
            h=np.concatenate((base[j],m.context()))
            collect[t-1].append((h,y[i+1] if i+1<len(y) else 0))
    for i,examples in enumerate(collect):
        if not examples:continue
        x,a=zip(*examples)
        x=np.asarray(x)
        assert x.shape[1]==T and np.isin(x,(0.,1.)).all()
        heads[i,:S]=(x.T@x)[P,Q]
        heads[i,S:]=(x.T@E[list(a)]).ravel()
    assert 0<=z.min() and z.max()<65536
    return z

def resolve(z,lib):
    ed=w.Editor(lib)
    ed.z[:]=z[:2*w.T].reshape(2,w.T)
    suffix={}
    for i,row in enumerate(z[2*w.T:].reshape(26,M)):
        if not row.any():continue
        b=row[S:].reshape(T,C).astype(float)
        a=np.empty((T,T))
        a[P,Q]=row[:S]
        a[Q,P]=row[:S]
        suffix[i+1]=(None,None,w.ridge(a,b))
    return ed.fit(),suffix

def check(z,rows,lib):
    assert np.all(z>=0)
    first,tail=resolve(z,lib)
    direct=fit(rows)
    assert w.dump(first)==w.dump(w.rebuild(rows))
    assert set(tail)==set(direct)
    h=hashlib.sha256(w.dump(first))
    for k in sorted(tail):
        b=tail[k][-1].astype('<f8').tobytes()
        assert b==direct[k][-1].astype('<f8').tobytes()
        h.update(bytes([k])+b)
    return first,tail,h.hexdigest()

def sender(spec):
    f,s,rows=spec
    assert np.array_equal(rows,np.unique(rows)) and (w.source[rows]==s).all()
    z=moments(rows,LIB)
    return bytes([f,int(s)])+zlib.compress(z.astype('<u2').tobytes(),1)

def receiver(messages,f,sources):
    acc=np.zeros(W,dtype='i4')
    pending=set(sources)
    for msg in messages:
        assert msg[0]==f and msg[1] in pending
        pending.remove(msg[1])
        raw=zlib.decompress(msg[2:])
        assert len(raw)==2*W
        acc+=np.frombuffer(raw,dtype='<u2')
    assert not pending
    return acc

def replay():
    global LIB
    LIB=w.native()
    out=np.zeros((N,len(KEYS)),int)
    reduced=np.zeros_like(out)
    result=[]
    with mp.get_context('fork').Pool(3) as pool:
        for f,groups,te in w.splits(True):
            tr=np.sort(np.concatenate(groups))
            sources=sorted(set(w.source[tr]))
            specs=[(f,s,tr[w.source[tr]==s]) for s in sources]
            msgs=pool.map(sender,specs,chunksize=1)
            assert len(msgs)==3
            z=receiver(msgs[::-1],f,sources)
            idx=f%3
            gone=msgs[idx]
            remain=[msg for i,msg in enumerate(msgs) if i!=idx]
            subset=tr[w.source[tr]!=sources[idx]]
            left=z-receiver([gone],f,[sources[idx]])
            assert np.array_equal(left,receiver(remain,f,set(sources)-{sources[idx]}))
            hashes=[]
            for counts,rows,a in [(z,tr,out),(left,subset,reduced)]:
                first,tail,digest=check(counts,rows,LIB)
                hashes.append(digest)
                scores=np.zeros((N,27))
                scores[te]=w.scores(first,te)
                seen={seq[j] for j in rows}
                for j,calls in constrained(te,scores,tail,'state',True,1.):
                    a[j]=score(j,calls,seen)
            result.append(dict(fold=f,ordered_sources=list(map(int,sources)),omitted=int(sources[idx]),
                    fit_rows=[len(tr),len(subset)],bytes=list(map(len,msgs)),hashes=hashes))
            print(f,file=sys.stderr,flush=True)
    assert all((v[:,0]==1).all() for v in [out,reduced])
    expected=json.loads((HERE.parent/'sequence'/'guard.json').read_text())
    assert hashlib.sha256(out.astype('<i4').tobytes()).hexdigest()==expected['score_sha256']['stop_state']
    return dict(folds=result,entries=W,features=T,raw_frame=2*W+2,compressed=sum(sum(row['bytes']) for row in result),
                full=summary(out),withdrawn=summary(reduced),zlib=zlib.ZLIB_RUNTIME_VERSION)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(replay(),sort_keys=True,indent=2))
