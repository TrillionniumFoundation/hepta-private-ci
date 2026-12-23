"""Independent formulas applied only to retained inputs and outputs."""
from fractions import Fraction as F

IDS = ('zero_error_count16_embedding', 'uniform_probabilities_stable_tie',
       'all_five_residual_sums', 'sharp_two_and_three_residual',
       'non_dyadic_probability', 'all_uniform_ranks_exact_mapping',
       'four_requested_horizon_values', 'horizon_and_stop_boundary',
       'one_step_quality_slack_sharp', 'prelog_CE_moment_ratio',
       'declared_uint32_envelope', 'invalid_exact_types_and_domains')
COUNTS = (2, 2, 10, 4, 1, 11, 4, 1, 1, 8, 1, 29)
TABLE = ((16, 2, F(3,40), F(231,1600), F(447,3200)),
         (16, 3, F(3,40), F(13347,64000), F(50043,256000)),
         (256, 2, F(3,640), F(3831,409600), F(3711,409600)),
         (256, 3, F(3,640), F(3669147,262144000), F(3444267,262144000)))


def horizon(delta, h, stop=F(0)):
    # Closed geometric expression; does not call/replay the producer recurrence.
    return F(0) if delta + stop == 0 else delta * (1 - (1-delta-stop)**h) / (delta+stop)


