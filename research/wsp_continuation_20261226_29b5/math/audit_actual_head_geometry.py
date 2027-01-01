"""Read-only geometry of actual stored E6 head edits, with exact rationals."""
import argparse,gzip,hashlib,json,math,struct
from fractions import Fraction as F
from pathlib import Path

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def load(p):
    b=p.read_bytes();return json.loads(gzip.decompress(b)),pin(b)
def words(values):
    if isinstance(values,list):return [y for x in values for y in words(x)]
    return [struct.pack('<d',float(values))]
def analyze(parent,child):
    a,b=parent['network'],child['network']
    assert words(a['w1'])==words(b['w1']) and words(a['b1'])==words(b['b1'])
    assert words(a['w2'][3])==words(b['w2'][3]) and words(a['b2'][3])==words(b['b2'][3])
    assert all(parent[k]==child[k] for k in parent if k!='network')
    rows=[];deltas=[];changed=0
    for i in range(3):
        av=[*a['w2'][i],a['b2'][i]];bv=[*b['w2'][i],b['b2'][i]]
        assert len(av)==len(bv)==49
        delta=[F(y)-F(x) for x,y in zip(av,bv)];deltas.append(delta)
        row_changed=sum(struct.pack('<d',x)!=struct.pack('<d',y) for x,y in zip(av,bv));changed+=row_changed
        spread=sum(map(abs,delta[:-1]),F());lo,hi=delta[-1]-spread,delta[-1]+spread
        rows.append({'continuation_row':i,'changed_stored_words':row_changed,
            'ideal_affine_score_delta_on_hidden_cube':{'min':str(lo),'max':str(hi),'min_display':float(lo),'max_display':float(hi)},
            'global_ideal_nonincrease_sufficient_condition':hi<=0,
            'bias_delta':str(delta[-1]),'hidden_delta_L1':str(spread)})
    discrepancy=max(abs(deltas[i][j]-deltas[0][j]) for i in (1,2) for j in range(49))
    l2sq=sum((x*x for row in deltas for x in row),F())
    return {'editable_stored_coordinates':147,'independent_nominal_proposal_coordinates':49,
        'actually_changed_F64_words':changed,'stored_delta_L2_display':math.sqrt(float(l2sq)),
        'maximum_interrow_stored_delta_discrepancy':str(discrepancy),
        'rows':rows,'encoder_belief_and_other_artifact_fields_unchanged':True,
        'nonincrease_on_full_hidden_cube_proven_for_ideal_affine_change':all(x['global_ideal_nonincrease_sufficient_condition'] for x in rows),
        'scope':'Exact stored coefficient geometry for h in [-1,1]^48; a positive cube upper bound is not a reachable-state witness and does not itself model BLAS rounding.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','direct','adam','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();parent,pp=load(a.parent);direct,dp=load(a.direct);adam,ap=load(a.adam)
    r={'schema':'hepta.wsp.actual-head-geometry.v1','identities':{'parent':pp,'direct':dp,'adam':ap},
        'direct':analyze(parent,direct),'adam':analyze(parent,adam),'new_model_forwards':0,
        'parameters_written':0,'new_worlds':0,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'direct_changed_words':r['direct']['actually_changed_F64_words'],
        'adam_changed_words':r['adam']['actually_changed_F64_words'],
        'direct_cube_maxima':[x['ideal_affine_score_delta_on_hidden_cube']['max_display'] for x in r['direct']['rows']],
        'adam_cube_maxima':[x['ideal_affine_score_delta_on_hidden_cube']['max_display'] for x in r['adam']['rows']]}))
