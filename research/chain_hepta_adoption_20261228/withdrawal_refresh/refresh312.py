"""Recompute transform and feature statistics after each public contributor withdrawal."""
import itertools,os,sys,struct,time,json,base64,zlib,traceback,urllib.request
from pathlib import Path
if 'feature_packet' not in globals():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sufficient_statistics'))
    from merge306 import (np,need,h,reconstruct,raw_packet,parse_raw,merge_raw,norm_bytes,
                         normalize,design,feature_packet,parse_feature,merge_feature,combine,solve,
                         assess,fit,affine)

def withdrawal(x,y,g,fold):
    cuts=(g-1)//2
    train=(cuts!=fold)&(cuts!=(fold+1)%4)
    test=cuts==fold
    people=sorted(map(int,np.unique(g[train])))
    signals={p:raw_packet(x[g==p])for p in people}
    old=norm_bytes(combine([parse_raw(signals[p])for p in people],merge_raw))
    need(len(people)==4 and test.sum()==2280,'fold')
    def evaluate(remove):
        active=[p for p in people if p!=remove]
        mask=train&(g!=remove)
        need(mask.sum()==3420,'retained')
        # Direct comparator recomputes every preprocessing reduction.
        a=x[mask].astype('float64')
        refheader=np.array([a.mean((0,1)),a.std((0,1))],dtype='<f8').tobytes()
        trainf=design(normalize(x[mask],refheader),'F')
        w,b=affine(fit(trainf,y[mask],'F',19))
        ref=design(normalize(x[test],refheader),'F')@w+b
        # The only reused inputs to pooling are raw statistics for survivors.
        start=time.monotonic_ns()
        fresh=norm_bytes(combine([parse_raw(signals[p])for p in active],merge_raw))
        t1=time.monotonic_ns()
        packets=[feature_packet(design(normalize(x[g==p],fresh),'F'),y[g==p])for p in active]
        t2=time.monotonic_ns()
        blocks=list(map(parse_feature,packets))
        live=design(normalize(x[test],fresh),'F')
        orders=[]
        for perm in itertools.permutations(range(3)):
            ww,bb,res=solve(combine([blocks[i]for i in perm],merge_feature))
            order=assess(live@ww+bb,ref,y[test])
            orders.append([order['changed'],order['max_error'],order['stable'],res])
            if perm==(0,1,2):primary=order
        # Rebuild participant-local cached terms under the previous header for comparison.
        stale=[parse_feature(feature_packet(design(normalize(x[g==p],old),'F'),y[g==p]))for p in active]
        w0,b0,_=solve(combine(stale,merge_feature))
        cached=assess(design(normalize(x[test],old),'F')@w0+b0,ref,y[test])
        return dict(excluded=remove,retained=active,primary=primary,stale=cached,reference=assess(ref,ref,y[test]),
            orders=orders,header=h(fresh),statistics=[h(t)for t in packets],
            ns=[t1-start,t2-t1],body=[len(fresh)*3,sum(map(len,packets))],
            raw=[x[mask].nbytes,y[mask].nbytes],direct_header=h(refheader),
            header_error=float(abs(np.frombuffer(refheader,'<f8')-np.frombuffer(fresh,'<f8')).max()))
    return dict(fold=fold,people=people,previous=h(old),reports=[evaluate(i)for i in people])

def export(data):
    x,y,g,k=reconstruct(data)
    return dict(stage='complete',numpy=np.__version__,origin=h(data),input=h(x.tobytes()),
                panels=[withdrawal(x,y,g,i) for i in range(4)])

def main():
    try:
        with urllib.request.urlopen('https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip',timeout=90) as response:
            data=response.read(170800011)
        need(len(data)<=170800010,'size')
        result=export(data)
    except Exception as e:
        result=dict(stage='incomplete',error=type(e).__name__,line=traceback.extract_tb(e.__traceback__)[-1].lineno,
                    http=getattr(e,'code',None))
    payload=base64.b64encode(zlib.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),9))
    need(len(payload)<=65536,'bound')
    with open('merge306.b64','wb') as f:f.write(payload)
if __name__=='__main__':main()
