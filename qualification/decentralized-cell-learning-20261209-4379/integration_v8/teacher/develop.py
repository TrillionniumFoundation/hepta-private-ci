from learner import *
def run():
    data,audit=dataset('dev')
    log={};select={}
    for dm,d in data.items():
        ids,x,score=d.judge('dev')
        out={};choice={}
        def tune(name,loss,src):
            i=d.train(src)
            X,Y,w=d.batch(i)
            G,H=mass(X,Y,w)
            vals={}
            for a in ([.03,.3,3.,30.,300.] if loss=='ridge' else [.3,3.,30.]):
                if loss=='ridge':W=direct(G,H,a)
                else:W,diag=empirical(X,Y,w,a,kind='logistic',niter=240)
                ret=score((x@W).argmax(1))
                vals[a]=[ret['score'],ret['tools'],ret['exact']]
            print(dm,name,vals,flush=True)
            out[name]=vals
            choice[name]=max(vals,key=lambda a:vals[a][0])
        for t in ('g','s','gs'):tune(t,'ridge',t)
        tune('logistic','logistic','gs')
        choice['baseline']=max('gs',key=lambda t:out[t][choice[t]][0])
        log[dm]=out;select[dm]=choice
    (D/'dev.json').write_text(json.dumps(dict(ledger=audit,validation=log,selection=select),indent=1,sort_keys=True)+'\n')
if __name__=='__main__':run()
