"""Small exact transport qualification and unchanged upstream FCS synthetic calls."""
from decimal import Decimal
from fractions import Fraction as F
from itertools import combinations_with_replacement
from audit_core import need, flow_bounds, flow_witness, unique_count, categories, holm

CATEGORY = ((1,1,1), (0,0,1), (0,1,0), (0,0,0))  # strict,lenient,parsed


def synthetic_row(index, before, after):
    result = {'example_id':index, 'gold':'synthetic-only'}
    for method, category in (('base',before), ('grpo',after), ('wsp',after)):
        for name, value in zip(('strict','lenient','parsed'), CATEGORY[category]):
            result[method+'_'+name] = value
    return result


def run(upstream_split):
    flows = []
    for before in range(4):
        for after in range(4):
            rows = [synthetic_row(0,0,0), synthetic_row(1,1,1), synthetic_row(2,before,after)]
            actual = upstream_split(rows)
            ds = CATEGORY[after][0]-CATEGORY[before][0]
            dl = CATEGORY[after][1]-CATEGORY[before][1]
            du = (before == 2)-(after == 2)
            need(ds == dl+du, 'exact one-cell FCS identity')
            for record in actual:
                for key, count in (('strict_gain',ds),('lenient_gain',dl),('recovered',du)):
                    need(abs(record[key]-100*count/3) < 1e-12, 'unchanged upstream FCS versus independent count')
            flows.append(dict(before=before, after=after, strict_delta=ds,
                              lenient_delta=dl, recovered_net_delta=du, upstream_output=actual))
    checked = 0
    for cells in combinations_with_replacement(range(16), 3):
        matrix = [[0]*4 for _ in range(4)]
        for cell in cells:
            matrix[cell//4][cell%4] += 1
        base = tuple(map(sum,matrix))
        edited = tuple(sum(matrix[i][j] for i in range(4)) for j in range(4))
        b = matrix[0][0]+matrix[1][0]
        lo,hi,_ = flow_bounds(base,edited,b)
        need(lo <= matrix[2][0] <= hi, 'true flow lies within identified bounds')
        for endpoint in (lo,hi):
            witness = flow_witness(base,edited,b,endpoint)
            need(witness[2][0] == endpoint, 'both exact endpoint witnesses')
        checked += 1
    need(checked == 816, 'all three-sample16-cell multiset matrices')
    decisions,_ = holm([F(i,1000) for i in range(1,21)])
    need(decisions == [True,True]+[False]*18, 'known Holm stop sequence')
    reverse,_ = holm([F(i,1000) for i in range(20,0,-1)])
    need(reverse == list(reversed(decisions)), 'Holm permutation equivariance')
    tied,_ = holm([F(3,1000)]*20)
    need(not any(tied), 'equal-p familywise rejection boundary')
    negative = [
        lambda: unique_count(Decimal('0.01'),1319),
        lambda: categories(4,3,5,10),
        lambda: flow_bounds((1,0,0,0),(0,1,0,0),1),
        lambda: flow_bounds((1,0,0,0),(0,0,0,2),0),
        lambda: flow_witness((0,0,1,0),(1,0,0,0),0,0),
        lambda: holm([F(0)]*19),
    ]
    rejected = 0
    for function in negative:
        try:
            function()
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('negative synthetic input accepted')
    return dict(complete=True, upstream_unmodified_FCS_fixture_calls=16,
        upstream_returned_method_rows=32, synthetic_flow_witness_inputs=816,
        synthetic_endpoint_witnesses=1632, holm_cases=3, negative_rejected=rejected,
        negative_expected=6, category_transitions=flows,
        real_model_forwards=0, BP_steps=0, published_raw_predictions_opened=0)
