"""Online legal E6 execution, followed by dual-law scoring on immutable maps."""
from verify import ALL,e,check,np,ev,pack,sha
from train import GROUPS
TEST=2012167897
BOOT=2012167898
COUNTS=['state_flips','plan_mismatch','root_mismatch','plan_vs_solve','belief_mae','legal_q_mae','states','legal_entries']

def arms():
    for k in GROUPS:
        for mode in (('clean',) if k=='clean' else ('clean','fault')):
            for name in ALL:
                yield k,mode,name
            if mode=='fault':
                yield k,mode,'adapter'
CASES=list(arms())

class Tree(ev.Plans):
    def encode(self,tag,mode,key):
        if tag=='clean':
            check(mode=='clean','null arm')
            return super().encode('drive','clean',key)
        return super().encode(tag,mode,key)
    def collect(self):
        records={k:self.walk(k) for k in CASES}
        baseline=('clean','clean','zero')
        base=records[baseline]
        count=[]
        unique=[]
        for arm,actions in records.items():
            group,mode,name=arm
            ref=records[group,mode,'solve']
            flips=total=0
            belief=loss=0.
            for key,top in base.items():
                wanted=self.infer(baseline,key)[0]
                q,a=self.infer(arm,key)
                mask=self.mask[key][1:4]
                error=abs(q-wanted)
                belief+=error[5]/2
                loss+=error[1:4][mask].sum()
                total+=int(sum(mask))
                flips+=int(a!=top)
            check(bool(flips)==(base!=actions),'common prefixes')
            if name=='adapter' or group=='clean' or (mode=='clean' and name=='zero'):
                check(not flips and not belief and not loss,'blank control')
            count.append([flips,int(actions!=base),int(actions[self.root]!=base[self.root]),
                        int(actions!=ref),belief,loss,len(base),total])
            unique.append(tuple(sorted(actions.items())))
        return unique,np.array(count)

def sample(p,actors,laws,check_cvar):
    t=Tree(p,actors)
    maps,counts=t.collect()
    choices=list(dict.fromkeys(maps))
    idx={u:k for k,u in enumerate(choices)}
    lawrows=[]
    for law in laws:
        oracle=e.CTX.Oracle(p,law,e.MODEL['confusion'])
        lawrows.append([ev.compact(*ev.payoff(t,oracle,path),check_cvar) for path in choices])
    return dict(audit=counts,link=[idx[u] for u in maps],law=lawrows,
                paths=sha(pack([sha(pack(u)) for u in maps])))

def weights(n=16):
    rng=np.random.default_rng(BOOT)
    return np.vstack((np.ones(n),rng.multinomial(n,np.ones(n)/n,size=2048)))/n

def run(actors,seed=TEST,n=512,blocks=16):
    cohort=e.worlds.sample(seed,n,'autograd')
    laws=ev.load_scoring()
    rows=[sample(p,actors,laws,j<2) for j,p in enumerate(cohort)]
    totals=sum(t['audit'] for t in rows)
    w=weights(blocks)
    book={}
    for i,arm in enumerate(CASES):
        flips,plans,root,vs,belief,loss,states,entries=totals[i]
        book[arm]={'diagnostics':[int(x) for x in (flips,plans,root,vs)]+[
                 belief/states,loss/entries if entries else 0.,int(states),int(entries)]}
    for k,name in enumerate(ev.LAWS):
        values={}
        for i,arm in enumerate(CASES):
            data=[r['law'][k][r['link'][i]] for r in rows]
            row=ev.pool(data,w)
            book[arm][name]=row[0].tolist()
            values[arm]=row[:,0].copy()
        for arm,j in values.items():
            tag,mode,method=arm
            for ref in ('zero','solve'):
                refkey=tag,mode,ref
                book[arm][name+'_vs_'+ref]=ev.interval(j,values[refkey])
    return dict(seed=seed,n=n,bootstrap=BOOT,blocks=blocks,worlds=sha(pack(cohort)),
                plans=sha(pack([r['paths'] for r in rows])),
                unique_plans=sum(len(r['law'][0]) for r in rows),
                diagnostics=COUNTS,columns=ev.COMPONENTS,pair=['delta','p025','p975'],
                results={'/'.join(k):v for k,v in book.items()})
