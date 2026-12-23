"""Fixed twelve-group exact arithmetic cases; no model, RNG, optimizer or HIA."""
from fractions import Fraction as F

CASE_IDS = (
    'zero_error_count16_embedding', 'uniform_probabilities_stable_tie',
    'all_five_residual_sums', 'sharp_two_and_three_residual',
    'non_dyadic_probability', 'all_uniform_ranks_exact_mapping',
    'four_requested_horizon_values', 'horizon_and_stop_boundary',
    'one_step_quality_slack_sharp', 'prelog_CE_moment_ratio',
    'declared_uint32_envelope', 'invalid_exact_types_and_domains')
TABLE = (
    (16, 2, F(3,40), F(231,1600), F(447,3200)),
    (16, 3, F(3,40), F(13347,64000), F(50043,256000)),
    (256, 2, F(3,640), F(3831,409600), F(3711,409600)),
    (256, 3, F(3,640), F(3669147,262144000), F(3444267,262144000)))


def require(value, message):
    if not value:
        raise ValueError(message)


def run_group(index, m, record, reject, laws):
    """Callbacks retain input before call, observed output before checking."""
    def law_row(name, p, total, expected, expected_tv):
        def compute():
            law = m.largest_remainder(p, total)
            q = law.fractions()
            laws[(total, expected)] = law
            return dict(counts=law.counts, q=q, thresholds=law.thresholds(),
                tv=m.total_variation(p, q),
                signed_errors=tuple(v-w for v,w in zip(p,q)),
                direct_tv=sum((abs(v-w) for v,w in zip(p,q)), F(0))/2)
        def check(row):
            return (row['counts']==expected and row['q']==tuple(F(n,total) for n in expected)
                and row['tv']==row['direct_tv']==expected_tv
                and sum(row['counts'])==total
                and all(total//16<=n<=3*total//4 for n in row['counts']))
        return record(name, dict(p=p,M=total,expected_counts=expected,expected_tv=expected_tv),
                      compute, check)

    def family(total, k):
        b = (3*total//4-k,)+(total//16,)*4
        p = tuple((F(v)+F(k,5))/total for v in b)
        n = tuple(v+int(i<k) for i,v in enumerate(b))
        return p,n

    if index==0:
        for total in (16,256):
            law_row(str(total), tuple(F(v,16) for v in (12,1,1,1,1)), total,
                    (3*total//4,)+(total//16,)*4, F(0))
    elif index==1:
        for total in (16,256):
            law_row(str(total), (F(1,5),)*5, total,
                    (total//5+1,)+(total//5,)*4, F(4,5*total))
    elif index==2:
        for total in (16,256):
            for k in range(5):
                p,n = family(total,k)
                law_row(f'{total}_{k}', p,total,n,F(k*(5-k),5*total))
    elif index==3:
        for total in (16,256):
            for k in (2,3):
                p,n = family(total,k)
                law_row(f'{total}_{k}',p,total,n,F(6,5*total))
    elif index==4:
        law_row('thirds',(F(1,3),)+(F(1,6),)*4,16,(5,3,3,3,2),F(1,16))
    elif index==5:
        require(len(laws)==11,'Exactly eleven distinct earlier M16/256 laws')
        for (total,n),law in sorted(laws.items()):
            prefix = tuple(sum(n[:i]) for i in range(1,5))
            def compute(law=law,total=total):
                chosen = tuple(law.choose_rank(u) for u in range(total))
                return dict(chosen=chosen,counts=tuple(chosen.count(a) for a in range(5)),
                            thresholds=law.thresholds())
            def check(row,total=total,n=n,prefix=prefix):
                reference = tuple(sum(u>=cut for cut in prefix) for u in range(total))
                return row['chosen']==reference and row['counts']==n and row['thresholds']==prefix
            record(f'{total}_'+'_'.join(map(str,n)),dict(M=total,counts=n,prefix=prefix),
                   compute,check)
    elif index==6:
        for total,h,delta,generic,stop in TABLE:
            record(f'{total}_{h}',dict(M=total,H=h,delta=delta,expected=generic,stop_expected=stop),
                lambda total=total,h=h,delta=delta:dict(
                    delta=m.largest_remainder_bound(total), generic=m.terminal_bound(delta,h),
                    stop=m.terminal_bound(delta,h,F(1,16))),
                lambda row,delta=delta,generic=generic,stop=stop:
                    row==dict(delta=delta,generic=generic,stop=stop))
    elif index==7:
        def compute():
            return tuple(dict(delta=d,H=h,stop_floor=s,value=m.terminal_bound(d,h,s))
                for d in (F(0),F(3,40),F(3,640))
                for h in (0,1,2,3) for s in (F(0),F(1,16)))
        def check(rows):
            for row in rows:
                d,h,s,v = (row[k] for k in ('delta','H','stop_floor','value'))
                ref = d*sum(((1-d-s)**j for j in range(h)),F(0))
                if not (v==ref and 0<=v<=1-(1-d)**h<=h*d):
                    return False
                if (h==0 or d==0) and v!=0:
                    return False
                if h==1 and v!=d:
                    return False
            return len(rows)==24
        record('all_boundaries',dict(deltas=(F(0),F(3,40),F(3,640)),
               horizons=(0,1,2,3),stop_floors=(F(0),F(1,16))),compute,check)
    elif index==8:
        p,n = family(16,2)
        def compute():
            q=m.largest_remainder(p,16).fractions()
            g=(0,0,1,1,1)
            ep=sum((v*w for v,w in zip(p,g)),F(0))
            eq=sum((v*w for v,w in zip(q,g)),F(0))
            delta=m.largest_remainder_bound(16)
            return dict(q=q,Ep=ep,Eq=eq,loss=ep-eq,tight_lower=ep,
                tight_lower_preserved=eq>=ep,slack_lower=ep-delta,
                slack_condition=ep>=ep-delta+delta,slack_lower_preserved=eq>=ep-delta)
        record('sharp_quality',dict(p=p,M=16,g=(0,0,1,1,1)),compute,
            lambda r:r['q']==tuple(F(v,16) for v in n)
                and r['loss']==F(3,40) and not r['tight_lower_preserved']
                and r['slack_condition'] and r['slack_lower_preserved'])
    elif index==9:
        for total,h,_delta,generic,stop in TABLE:
            for tag,tau in (('generic',generic),('stop',stop)):
                def compute(tau=tau):
                    ep=1+7*tau;eq=F(1)
                    return dict(Ep=ep,Eq=eq,ratio=ep/eq,swapped_max_ratio=max(eq/ep,ep/eq),
                        bound=m.moment_ratio_bound(tau,F(8)),constant=m.moment_ratio_bound(tau,F(1)))
                record(f'{total}_{h}_{tag}',dict(tv=tau,A=F(1),B=F(8),
                       generic_distribution_witness_not_strict_floor_rounding=True),compute,
                    lambda r,tau=tau:r['ratio']==r['swapped_max_ratio']==r['bound']==1+7*tau
                        and r['constant']==1)
    elif index==10:
        total=4294967280
        n=(3*total//4,)+(total//16,)*4
        def compute():
            law=m.IntegerLaw(total,n)
            return dict(counts=law.counts,thresholds=law.thresholds(),
                        first=law.choose_rank(0),last=law.choose_rank(total-1))
        record('uint32',dict(M=total,counts=n),compute,
            lambda r:r['counts']==n and r['thresholds']==tuple(sum(n[:i]) for i in range(1,5))
                and all(0<=v<2**32 for v in n+r['thresholds'])
                and sum(n)==total and r['first']==0 and r['last']==4)
    elif index==11:
        p=(F(1,5),)*5
        n=(12,1,1,1,1)
        tests=[
            ('probability_list','probabilities',[list(p)]),
            ('probability_float','probabilities',[(0.2,)*5]),
            ('probability_bool','probabilities',[(True,)+p[1:]]),
            ('probability_sum','probabilities',[(F(1,4),)*5]),
            ('probability_floor','probabilities',[(F(0),)+(F(1,4),)*4]),
            ('counts_list','IntegerLaw',[16,list(n)]),
            ('counts_bool','IntegerLaw',[16,(12,True,1,1,1)]),
            ('counts_sum','IntegerLaw',[16,(11,1,1,1,1)]),
            ('counts_floor','IntegerLaw',[16,(12,0,2,1,1)])]
        tests += [('M_'+str(i),'denominator',[v]) for i,v in enumerate((True,0,15,17,2**32))]
        tests += [('rank_'+str(i),'choose_rank',[v]) for i,v in enumerate((True,-1,16,0.0))]
        tests += [('H_'+str(i),'terminal_bound',[F(1,10),v]) for i,v in enumerate((True,-1,257))]
        tests += [
            ('negative_tv','terminal_bound',[F(-1,10),2]),
            ('negative_stop','terminal_bound',[F(1,10),2,F(-1,10)]),
            ('incompatible_tv_stop','terminal_bound',[F(3,4),2,F(1,2)]),
            ('float_tv','terminal_bound',[0.1,2]),
            ('bool_stop','terminal_bound',[F(1,10),2,True]),
            ('ratio_below_one','moment_ratio_bound',[F(1,10),F(1,2)]),
            ('ratio_float','moment_ratio_bound',[F(1,10),8.0]),
            ('ratio_tv_above_one','moment_ratio_bound',[F(2),F(8)])]
        for name,function,args in tests:
            target=m.IntegerLaw(16,n).choose_rank if function=='choose_rank' else getattr(m,function)
            reject(name,dict(function=function,args=args),lambda target=target,args=args:target(*args))
        require(len(tests)==29,'Fixed twenty-nine exact-domain rejection rows')
    else:
        raise ValueError('Unknown fixed case group')
