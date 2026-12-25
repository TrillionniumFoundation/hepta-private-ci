"""Recompute account balances, nested-set dominance and cross-study identities."""
from pathlib import Path
import math
from verify_extension import check,close,sha,read
import verify_extension as ev

C=(4,8,8,16)


def money(v,cap,price):
    a=v['first']
    b=v['second']
    check(len(a)==len(b)==4 and min(*a,*b)>-1e-10,'allocations')
    combined=[x+y for x,y in zip(a,b)]
    check(max(combined)<1+1e-10 and v['price']<cap+1e-9,'resources')
    close(v['price'],sum(z*y for z,y in zip(C,combined)),'cost')
    check(v['ce']<=v['mean']+1e-10,'pooled')
    comp=v['components']
    gross=v['mean']+price*v['price']/256.
    check(gross<=sum(comp)/8+min(comp)/2+1e-10,'qualities')
    if 'active' in v:
        close(v['gross'],gross,'paid once')
        check(0<=v['saturated']<=1.+1e-12 and v['amount_max']<cap+1e-9,'saturation')
        check(all(0<=m<=1+1e-12 for m in v['active']),'active')


def bind(stem,n,lock=False):
    f=read(stem+'-freeze')
    r=read(stem+'-results')
    check(r['frozen']==sha(stem+'-freeze.json'),'receipt')
    data=f['weights' if lock else 'models']
    check(len(data)==n and set(data)==set(r['models']),'inventory')
    for name,m in data.items():
        d=m['solver']
        check(0<=d['gap']<2e-7 and d['attempts']<=4,'dual')
        parts=name.split('_')
        if stem=='downside':
            cap,k=16,int(parts[0])
        else:
            cap=int(parts[0])
            k=int(parts[1]) if stem!='resource' else 16
        money(r['models'][name],cap,k/16)
        if not lock:
            close(d['value'],m['training']['risk'],'training')
            money(m['training'],cap,k/16)
        else:
            check(d['value']>=m['base']-1e-10,'feasible base')
    return data,r


def difference(pair,a,b):
    close(pair['delta'],a-b,'contrast')
    check(pair['win']+pair['loss']<=8 and pair['delete_one'][0]<=pair['delete_one'][1],'people')


def nested(x,y):
    check(x['solver']['value']<=y['solver']['value']+y['solver']['gap']+1e-9,'feasible sets')


def resource():
    f,r=bind('resource',54)
    g,u=bind('marginal',54)
    z,l=bind('lock',126,True)
    check(read('marginal-freeze')['source']==sha('resource-freeze.json') and
          read('lock-freeze')['source']==sha('marginal-freeze.json'),'controls')
    for cap in (8,16,32):
        res=r['results'][str(cap)]
        check(res['max_gap']<2e-7,'upper')
        for kind in ('phase','plain'):
            for risk in ('fixed','neutral','rising'):
                prefix=f'{cap}_{kind}_{risk}_'
                a,b,c=[f[prefix+k] for k in ('single','preset','feedback')]
                nested(a,b)
                nested(b,c)
                for k in ('single','preset','feedback'):
                    row=r['models'][prefix+k]
                    check(row['ce']<=res['oracle']+1e-10,'target bound')
                    if risk!='rising':
                        close(row['risk'],row['ce' if risk=='fixed' else 'mean'],'objective')
            prefix=f'{cap}_{kind}_fixed_'
            for role in ('single','preset'):
                difference(res['contrasts'][kind+'_feedback_vs_'+role],
                           r['models'][prefix+'feedback']['ce'],r['models'][prefix+role]['ce'])
        for k in (0,1,2,4,8,16):
            prefix=f'{cap}_{k}'
            s=u['comparisons'][prefix]
            v=u['models'][prefix+'_feedback']['ce']
            check(s['coin_ce']<=s['average_ce']+1e-12,'Jensen')
            for role in ('single','preset','coin','average'):
                reference=s[role+'_ce'] if role in ('coin','average') else u['models'][prefix+'_'+role]['ce']
                difference(s[role],v,reference)
            if k==16:
                close(v,r['models'][str(cap)+'_phase_fixed_feedback']['ce'],'original fee',1e-8)
            if k not in (0,2,16):
                continue
            for kind in ('phase','plain'):
                base=prefix+'_'+kind
                ct=l['comparisons'][base]
                def ce(role):
                    return l['models'][base+'_'+role]['ce']
                close(ce('base'),u['models'][prefix+'_single']['ce'],'anchor')
                for role in ('early','late_preset','late','both','limited','proposal'):
                    difference(ct[role],ce(role),ce('base'))
                close(ct['first']+ct['second'],ct['both']['delta'],'attribution')
                close(ct['interaction'],ce('both')+ce('base')-ce('early')-ce('late'),'interaction')
                difference(ct['adaptation'],ce('late'),ce('late_preset'))
                for x,y in (('early','both'),('late_preset','late'),('limited','late'),('late','both')):
                    nested(z[base+'_'+x],z[base+'_'+y])
                if kind=='phase':
                    close(ce('both'),v,'unrestricted',1e-7)


def regression():
    f=read('downside-freeze')
    b=read('downside-build')
    a,r=bind('downside',72)
    check(f['source']==sha('resource-freeze.json') and f['build']==sha('downside-build.json'),
          'driver')
    check(b['source']['main']==sha('downside.rs') and
          f['checks']['trials']==72 and max(f['checks']['errors'])<1e-7,'tests')
    base=Path(__file__).resolve().parents[3]/'codex-rs'
    # The aggregate checks also run from a standalone export of the study.
    if (base/'hepta-types').is_dir():
        for key,pin in b['source'].items():
            if key=='main':
                continue
            p=base/key if '/' in key else base/'hepta-ndu'/'src'/(key+'.rs')
            check(ev.hashlib.sha256(p.read_bytes()).hexdigest()==pin,'native source')
    close(b['check'][0],.5-.2*(math.sqrt(.055)-.1),'native calibration')
    for report,n in ((f,37),(r,36)):
        m=report['native']
        check(m['nodes']==504 and m['native']==1008 and m['coordinates']==(n-1)*72,'dimensions')
        check(m['min_eigen_floor']>1e-9 and m['max_condition']<1e6 and m['max_exposure']<32 and
              max(m['errors'])<1e-10,'numeric')
    for label,group in r['comparisons'].items():
        for method in ('constant','forward','reverse'):
            def item(m):
                return a[label+'_'+method+'_'+m]
            for lhs,rhs in [('single','preset'),('single','locked'),('preset','feedback'),
                            ('locked','feedback')]:
                nested(item(lhs),item(rhs))
            for m in ('locked','preset','single','feedback'):
                key=label+'_'+method+'_'+m
                s=r['models'][key]
                check(s['risk']<=s['mean']+1e-12,'downside')
                for alt in ('constant','single'):
                    tag=method+'_'+m+'_vs_'+alt
                    if tag in group:
                        reverse='constant_'+m if alt=='constant' else method+'_single'
                        difference(group[tag],s['ce'],r['models'][label+'_'+reverse]['ce'])


if __name__=='__main__':
    resource()
    regression()
    print(ev.count,'resource checks passed')
