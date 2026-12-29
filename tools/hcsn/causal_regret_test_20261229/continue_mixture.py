"""Continue independent states. Nothing from the new files is used during warm-up."""
from hashlib import sha256
import math
from registry import HOME,DEV,CROSS,ARMS,Path,stream,verify,argparse
from run import (NAMES,K,EXPERTS,Adaptive,Reserve,Field,Bank,load,save,check,sha,digest,starting,
                 sources,state_save,np,softmax,to_prob,cols)
from witness import verify_step
from editor import combine

EXTRA=('rolling_frozen64','bayes_fresh','reserved_fresh')
ALL=NAMES+EXTRA


class Continue:
    def __init__(self,field,records):
        self.bank=Bank(field,records)
        self.head=Adaptive(K,field)
        self.gate=Reserve(K)
        self.local=Reserve(K)
        self.fresh=Reserve(K)
        self.total=np.zeros(len(ALL))
        self.start=None
        self.new=np.zeros_like(self.total)
        self.peak=np.full(K,-np.inf)
        self.tail=np.full(K,-np.inf)
        self.restarted=np.full(K,-np.inf)
        self.local_max=np.full(K,-np.inf)
        self.prefix_bayes=-np.inf
        self.source=None
        self.witness=sha256()

    def step_file(self,rows,side,old=False):
        check(bool(old)==(self.start is None),'phase')
        self.bank.begin()
        self.head.new_file()
        self.local.reset()
        stats=np.zeros(len(ALL))
        correct=np.zeros(len(ALL),dtype=np.int64)
        offers=sha256()
        counter=self.gate.t
        mass_left=0.
        for (_,j,y),x in zip(rows,side,strict=True):
            p=self.bank.predict(j,x)
            exact=softmax(-self.total[:K])@p
            q,direct=self.head.predict(j,p)
            main,left=self.gate.prepare(p,q)
            local,_=self.local.prepare(p,q)
            offer=to_prob(main)
            values=np.vstack([p,p.mean(0),exact,direct,q,offer,to_prob(local)])
            if old:
                self.witness.update(values.astype('<f8').tobytes())
            else:
                verify_step(self.gate,p,main)
                extra,_=self.fresh.prepare(p,q)
                verify_step(self.fresh,p,extra)
                ix=self.bank.edit.pending[0]
                frozen=combine(p[0],self.source[ix])
                added=np.stack([frozen,softmax(-self.new[:K])@p,to_prob(extra)])
                values=np.vstack([values,added])
            check(values.min()>0 and abs(values.sum(1)-1).max()<1e-12,'distributions')
            offers.update((' '.join(map(str,main))+'\n').encode('ascii'))
            mass_left+=left/sum(main)
            for event in (self.head,self.gate,self.local,self.bank):
                event.reveal(y)
            if not old:
                self.fresh.reveal(y)
            loss=-np.log(values[:,y])
            stats[:len(loss)]+=loss
            correct[:len(loss)]+=values.argmax(1)==y
            self.total[:len(loss)]+=loss
            g=NAMES.index('global')
            self.peak=np.maximum(self.peak,self.total[g]-self.total[:K])
            self.prefix_bayes=max(self.prefix_bayes,float((self.total[K+1]-self.total[:K]).max()))
            if not old:
                self.new+=loss
                self.tail=np.maximum(self.tail,self.new[g]-self.new[:K])
                self.restarted=np.maximum(self.restarted,self.new[-1]-self.new[:K])
                self.local_max=np.maximum(self.local_max,stats[g+1]-stats[:K])
        entry=self.bank.finish()
        return dict(n=len(rows),start=counter,source=entry['after'],digest=offers.hexdigest(),
                    wallet=[str(v) for v in self.gate.wallet],residual=digest(self.head.W),
                    free=mass_left/len(rows),nll=cols(stats/len(rows),ALL),correct=cols(correct,ALL))

    def warm(self,repo):
        previous=load(DEV/'results/report.json')['repos'][repo]
        for name,(r,x) in sources(CROSS/'data',repo):
            out=self.step_file(r,x,True)
            want=previous['files'][name]
            check(all(out[k]==v for k,v in want.items() if k!='nll') and
                  all(out['nll'][k]==v for k,v in want['nll'].items()),'prior mixture')
        check(self.witness.hexdigest()==previous['digest'],'old output')
        with np.load(DEV/'results'/(repo+'.npz'),allow_pickle=False) as data:
            check(int(data['t'].item())==self.gate.t and data['wallet'].tolist()==out['wallet'],'clock')
            for k,v in [('W',self.head.W),('local',self.head.local),('document',self.head.file),
                        ('share',self.head.share),('selector',self.head.selector)]:
                check(np.array_equal(data[k],v),'state '+k)
        self.source=self.bank.edit.z[0].copy()
        self.start=dict(clock=self.gate.t,head=out['residual'],source=out['source'],wallet=out['wallet'],
                        labels=int(self.bank.data.raw.count.sum()),loss=cols(self.total[:len(NAMES)],NAMES))
        return self.start

    def report(self,out,repo,results):
        check(max(self.peak.max(),self.restarted.max(),self.local_max.max())<self.gate.bound()+1e-8 and
              self.prefix_bayes<math.log(K)+1e-8,'regret')
        check(self.gate.t==self.start['clock']+sum(v['n'] for v in results.values()),'event clock')
        endpoints=state_save(out,repo,self.head,self.gate)
        return dict(warm=self.start,files=results,state=endpoints,prefix=cols(self.peak),
                    withheld_prefix=cols(self.tail),fresh_prefix=cols(self.restarted),local_prefix=cols(self.local_max),
                    bayes_prefix=self.prefix_bayes,readout=self.head.max_error,log_gap=self.head.max_log,
                    silent=self.head.silent,writes=self.head.writes,terminal=cols(self.total,ALL))


def run(path,out):
    verify()
    out.mkdir(exist_ok=False)
    field=Field('0.1B')
    start=starting()
    report=dict(seal=sha(HOME/'FREEZE.sha256'),identity=field.identity,repos={})
    for repo in ARMS:
        live=Continue(field,start)
        live.warm(repo)
        print(repo,'warm',live.start['clock'],flush=True)
        results={}
        for name,(r,x) in stream(path,repo):
            results[name]=live.step_file(r,x)
            if len(results)%32==0:
                print(repo,len(results),flush=True)
        report['repos'][repo]=live.report(out,repo,results)
        del live
    save(out/'mixture.json',report)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path)
    a.add_argument('--data',type=Path,default=HOME/'data')
    args=a.parse_args()
    run(args.data,args.out)
