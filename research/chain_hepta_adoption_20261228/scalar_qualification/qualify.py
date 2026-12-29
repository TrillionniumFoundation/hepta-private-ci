def export(data):
    x,y,g,k=reconstruct(data)
    results=[]
    for fold in range(4):
        cuts=(g-1)//2
        test=cuts==fold
        train=(~test)&(cuts!=(fold+1)%4)
        people=sorted(map(int,np.unique(g[train])))
        for removed in people:
            ids=[i for i in people if i!=removed]
            signals=[parse_raw(raw_packet(x[g==i]))for i in ids]
            head=norm_bytes(combine(signals,merge_raw))
            raw=[feature_packet(design(normalize(x[g==i],head),'F'),y[g==i])for i in ids]
            a,b,c=map(decode,raw)
            coef,check=fit(pool(pool(a,b),c))
            packed=head+coef
            weights=np.frombuffer(coef,'<f4').astype('<f8')
            features=design(normalize(x[test],head),'F')
            out=features@weights[:-19].reshape(144,19)+weights[-19:]
            pred=out.argmax(1).astype('<i8')
            gap=np.diff(np.partition(out,-2,axis=1)[:,-2:],axis=1)[:,0]
            row=dict(fold=fold,removed=removed,subjects=ids,head=h(head),stats=list(map(h,raw)),
                     model=h(packed),expanded=h(head+weights.tobytes()),pred=h(pred.tobytes()),
                     hits=int(sum(pred==y[test])),gap=float(gap.min()),diagnostics=check)
            if fold==2 and removed==1:row['body']=base64.b64encode(packed).decode()
            results.append(row)
    return dict(stage='complete',numpy=np.__version__,origin=h(data),input=h(x.tobytes()),rows=results)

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
