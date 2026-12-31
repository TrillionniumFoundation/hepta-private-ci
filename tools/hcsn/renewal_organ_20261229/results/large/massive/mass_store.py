"""Build child and undo weights with no evaluation text or targets."""
from mass_select import construct
from mass_edit import Extension,source,codes,digest,np,need,sha,save,json,top,margin
LOCK='c6203748bb490e52f558a66d466e1ef0506c94f4d11a0eddd17280e68db332ea'
SIZES=('table','0.1B','0.5B','1B')
def pack(d,bank,ledger):
    b=ledger.read_bytes()
    need(sha(b)==LOCK,'approvals')
    sel=json.loads(b)
    lex=Extension()
    results={};compiled={}
    X,y=lex.queries()
    for size in SIZES:
        h,w,child,C,r=construct(bank,size,lex,sel['selected'])
        _,_,full,F,t=construct(bank,size,lex,list(range(lex.cut,lex.stop)))
        rec=sel['versions'][size]
        need(r['child_digest']==rec['child_digest'] and digest(C)==rec['code'],'child')
        B=codes(h,w)
        need(np.array_equal(B,lex.M*16),'origin')
        arrays=dict(parent=w,selected=child,all24=full,before=B,after=C,complete=F)
        file=d/('intent_'+size+'.npz')
        with file.open('xb')as f:np.savez_compressed(f,**arrays)
        with np.load(file,allow_pickle=False)as f:
            for k,a in arrays.items():need(f[k].dtype==a.dtype and digest(f[k])==digest(a),'reload')
            current=f['parent']
            for name,Q in [('selected',C),('all24',F)]:
                current[:]=f[name]
                need(np.array_equal(codes(h,current),Q),'stored codes')
                current[:]=f['parent']
                need(current.tobytes()==w.tobytes(),'rollback')
        x=file.read_bytes()
        record={k:[digest(v),list(v.shape),v.dtype.str] for k,v in arrays.items()}
        results[size]=dict(file=file.name,sha256=sha(x),size=len(x),arrays=record,
          planned=sel['selected'],margin_all=[float(margin(X@Q/16,y).min())for Q in (B,C,F)],
          satisfied=[int((top(X@Q)==y).sum())for Q in (B,C,F)])
        print(size,len(x),sha(x),results[size]['satisfied'],flush=True)
        for name,Q in [('before',B),('after',C),('complete',F)]:
            need(np.array_equal(Q,compiled.setdefault(name,Q)),'interchange')
    save(d,'mass_store.json',dict(ledger=LOCK,models=results))
