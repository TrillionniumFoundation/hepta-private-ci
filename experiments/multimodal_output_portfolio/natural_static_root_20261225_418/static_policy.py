"""Exact reservation tariff and globally defined finite-plan training selection."""
from decimal import Decimal, localcontext
from fractions import Fraction as F

PROFILE = 'natural-static-root-memory-subsets.legacy-bundle-reserve.v1'
PLANS = tuple(format(i,'04b') for i in range(16))
ETA = 4
SETUP, INITIAL, STOP, COPY = F(1,1024), F(1,8), F(1,256), F(1,1<<24)
CE_TOLERANCE = Decimal('0.00000001')
MODEL_SHA = 'adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe'
MODEL_BYTES = 3309076


def bits(plan):
    if type(plan) is not str or plan not in PLANS:
        raise ValueError('One fixed four-bit plan in text/image/audio/video order')
    return tuple(x == '1' for x in plan)


def pair(value):
    if not isinstance(value,F):
        raise TypeError('Exact fee fraction')
    return [str(value.numerator),str(value.denominator)]


def from_pair(value):
    if not isinstance(value,list) or len(value)!=2 or any(type(x) is not str for x in value):
        raise ValueError('Canonical exact fraction pair')
    found=F(int(value[0]),int(value[1]))
    if pair(found)!=value:
        raise ValueError('Reduced canonical fraction')
    return found


def fee(plan,visible_counts,byte_counts):
    g=bits(plan)
    if (len(visible_counts)!=4 or len(byte_counts)!=4
            or any(type(v) is not int or v<0 for v in (*visible_counts,*byte_counts))):
        raise ValueError('Four nonnegative original input counts')
    return SETUP+STOP+(INITIAL if any(g) else 0)+COPY*sum(
        visible_counts[m] if g[m] else byte_counts[m] for m in range(4))


def select(panels):
    """Compare the complete fixed set; no running incumbent/epsilon nontransitivity."""
    if set(panels)!=set(PLANS):
        raise ValueError('All sixteen plans, including failed and direct-copy plans')
    rows=[]
    for rank,plan in enumerate(PLANS):
        p=panels[plan]
        eligible=(p['completed_deliveries']==8 and p['failed_deliveries']==0
                  and p['valid_four_output_probability']==1
                  and p['nonempty_text_probability']==1)
        row={'plan':plan,'rank':rank,'eligible':eligible}
        if eligible:
            ce=Decimal(p['pooled_ce_decimal'])
            cost=from_pair(p['expected_fee_exact'])
            if not ce.is_finite() or cost<0:
                raise ValueError('Finite reported CE and nonnegative exact fee')
            row.update(ce=ce,cost=cost)
        rows.append(row)
    eligible=[r for r in rows if r['eligible']]
    if not eligible:
        raise ValueError('No valid complete static plan; do not silently choose a failed baseline')
    with localcontext() as context:
        context.prec=90
        maximum=max(r['ce'] for r in eligible)
        boundary=maximum-CE_TOLERANCE
        band=[r for r in eligible if r['ce']>=boundary]
        selected=min(band,key=lambda r:(r['cost'],r['rank']))
        report=[]
        for r in rows:
            out={k:v for k,v in r.items() if k not in ('ce','cost')}
            if r['eligible']:
                out.update(pooled_ce_decimal=str(r['ce']),mean_fee_exact=pair(r['cost']),
                           difference_from_max_decimal=str(maximum-r['ce']),
                           in_tie_band=r['ce']>=boundary)
            report.append(out)
    return {'selected_plan':selected['plan'],'selected_rank':selected['rank'],
            'maximum_eligible_ce_decimal':str(maximum),'ce_tolerance_decimal':str(CE_TOLERANCE),
            'tie_boundary_decimal':str(boundary),'tie_band':[r['plan'] for r in band],
            'rule':'global maximum CE band, minimum exact mean fee, fixed plan rank',
            'candidates':report,'evaluation_used':False,
            'old_eight_candidate_gate_used':False,'both_splits_development':True}
