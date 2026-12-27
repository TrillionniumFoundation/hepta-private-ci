"""Public consistency tests for training bounds, policy choices and native replays."""
import itertools
from fractions import Fraction
from reveal_bound import example
import verify_extension as ev
from verify_extension import read,sha,check,close

BACKBONES=('phase','plain','joined')
MODES=('single','preset','feedback')
SOURCE='forward-inputs.json'


def native(d,m):
    n=d['native']
    check(n['native']==2*n['nodes']==m and max(n['errors'])<1.e-12
          and n['min_eigen_floor']>0 and n['max_condition']<310,'conditional regressions')


def history(name,d,n,m):
    native(d,m)
    r=d['execution']
    h=read(name+'-native')
    check(r['first']==r['stop']+r['buy']==28*n==h['rows'] and
          r['reads']==r['buy']==r['lookups']==h['reads'] and
          r['unique_carries']==84 and r['stop']==h['stop'],'single history')
    check(h['calls']==4*(h['rows']+h['reads']) and h['mismatch']==0 and
          h['refused_before_read']==2*h['rows'] and h['rejected_late']==h['reads']
          and d['trace']==h['trace'],'native debits')
    check(d['max_error']<1e-12 and d['max_rounding']<1.e-8,'continuous and grid')


def effect(pair,x,y):
    close(pair['delta'],x-y,'comparison')
    check(0<=pair['win']+pair['loss']<=7 and
          pair['delete_one'][0]<=pair['delete_one'][1],'people')


def quality(r,risk,fee):
    check(len(r['quality'])==4 and min(r['quality'])>=-3 and max(r['quality'])<=1
        and r['expected_resource']<=r['max_resource']+1.e-11<=16+2.e-11,'resources')
    close(r['billed'],fee*r['paid']*15/16+r['expected_resource']/16,'bill')
    check(r['ce']<=r['mean']+1e-11,'Jensen')
    if risk in ('fixed','neutral'):
        close(r['value'],r['ce' if risk=='fixed' else 'mean'],'target')
        close(r['reveal_only'],0.,'collapse')


