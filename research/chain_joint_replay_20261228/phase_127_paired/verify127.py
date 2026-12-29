"""Recount anonymous historical pairs using only Python's standard library."""
from collections import defaultdict
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
PIN = '060510289b4484107ac95be35745b8e7d94b6099dbbc549cdaa14fd47b0d6064'


def check(ok, name):
    if not ok:
        raise ValueError(name)


def pp(x):
    return round(float(100*x), 6)


def bounds(n,a,b):
    check(0 <= a <= n and 0 <= b <= n and n > 0, 'margins')
    lo,hi = max(0,a+b-n),min(a,b)
    return dict(both=[lo,hi], only_left=[a-hi,a-lo], only_right=[b-hi,b-lo],
                neither=[n-a-b+lo,n-a-b+hi], disagreement=[a+b-2*hi,a+b-2*lo],
                union=[a+b-hi,a+b-lo])


def grouped_bounds(sizes,x,y):
    """Sharp if per-group sizes and the global four cells are fixed, assignments lost."""
    check(len(sizes)>0 and min(sizes)>0 and 0<=x and 0<=y and x+y<=sum(sizes), 'sizes')
    w = sorted(Q(1,s*len(sizes)) for s in sizes for _ in range(s))
    top = lambda count: sum(w[len(w)-count:],Q())
    bottom = lambda count: sum(w[:count],Q())
    return bottom(x)-top(y),top(x)-bottom(y)


def read(name,pin):
    b=(HERE/name).read_bytes()
    check(sha256(b).hexdigest()==pin,name)
    return json.loads(b)


def hits(z):
    a=z['arms']
    check(len(a)==len(set(a)), 'duplicate arm')
    for f,row in z['rows']:
        check(type(f) is int and f>=0 and len(row)==len(a) and set(row)<=set('01'), 'row')
    return {k:sum(int(r[j]) for f,r in z['rows']) for j,k in enumerate(a)}


def paired(z,left,right,axis='file'):
    i,j=[z['arms'].index(k) for k in [left,right]]
    groups=defaultdict(list)
    cells=[0]*4
    for f,row in z['rows']:
        g=f if axis=='file' else z['groups'][f][{'crate':0,'class':1}[axis]]
        x,y=int(row[i]),int(row[j])
        groups[g].append(x-y)
        cells[3-2*x-y]+=1
    sizes=[len(d) for d in groups.values()]
    differences=[sum(d) for d in groups.values()]
    rates=[Q(t,s) for t,s in zip(differences,sizes)]
    n,k,t=sum(sizes),len(sizes),sum(differences)
    check(k>=2, 'group count')
    m=sum(rates,Q())/k
    both,a,b,zero=cells
    unknown=bounds(n,both+a,both+b)
    for key,value in zip(['both','only_left','only_right','neither'],cells):
        lo,hi=unknown[key]
        check(lo<=value<=hi,'marginal bounds')
    range_pp=lambda seq:[pp(min(seq)),pp(max(seq))]
    lo,hi=grouped_bounds(sizes,a,b)
    check(lo<=m<=hi,'weighted bounds')
    return dict(left=left,right=right,axis=axis,n=n,left_correct=both+a,right_correct=both+b,
                both_left_right_neither=cells,paired_oracle_correct=both+a+b,
                oracle_extra_over_right=a,gap=t,pooled_pp=pp(Q(t,n)),groups=k,
                singleton_groups=sizes.count(1),largest_group=max(sizes),
                inverse_weight_concentration=round(float(Q(n*n,sum(s*s for s in sizes))),6),
                win_loss_tie=[sum(v>0 for v in rates),sum(v<0 for v in rates),rates.count(0)],
                equal_difference=str(m),equal_pp=pp(m),
                delete_one_group_pooled_pp=range_pp([Q(t-v,n-s) for v,s in zip(differences,sizes)]),
                delete_one_group_equal_pp=range_pp([(k*m-r)/(k-1) for r in rates]),
                bounds_if_only_margins=unknown,
                equal_pp_bounds_if_group_placements_lost=[pp(lo),pp(hi)])


def main():
    z=read('projection127.json',PIN)
    local=read('pins.json',z['local'])
    private=read('private_pins.json',z['private'])
    check(len(private)==18 and len(local)==24, 'provenance')
    a,b=z['consumer'],z['later']
    first,second=hits(a),hits(b)
    check(list(first.values())==a['scores']['consumer'] and a['calibrated']=='expert2','consumer')
    p=paired(a,'original','expert1')
    q=paired(b,b['primary'],b['reference'])
    r=paired(b,b['primary'],b['reference'],'crate')
    s=paired(b,b['primary'],b['reference'],'class')
    check((p['n'],p['left_correct'],p['right_correct'],p['groups'])==(190,119,125,26),'early')
    check((q['n'],q['left_correct'],q['right_correct'],q['groups'])==(546,422,429,85),'late')
    check(len(b['groups'])==85 and r['groups']==6 and s['groups']==3,'mapping')
    archive=a['phase47']
    check(p['both_left_right_neither']==[archive[k] for k in ('both','composed_only','expert1_only','neither')],'phase47 counts')
    for key,expected in [('pooled_pp','micro_pp'),('equal_pp','macro_pp'),('paired_oracle_correct','paired_ceiling'),
                         ('delete_one_group_equal_pp','drop_file_macro_pp'),('delete_one_group_pooled_pp','drop_file_micro_pp')]:
        check(p[key]==archive[expected],'phase47 '+key)
    ceiling=sum(any(row[a['arms'].index('expert'+str(i))]=='1' for i in range(3)) for _,row in a['rows'])
    check(ceiling==archive['three_expert_ceiling'],'expert oracle')
    for record in [q,r]:
        ref=b['phase82'][record['axis']]
        check(record['both_left_right_neither']==ref['counts'] and record['n']==ref['assigned'] and
              all(record[k]==ref[k] for k in ['equal_pp','equal_difference','pooled_pp','groups']),'phase82')
    check(b['stops']==['NO_CLOSED_PRIOR','NO_DESIGN','NO_EXTERNAL_WINDOWS'],'holds')
    check(all(row[b['arms'].index('expert1')]==row[b['arms'].index('best_single')] for _,row in b['rows']),'single')
    trend=[paired(b,'quadratic'+str(i),'lexical'+str(i)) for i in (1,2,3)]
    obj=dict(schema='history127.1',projection_sha256=PIN,local_pins=len(local),private_pins=len(private),
        private_commits=sorted({item['commit'] for item in private.values()}),
        consumer=dict(scores=first,calibration=dict(zip(a['arms'],a['scores']['calibration'])),
            versus_best_expert_on_panel=p,versus_calibrated_expert=paired(a,'original',a['calibrated']),
            versus_lexical=paired(a,'original','lexical'),three_expert_oracle=ceiling,
            panel=a['consumer'],file_overlap_changed=a['file_overlap_changed']),
        later=dict(scores=second,filters_reported=b['filters'],file=q,crate=r,class_equal=s,
            same_panel_generation_pairs=[[e['left_correct'],e['right_correct']] for e in trend]),
        review=dict(phase7_new_clusters=0,phase11_prospective_tasks_admitted=0,
             phase82_observed_windows=0,phase82_eligible_new_windows=0,stops=b['stops'],
             decision='HOLD',action='NO_UPDATE',adoption_authorized=False,
             independent_generations_demonstrated=False,model_execution=False))
    print(json.dumps(obj,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