class Auditor:
    def __init__(self, words, io, store):
        self.words, self.io, self.store = words, io, store
        self.content = io.decode(io.json_load(words['QUALIFICATION_CONTENT.json']))
        self.groups = self.content['groups']
        self.rows, self.used, self.laws = [], set(), set()
        io.need(len(self.groups) == 12, 'Exactly twelve stored groups')
        for i, g in enumerate(self.groups):
            io.need(set(g) == {'id','index','passed','rows'} and g['passed'] is True,
                    'Exact passed group schema')
            io.same((g['id'], g['index'], len(g['rows'])), (IDS[i], i, COUNTS[i]),
                    'Fixed group order and count')
            name = f'groups/{i:02d}/RESULT.json'
            io.same(io.decode(io.json_load(words[name])), g, 'Content and original group result')
            self.used.add(name)

    def row(self, group, name, inp, expected=None, rejection=None, detail=None):
        index = sum(r['group'] == group for r in self.rows)
        item = self.groups[group]['rows'][index]
        p = f'groups/{group:02d}/rows/{index:02d}_{name}'
        iname = p + '.input.json'
        actual_input = self.io.decode(self.io.json_load(self.words[iname]))
        self.io.same(actual_input, inp, 'Original complete row input ' + p)
        self.io.need(item['name'] == name and item['passed'] is True, 'Exact row identity')
        self.used.add(iname)
        if rejection is None:
            self.io.need(set(item) == {'name','observed','passed'}, 'Observed row schema')
            oname = p + '.observed.json'
            self.io.same(item['observed'], dict(name=oname, **self.io.identity(self.words[oname])),
                         'Original observed descriptor')
            observed = self.io.decode(self.io.json_load(self.words[oname]))
            self.io.same(observed, expected, 'Every independently recomputed output ' + p)
            evidence = {'independent_expected': expected, 'arithmetic_detail': detail}
        else:
            self.io.need(set(item) == {'name','passed','expected_exception','original_trace'}
                         and item['expected_exception'] == 'ValueError', 'Rejection row schema')
            oname = p + '.rejection.original.txt'
            self.io.same(item['original_trace'],
                         dict(name=oname, **self.io.identity(self.words[oname])),
                         'Original complete exception descriptor')
            trace = self.words[oname].decode('utf-8')
            self.io.need(trace.startswith('Traceback (most recent call last):\n')
                         and trace.rstrip().splitlines()[-1] == 'ValueError: ' + rejection,
                         'Saved traceback exception and exact contract message')
            evidence = {'domain_violation': detail, 'original_exception_only': True,
                        'exceptions_reexecuted': False}
        self.used.add(oname)
        result = {'group': group, 'index': index, 'name': name, 'passed': True,
                  'input': dict(name=iname, **self.io.identity(self.words[iname])),
                  'observed': dict(name=oname, **self.io.identity(self.words[oname])),
                  **evidence}
        self.rows.append(result)
        self.store.json(f'checks/{group:02d}_{index:02d}_{name}.json', result)

    def law(self, group, name, p, total, n, tv):
        self.io.need(sum(p) == 1 and all(type(x) is F and x >= F(1,16) for x in p),
                     'Fixture probability domain')
        q = tuple(F(x,total) for x in n)
        base = tuple((x*total).numerator // (x*total).denominator for x in p)
        residual = tuple(x*total-b for x,b in zip(p,base))
        raised = tuple(i for i in range(5) if n[i]-base[i] == 1)
        k = total-sum(base)
        self.io.need(all(n[i]-base[i] in (0,1) for i in range(5)) and len(raised) == k,
                     'Every count is floor or one increment; residual count exact')
        self.io.need(all(residual[i] > residual[j] or
                         (residual[i] == residual[j] and i < j)
                         for i in raised for j in range(5) if j not in raised),
                     'Selected residuals dominate all unselected, index-stable ties')
        direct = sum((abs(x-y) for x,y in zip(p,q)),F(0))/2
        self.io.need(direct == tv == (k-sum((residual[i] for i in raised),F(0)))/total
                     and tv <= F(k*(5-k),5*total) <= F(6,5*total),
                     'Exact optimal rounding identity and TV bound')
        self.io.need(sum(n) == total and all(total//16 <= x <= 3*total//4 for x in n),
                     'Complete floor count law')
        thresholds = tuple(sum(n[:i]) for i in range(1,5))
        self.row(group,name,dict(p=p,M=total,expected_counts=n,expected_tv=tv),
                 dict(counts=n,q=q,thresholds=thresholds,tv=tv,
                      signed_errors=tuple(x-y for x,y in zip(p,q)),direct_tv=direct),
                 detail={'residuals':residual,'raised':raised,'k':k,'bound':F(6,5*total)})
        self.laws.add((total,n))

    def all_rows(self):
        for m in (16,256):
            self.law(0,str(m),tuple(F(v,16) for v in (12,1,1,1,1)),m,
                     (3*m//4,)+(m//16,)*4,F(0))
            self.law(1,str(m),(F(1,5),)*5,m,(m//5+1,)+(m//5,)*4,F(4,5*m))
        for g, ks in ((2,range(5)),(3,(2,3))):
            for m in (16,256):
                for k in ks:
                    b=(3*m//4-k,)+(m//16,)*4
                    p=tuple((F(v)+F(k,5))/m for v in b)
                    n=tuple(v+int(i<k) for i,v in enumerate(b))
                    self.law(g,f'{m}_{k}',p,m,n,F(k*(5-k),5*m))
        self.law(4,'thirds',(F(1,3),)+(F(1,6),)*4,16,(5,3,3,3,2),F(1,16))
        self.io.need(len(self.laws)==11, 'Eleven distinct retained laws')
        rank_points=0
        for m,n in sorted(self.laws):
            cuts=(0,)+tuple(sum(n[:i]) for i in range(1,6))
            # Inverse CDF checked by disjoint half-open interval membership.
            expected=tuple(a for a in range(5) for _ in range(n[a]))
            self.io.need(len(expected)==m and all(cuts[a]<=u<cuts[a+1]
                         for u,a in enumerate(expected)), 'Every rank has exactly one legal interval')
            self.row(5,f'{m}_'+'_'.join(map(str,n)),
                dict(M=m,counts=n,prefix=cuts[1:-1]),
                dict(chosen=expected,counts=tuple(expected.count(a) for a in range(5)),
                     thresholds=cuts[1:-1]), detail={'ranks':m,'intervals':tuple(zip(cuts,cuts[1:]))})
            rank_points+=m
        for m,h,d,g,s in TABLE:
            self.io.need(d==F(6,5*m) and g==horizon(d,h) and s==horizon(d,h,F(1,16)),
                         'Hand values equal independent closed form')
            self.row(6,f'{m}_{h}',dict(M=m,H=h,delta=d,expected=g,stop_expected=s),
                     dict(delta=d,generic=g,stop=s))
        boundary=tuple(dict(delta=d,H=h,stop_floor=s,value=horizon(d,h,s))
                       for d in (F(0),F(3,40),F(3,640)) for h in (0,1,2,3)
                       for s in (F(0),F(1,16)))
        self.io.need(all(0<=r['value']<=1-(1-r['delta'])**r['H']<=r['H']*r['delta']
                         for r in boundary),'All horizon boundary inequalities')
        self.row(7,'all_boundaries',dict(deltas=(F(0),F(3,40),F(3,640)),
                  horizons=(0,1,2,3),stop_floors=(F(0),F(1,16))),boundary)
        p=tuple((F(v)+F(2,5))/16 for v in (10,1,1,1,1))
        q=tuple(F(v,16) for v in (11,2,1,1,1))
        g=(0,0,1,1,1)
        ep=sum((a*b for a,b in zip(p,g)),F(0)); eq=sum((a*b for a,b in zip(q,g)),F(0))
        d=F(3,40)
        self.io.need(ep-eq==d, 'Sharp one-step bounded-quality difference')
        self.row(8,'sharp_quality',dict(p=p,M=16,g=g),
                 dict(q=q,Ep=ep,Eq=eq,loss=ep-eq,tight_lower=ep,tight_lower_preserved=False,
                      slack_lower=ep-d,slack_condition=True,slack_lower_preserved=True))
        for m,h,d,g,s in TABLE:
            for label,tau in (('generic',g),('stop',s)):
                ep=1+7*tau
                self.row(9,f'{m}_{h}_{label}',
                    dict(tv=tau,A=F(1),B=F(8),
                         generic_distribution_witness_not_strict_floor_rounding=True),
                    dict(Ep=ep,Eq=F(1),ratio=ep,swapped_max_ratio=ep,bound=ep,constant=F(1)),
                    detail={'log_or_exp_evaluated':False,'not_a_strict_floor_rounding_witness':True})
        m=4294967280; n=(3*m//4,)+(m//16,)*4
        cuts=tuple(sum(n[:i]) for i in range(1,5))
        self.io.need(sum(n)==m and all(0<=v<2**32 for v in n+cuts),
                     'Declared uint32 integer envelope')
        self.row(10,'uint32',dict(M=m,counts=n),dict(counts=n,thresholds=cuts,first=0,last=4))
        self.invalid_rows()
        self.io.need(rank_points==1376 and len(self.rows)==74, 'Every fixed observation checked')
        self.io.need([sum(r['group']==i for r in self.rows) for i in range(12)]==list(COUNTS),
                     'Complete row coverage')
        return {'groups':12,'rows':74,'rejections':29,'distinct_rank_laws':11,
                'rank_points':rank_points,'horizon_boundary_rows':24,
                'all_saved_numeric_fields_exact':True,
                'rejection_semantics':'Invalid domains independently checked; exceptions are original traces.',
                'transcendentals_or_candidate_or_model_executed':False}

    def invalid_rows(self):
        p=(F(1,5),)*5
        tests=[
            ('probability_list','probabilities',[list(p)],'not a tuple'),
            ('probability_float','probabilities',[(0.2,)*5],'not exact Fraction words'),
            ('probability_bool','probabilities',[(True,)+p[1:]],'bool is not Fraction'),
            ('probability_sum','probabilities',[(F(1,4),)*5],'sum is 5/4'),
            ('probability_floor','probabilities',[(F(0),)+(F(1,4),)*4],'probability below floor'),
            ('counts_list','IntegerLaw',[16,[12,1,1,1,1]],'not an immutable tuple'),
            ('counts_bool','IntegerLaw',[16,(12,True,1,1,1)],'bool is not an integer count'),
            ('counts_sum','IntegerLaw',[16,(11,1,1,1,1)],'sum is 15 instead of 16'),
            ('counts_floor','IntegerLaw',[16,(12,0,2,1,1)],'count below integer floor')]
        tests += [(f'M_{i}','denominator',[v],'type/range/multiple-of-16 violation')
                  for i,v in enumerate((True,0,15,17,2**32))]
        tests += [(f'rank_{i}','choose_rank',[v],'exact integer rank [0,16) violated')
                  for i,v in enumerate((True,-1,16,0.0))]
        tests += [(f'H_{i}','terminal_bound',[F(1,10),v],'exact integer horizon [0,256] violated')
                  for i,v in enumerate((True,-1,257))]
        tests += [
            ('negative_tv','terminal_bound',[F(-1,10),2],'negative TV'),
            ('negative_stop','terminal_bound',[F(1,10),2,F(-1,10)],'negative STOP mass'),
            ('incompatible_tv_stop','terminal_bound',[F(3,4),2,F(1,2)],'TV+STOP exceeds one'),
            ('float_tv','terminal_bound',[0.1,2],'TV is not exact Fraction'),
            ('bool_stop','terminal_bound',[F(1,10),2,True],'STOP is not exact Fraction'),
            ('ratio_below_one','moment_ratio_bound',[F(1,10),F(1,2)],'weight range ratio below one'),
            ('ratio_float','moment_ratio_bound',[F(1,10),8.0],'ratio is not exact Fraction'),
            ('ratio_tv_above_one','moment_ratio_bound',[F(2),F(8)],'TV exceeds one')]
        messages={
            'probabilities':'Five exact normalized probabilities with floor 1/16',
            'IntegerLaw':'Immutable five-action exact count law',
            'denominator':'Exact positive multiple of 16 in the declared uint32 profile',
            'choose_rank':'Exact rank in [0,M)',
            'terminal_bound':'Exact compatible per-state TV and common STOP lower bound',
            'moment_ratio_bound':'Exact TV and positive bounded-weight range ratio'}
        for name,func,args,why in tests:
            msg=messages[func]
            if name.startswith('H_'):
                msg='Exact finite decision horizon in this bounded arithmetic profile'
            self.row(11,name,dict(function=func,args=args),rejection=msg,detail=why)
