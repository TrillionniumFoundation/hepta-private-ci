"""Accept or restore complete concept columns from the fixed 4-margin proposal."""
from mass_edit import Extension,read,source,codes,digest,edit,top,report,need,np,save,json,sha
def score(lex,X,table):
    return top(X@table)
def ledger(lex,X,Y,initial,candidate,keep):
    # Each approval sees only the corresponding new row at all addresses, in the ordered transaction.
    # Restrict the selection data to the English column, strict dev only.
    Y=np.asarray(Y)[keep,0];A=X[0::2][keep]
    old=score(lex,A,initial)
    logits=A@initial
    acts=[];picks=[]
    for j in range(lex.cut,lex.stop):
        pre=top(logits)
        attempt=logits+A[:,j,None]*(candidate[j]-initial[j])
        post=top(attempt)
        better=(pre!=Y)&(post==Y)
        worse=(pre==Y)&(post!=Y)
        g=int(better.sum());l=int(worse.sum())
        accept=g>=2 and l==0 and not np.any((old==Y)&(post!=Y))
        if accept:picks.append(j);logits=attempt
        acts.append([j,g,l,int((post!=pre).sum()),bool(accept)])
    need(np.all((old!=Y)|(top(logits)==Y)),'loss')
    return picks,acts

def construct(path,key,lex,picks):
    H,W=source(path,key,lex.M)
    X,y=lex.queries()
    accept=[i-lex.cut for i in picks]
    banned=[i for i in range(lex.stop)if i not in picks]
    perm=banned+picks+list(range(lex.stop,len(H)))
    need(sorted(perm)==list(range(512))and len(accept)>0,'partition')
    child,log=edit(H[perm],W,X[accept][:,perm],y[accept],len(banned),4)
    before=codes(H,W);after=codes(H,child)
    need(log['guarded']and np.array_equal(before[banned],after[banned]),'protection')
    return H,W,child,after,log

def run(d,data,bank):
    lex=Extension()
    keep=read(data,'dev','keep')
    X=lex.batch([s for pair in read(data,'dev','x')for s in pair])
    Y=np.array(read(data,'dev','y'))
    goal=list(range(lex.cut,lex.stop))
    H,W,_,C,_=construct(bank,'table',lex,goal)
    old=codes(H,W)
    picks,acts=ledger(lex,X,Y,old,C,keep)
    print(acts,picks,flush=True)
    approved=old.copy();approved[picks]=C[picks]
    P=top(X@approved).reshape(-1,2)
    O=top(X@old).reshape(-1,2)
    versions={}
    for key in ('table','0.1B','0.5B','1B'):
        h,w,v,c,rec=construct(bank,key,lex,picks)
        rec['same_codes']=bool(np.array_equal(approved,c))
        rec['same_dev']=bool(np.array_equal(P,top(X@c).reshape(-1,2)))
        rec['code']=digest(c)
        versions[key]=rec
    result=dict(selected=picks,ledger=acts,dev=report(P,Y,O),strict=report(P[keep],Y[keep],O[keep]),versions=versions)
    print(result['strict'],[v['same_codes']for v in versions.values()],flush=True)
    save(d,'mass_select.json',result)
