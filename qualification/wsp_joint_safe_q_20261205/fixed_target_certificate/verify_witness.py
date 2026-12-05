"""Portable standard-library exact algebra; does not run the model or LP."""
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


def words(text, n):
    raw=bytes.fromhex(text)
    assert len(raw)==8*n
    values=struct.unpack('<'+'d'*n,raw)
    assert all(math.isfinite(x) for x in values)
    return tuple(F.from_float(x) for x in values)


def verify(path):
    raw=Path(path).read_bytes()
    witness=json.loads(raw)
    assert witness['schema']=='hepta.joint-safe.portable-box-contradiction.v1'
    delta,epsilon=F(witness['delta']),F(witness['epsilon'])
    assert delta==F(1,2**20) and epsilon==F(1,2**35)
    theta=[words(x,49) for x in witness['original_Q_rows_f64_le_hex']]
    assert len(theta)==3
    lower,upper=list(map(F,witness['lower'])),list(map(F,witness['upper']))
    assert lower==[F(-16)]*147+[F(0)]*147 and upper==[F(16)]*294
    total=[F(0)]*294; weighted_rhs=F(0); indices=set(); sum_y=F(0)
    for row in witness['rows']:
        index=row['index']; assert 0<=index<32094 and index not in indices; indices.add(index)
        y=F(row['y']); assert y>0; sum_y+=y
        context=row['context']
        if 'description' in context:
            assert index<31799
            d=context['description']; winner,opponent=d['winner'],d['opponent']
            assert winner!=opponent and context['legal'][winner] and context['legal'][opponent]
            hidden=words(context['hidden_f64_le_hex'],48)+(F(1),)
            assert all(abs(x)<=1 for x in hidden)
            scores=words(context['scores_f64_le_hex'],6)
            legal=context['legal']; assert len(legal)==6 and all(type(x) is bool for x in legal)
            baseline=max((a for a in range(6) if legal[a]),key=lambda a:(scores[a],-a))
            assert baseline==context['baseline_action']
            if d['kind']=='preservation':
                assert winner==baseline and opponent not in context['joint_safe_actions']
            else:
                assert d['kind']=='improvement'
                assert d['state']==witness['target']['state'] and winner==witness['target']['action']
            affine=[sum(h*w for h,w in zip(hidden,r)) for r in theta]
            def score(a):
                return affine[a-1] if a in (1,2,3) else scores[a]
            coefficients={}
            if opponent in (1,2,3):
                coefficients.update({49*(opponent-1)+j:h for j,h in enumerate(hidden) if h})
            if winner in (1,2,3):
                coefficients.update({49*(winner-1)+j:-h for j,h in enumerate(hidden) if h})
            assert coefficients
            rhs=score(winner)-score(opponent)-delta-(int(winner in (1,2,3))+int(opponent in (1,2,3)))*epsilon
        else:
            j=context['auxiliary_index']
            assert index==31799+j and 0<=j<=294
            if j<294:
                k=j//2; coefficients={k:F(1 if j%2==0 else -1),147+k:F(-1)};rhs=F(0)
            else:
                coefficients={k:F(1) for k in range(147,294)};rhs=F(128)
        assert coefficients=={int(k):F(v) for k,v in row['coefficients'].items()}
        assert rhs==F(row['rhs'])
        for j,value in coefficients.items(): total[j]+=y*value
        weighted_rhs+=y*rhs
    assert sum_y==F(witness['sum_y']) and sum_y>0
    assert total==list(map(F,witness['s'])) and weighted_rhs==F(witness['weighted_rhs'])
    minimum=sum(s*(lower[j] if s>=0 else upper[j]) for j,s in enumerate(total))
    contradiction=minimum-weighted_rhs
    assert minimum==F(witness['minimum_on_box']) and contradiction==F(witness['contradiction'])
    return {'status':'EXACT_FIXED_TARGET_INFEASIBLE' if contradiction>0 else 'INCONCLUSIVE_EXACT_BOUND',
            'witness_sha256':hashlib.sha256(raw).hexdigest(),'support_rows':len(indices),
            'contradiction_exact':str(contradiction),'contradiction_display':float(contradiction),
            'source_authenticity_requires_retained_native_evidence':True,
            'new_model_calls':0,'optimizer_calls':0}


if __name__=='__main__':
    print(json.dumps(verify(sys.argv[1]),sort_keys=True))