def fitted(poly):
    name='wealth' if poly else 'forward'
    d=read(name+'-freeze')
    check(d['source']==sha(SOURCE) and d['build']==sha('downside-build.json'),'inputs')
    native(d,1800)
    risks=(1,2) if poly else ('fixed','neutral','forward','constant')
    check(len(d['models'])==27*len(risks),'training grid')
    for view,risk,fee,mode in itertools.product(BACKBONES,risks,[0,1,4],MODES):
        row=d['models'][f'{view}_{risk}_{fee}_{mode}']
        r=row['options']
        check(set(r)==(set('03') if mode=='single' else set('0123')),'masks')
        a='wealth' if poly else 'value'
        best=max(o[a] for o in r.values())
        close(r[str(row['selected'])][a],best,'selection')
        close(max(o[a]+o['gap'] for o in r.values()),best+row['gap'],'support')
        check(0<=row['gap']<=2e-7 and len(row['file'])==64,'accuracy')
        for c,u in r.items():
            if poly:
                rho=risk+.75
                close(u['wealth'],(1+(1-rho)*u['utility'])**(1/(1-rho))-risk,'inverse')
                check(u['tree_error']<1.e-10 and u['derivative_error']<1.e-10 and
                      u['resource']<=16+1.e-10 and u['sensitivity']>0,'isoelastic recursion')
            else:
                quality(u,risk,fee)
            if c in ('0','3'):
                close(u['probability' if poly else 'paid'],int(c)//3,'extreme')
    return d['models']


def forward():
    d=read('forward-results')
    s=read('forward-inputs')
    check((s['sources'],s['people'],s['encoding_rows'])==(29,7,116) and
          (d['sources'],d['people'],d['encoding_rows'])==(28,7,112)
          and s['frozen']==sha('join-freeze.json'),'samples')
    for k in BACKBONES:
        check(s['features'][k]['last']==[8,7,7,7] and sum(d['occupied'][k])==28,'gates')
    replay=d['replay']
    check(replay['labels']==174 and replay['gram']==replay['training_features']==
          replay['evaluation_features']==0,'restored')
    a=fitted(False)
    check(d['frozen']==sha('forward-freeze.json') and a.keys()==d['models'].keys(),'forward')
    history('forward',d,len(a),1800)

    def val(key):
        return d['models'][key]['score']['ce']
    for key,row in d['models'].items():
        k,r,h,m=key.split('_')
        check(row['selected']==a[key]['selected']==3,'observed')
        quality(row['score'],r,int(h))
        close(val(key),row['always'],'all bought')
        close(val(key),row['grid'],'grid',1.e-8)
        if m=='feedback':
            pair=d['comparisons'][key[:-9]]
            for label,target in [('preset',f'{k}_{r}_{h}_preset'),('single',f'{k}_{r}_{h}_single'),
                                 ('mean',f'{k}_neutral_{h}_feedback'),('plain',f'plain_{r}_{h}_feedback')]:
                effect(pair['vs_'+label],val(key),val(target))
    return d

def sweep(d):
    baselines=fitted(True)
    price=read('stop-freeze')
    z=read('stop-results')
    check(price['source']==sha(SOURCE) and z['prices']==sha('stop-freeze.json') and
          z['base']==sha('forward-results.json') and z['wealth']==sha('wealth-freeze.json')
          and z['max_repeat']==0 and len(z['models'])==486,'selection tables')
    history('stop',z,486,6600)
    records={}
    for k,grid in price['models'].items():
        rows=grid['price']
        check(grid['mixed']==[i for i,r in enumerate(rows) if r['feedback']['code'] in (1,2)]
              and len(rows)==len(grid['conditional'])==16,'transition set')
        for j in (0,1):
            lower,upper=grid['threshold'][j]['bracket']
            check(0<lower<=upper<16 and upper-lower<.0001,'switch interval')
        for fee,row in enumerate(rows):
            v=row['feedback']
            check(v['separation']<1.e-10 and v['values'][v['code']]==max(v['values']),'separable')
            for j,(lo,hi) in enumerate(grid['conditional'][fee]):
                check(lo<=hi and (hi>=-1e-9 if v['code']>>j&1 else lo<=1e-9),'conditional')
                if fee:
                    check(hi<=grid['conditional'][fee-1][j][1]-1/256+1.e-7,'monotone')
            for m,r in row.items():
                check(0<=r['gap']<=r['max_gap']+1.e-12<=2.e-7 and len(r['file'])==64,
                      'training gap')
                records[f'{k}_{fee}_{m}']=r['code']
    records.update({key:v['selected'] for key,v in baselines.items()})
    check(records.keys()==z['models'].keys(),'all evaluated')
    def val(key):
        return z['models'][key]['net']
    reads=0
    for k,r in z['models'].items():
        kind,risk,h,mode=k.split('_')
        code=records[k]
        check(code==r['selected'],'frozen')
        occupied=d['occupied'][kind]
        n=sum(v for i,v in enumerate(occupied) if (code>>(i//2))&1)
        check(r['reads']==n,'actual purchases')
        reads+=n
        if code in (0,3):
            close(r['net'],r['always' if code else 'never'],'extremes')
        if k in d['models']:
            close(val(k),d['models'][k]['score']['ce'],'matched original')
        if k in baselines:
            check(r['derivative']<1.e-10 and r['tree']<1.e-10 and r['sensitivity']>0,'recursion')
        close(val(k),r['rounded'],'rounded',1.e-8)
        if mode=='feedback':
            prefix=k[:-9]
            for label,key in [('preset',prefix+'_preset'),('single',prefix+'_single'),
                       ('exponential',f'{kind}_fixed_{h}_feedback'),('plain',f'plain_fixed_{h}_feedback')]:
                effect(z['comparisons'][prefix][label],val(k),val(key))
    check(reads==z['execution']['reads'],'read count')
    for i,r in zip((1,3),read('reveal-bound'),strict=True):
        check(r==example(i),'exact interval')
        lo,hi=map(Fraction,r['range_exact'])
        check(hi<0 if i==1 else lo>Fraction(1,256),'temporal preference')


if __name__=='__main__':
    sweep(forward())
    print(ev.count,'public checks')
