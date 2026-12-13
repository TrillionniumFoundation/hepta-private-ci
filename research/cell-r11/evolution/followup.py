"""Paired contrast of a decoder substitution, leaving the feedback path untouched."""
from evolve import HERE, online, np, json, gzip, csv, t

def evaluate(windows):
    trace=[]
    def observe(raw,phase,votes,ctx,author,past,methods,final,wallet,gate,scores):
        total=sum(methods)
        equal=ctx%2 if total==2 else int(total>2)
        trace.append((votes[gate],methods[author],equal,final))
    rows=[]
    for (n,h,_,_),base in zip(windows,online.policy(windows,observe),strict=True):
        data=bytes.fromhex(h)[n:]
        assert len(data)==len(trace)==base[1]
        hits=np.zeros(5,dtype=int)
        for byte,(gate,old,equal,protected)in zip(data,trace,strict=True):
            assert protected==(old if 1+hits[3]>hits[0] else gate)
            proposal=equal if 1+hits[4]>hits[0] else gate
            hits+=np.array([gate,old,equal,protected,proposal])==(byte>>7)
            assert min(hits[3:])>=hits[0]-1
        rows.append([base[0],len(data),*hits])
        trace.clear()
    return rows

if __name__=='__main__':
    with (HERE/'followup.csv').open('w')as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow('series window n gate author equal protected_author protected_equal'.split())
        for k in ['Weekly','Daily']:
            v=[]
            for name,_,_,windows in json.loads(gzip.decompress((HERE/(k+'.json.gz')).read_bytes())):
                table=evaluate(windows)
                wr.writerows([[name,*row]for row in table])
                v.append(np.mean([np.array(r[2:])/r[1] for r in table],axis=0))
            v=np.array(v)
            d=v[:,4]-v[:,3]
            print(k,v.mean(axis=0),d.mean(),d.mean()-t.ppf(.975,len(v)-1)*d.std(ddof=1)/np.sqrt(len(v)),np.sum(d>0),np.sum(d<0))
