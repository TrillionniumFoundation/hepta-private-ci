"""Pure construction of the fixed teacher's sufficient linear logit system."""
from fractions import Fraction as F
from terminal_action_interval import teacher_interval

STRICT_MARGIN=F(1,1<<40)


def make_system(records,logarithms,work,budget):
    if type(records) is not list or not 1<=len(records)<=1236:
        raise ValueError('bounded complete teacher support records')
    inequalities=[];zero_rows=[];descriptions=[]
    counts=dict(zero_equalities=0,fixed_slabs=0,unconstrained_fixed=0,
                submit_minus=0,submit_plus=0,interval_revalidations=0)
    for i,record in enumerate(records):
        budget();phi=record['feature49'];q=record['fixed_scores'];mask=record['mask'];target=record['teacher']
        if (len(phi)!=49 or any(type(v) is not F for v in phi) or phi[-1]!=1 or
            any(abs(v)>1 for v in phi[:-1]) or len(q)!=4 or any(type(v) is not F for v in q) or q[0]!=0):
            raise ValueError('exact original bounded hidden/fixed score axis')
        for value in (*phi,*q):work.value(value)
        if len(mask)!=6 or any(type(x) is not bool for x in mask) or not all(mask[a] for a in (0,4,5)):
            raise ValueError('original STOP and both submission actions legal')
        interval=teacher_interval(q,mask,target)
        counts['interval_revalidations']+=1
        if interval.empty or interval.record()!=record['saved_interval']:
            raise ValueError('same nonempty saved scalar-action interval')
        fixed=[a for a in range(4) if mask[a]];best=fixed[0]
        for action in fixed[1:]:
            if q[action]>q[best]:best=action
        c=q[best]
        if c<0:raise ValueError('legal zero STOP supplies nonnegative fixed maximum')
        start=len(inequalities);low=high=None
        if target<4:
            if target!=best:raise ValueError('teacher is first fixed winner')
            if c==0:
                kind='ZERO_EQUALITY';zero_rows.append((i,tuple(phi)));counts['zero_equalities']+=1
                inequalities.extend([dict(feature=i,sign=1,bound=F(0)),dict(feature=i,sign=-1,bound=F(0))])
            elif c>=1:
                kind='UNCONSTRAINED_FIXED';counts['unconstrained_fixed']+=1
            else:
                kind='FIXED_SLAB';low,high=logarithms.bounds(c);counts['fixed_slabs']+=1
                inequalities.extend([dict(feature=i,sign=1,bound=-low),dict(feature=i,sign=-1,bound=-low)])
        else:
            if not target in (4,5) or c>=1:raise ValueError('feasible original terminal teacher')
            low,high=logarithms.bounds(c)
            kind='STRICT_SUBMIT_MINUS' if target==4 else 'STRICT_SUBMIT_PLUS'
            counts['submit_minus' if target==4 else 'submit_plus']+=1
            inequalities.append(dict(feature=i,sign=-1 if target==4 else 1,
                                     bound=work.add(high,STRICT_MARGIN)))
        descriptions.append(dict(support_row=i,source=record['source'],teacher=target,
            fixed_winner=best,fixed_maximum=str(c),kind=kind,first_inequality=start,
            inequalities=len(inequalities)-start,
            log_lower=None if low is None else str(low),log_upper=None if high is None else str(high),
            strict_margin=str(STRICT_MARGIN) if target in (4,5) else '0'))
    if len(inequalities)>2472:raise RuntimeError('fixed row capacity')
    return dict(inequalities=inequalities,zero_rows=zero_rows,descriptions=descriptions,
                counts=counts,features=[tuple(r['feature49']) for r in records],
                strict_margin=STRICT_MARGIN,parameter_dimension=49,
                exact_zero_equalities_not_relaxed=True,inner_system_only=True)


def row_dot(row,features,beta,work):
    if type(row['feature']) is not int or not 0<=row['feature']<len(features) or row['sign'] not in (-1,1):
        raise ValueError('complete compact row index/sign')
    phi=features[row['feature']]
    if len(phi)!=49 or len(beta)!=49:raise ValueError('exact49 linear axis')
    value=work.sum(work.mul(a,b) for a,b in zip(phi,beta))
    return value if row['sign']==1 else -value


def check_rows(rows,features,beta,work,budget):
    if len(rows)>2472:raise ValueError('bounded complete row checks')
    failures=[];minimum=None
    for index,row in enumerate(rows):
        budget();slack=work.sub(row_dot(row,features,beta,work),row['bound'])
        minimum=slack if minimum is None else min(minimum,slack)
        if slack<0:failures.append(dict(row=index,feature=row['feature'],slack=str(slack)))
    return dict(rows=len(rows),violations=len(failures),failed_rows=failures,
                minimum_slack=None if minimum is None else str(minimum),
                all_exact_inner_rows_pass=len(failures)==0,
                checked_system='fixed rational inward thresholds and 2^-40 strict logit margin',
                original_open_system_infeasibility_claimed=False)
