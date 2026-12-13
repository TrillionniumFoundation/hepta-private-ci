from data import *
def extra(t,q,docs):
    tok=t.tok(q);terms=sorted(set(tok));pairs=sorted(set(zip(tok,tok[1:])))
    ch=(t.c[docs]@t.char.transform([q]).T).toarray().ravel()
    word=(t.m[docs]@t.vec.transform([q]).T).toarray().ravel()
    idf=t.idf;w=sum(idf.get(x,0)for x in terms)+1e-7
    out=[]
    for i,j in enumerate(docs):
        k=1.2*(.25+.75*t.L[j]/t.avg)
        tf=t.tf[j]
        match=[x for x in terms if x in tf]
        ph=[min(idf[x],idf[y])for x,y in pairs if (x,y)in t.phr[j]]
        bm=sum(idf[x]*2.2*tf[x]/(tf[x]+k)for x in match)
        cov=sum(idf[x]for x in match)
        length=t.L[j] or 1
        grid=round(1e6*bm)+2*round(1e6*sum(ph))+7*round(ch[i]*10*1e6)
        out.append([word[i],ch[i],bm,sum(ph),cov/w,len(match)/max(len(terms),1),max([idf[x]for x in match],default=0),length,len(tok),w,grid,i,
                    (ch[i]-word[i]),len(match)/length,len(ph)/max(1,len(pairs)),word[i]/(word[0]+1e-8)])
    return np.array(out)
def matrix(d,name,part,dest):
    docs,tasks,s=load(d,name,part,True);t=Tool(docs)
    vals=[];truth=[];gid={};ids=[];features=[];ns=[];groups=[]
    print(name,part,s,flush=True)
    for i,(hid,q,group,pool,y) in enumerate(tasks):
        x,top=t.cheap(q,pool);m=extra(t,q,top)
        if i%211==0:assert t.rerank(q,top)==top[int(m[:,10].argmax())]
        ids.append(key(q));features.append(x);ns.append(len(top));groups.append(gid.setdefault(group,len(gid)))
        vals.append(m);good={t.idx[j]for j in y};truth.extend(j in good for j in top)
    np.savez_compressed(dest/(name+part+'.npz'),x=features,docs=np.vstack(vals),y=truth,n=ns,h=ids,g=groups)
if __name__=='__main__':
    d=Path(sys.argv[1]);check(d)
    for k in sys.argv[2:]:
        name,part=k.split('-');matrix(d,name,part,d)
