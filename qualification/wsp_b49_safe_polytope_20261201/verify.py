"""Independent checkpoint reload, exact budget, actual decisions and DAG proof."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np


def values(graph, actions):
    result = [None]*len(actions)
    for i in sorted(range(len(actions)),key=lambda j:(-graph['states'][j]['tick'],-j)):
        a=int(actions[i]); assert graph['masks'][i][a]
        if a in (0,4,5):result[i]=F(graph['terminal'][i][a])
        else:
            total=F(0)
            for p,j,fee in graph['edges'][i][a-1]:
                assert p>=0 and graph['states'][j]['tick']>graph['states'][i]['tick'] and result[j] is not None
                total+=F(p)*(result[j]-F(fee))
            result[i]=total
    return result


def run(original, keep_file, candidate_file, output):
    start=time.process_time()
    sys.path.insert(0,str(original/'source'))
    sys.path.insert(0,str(original/'authenticated_v1/044/outer/source/reference'))
    import frame_groups
    import world_journal
    import value_graph as vg
    before=json.loads(gzip.decompress(keep_file.read_bytes()))
    after=json.loads(gzip.decompress(candidate_file.read_bytes()))
    assert before['schema']==after['schema']=='joint-policy-v1' and before['head_dimensions']==after['head_dimensions']==[85,48,4]
    before_h=np.column_stack((np.asarray(before['network']['w2']),np.asarray(before['network']['b2'])))
    after_h=np.column_stack((np.asarray(after['network']['w2']),np.asarray(after['network']['b2'])))
    assert before_h[:3].tobytes()==after_h[:3].tobytes() and before_h[3].tobytes()!=after_h[3].tobytes()
    protected=json.loads(json.dumps(after))
    protected['network']['w2'][3]=before['network']['w2'][3]
    protected['network']['b2'][3]=before['network']['b2'][3]
    assert protected==before
    radius2=sum((F(float(v))**2 for v in before_h[:3].flat),F(0))/4
    delta2=sum(((F(float(a))-F(float(b)))**2 for a,b in zip(after_h.flat,before_h.flat)),F(0))
    assert 0<delta2<=radius2
    findings={};changed=[];rows=0
    for domain in ('IID','OOD'):
        frame=(original/f'actual_v1/owner/science/INPUT_frame_{domain}.original').read_bytes()
        _,body=frame_groups.decode(frame,{},lambda:None)
        p=world_journal.recover(body,{},lambda:None)['checkpoint']['prefix']
        graph=p['graph'];H=p['hidden'];old=p['raw']['KEEP']
        source_scores=vg.strict_scores(before_h,H)[0]
        assert source_scores.tobytes()==old['scores'].tobytes()
        candidate_scores=vg.strict_scores(after_h,H)[0]
        assert source_scores[:,:4].tobytes()==candidate_scores[:,:4].tobytes()
        candidate_actions=np.where(graph['masks'],candidate_scores,-np.inf).argmax(1)
        old_values=values(graph,old['actions']);new_values=values(graph,candidate_actions)
        assert all(a>=b for a,b in zip(new_values,old_values))
        for i,a in enumerate(candidate_actions):
            q=F(graph['terminal'][i][int(a)]) if a in (0,4,5) else sum((F(w)*(old_values[j]-F(fee)) for w,j,fee in graph['edges'][i][int(a)-1]),F(0))
            assert q>=old_values[i]
            if a!=old['actions'][i]:changed.append({'domain':domain,'state':i,'old':int(old['actions'][i]),'new':int(a)})
        gain=new_values[graph['initial']]-old_values[graph['initial']]
        findings[domain]={'states':len(H),'root_exact_gain':str(gain),'root_gain_display':float(gain),'frame_sha256':hashlib.sha256(frame).hexdigest()}
        rows+=len(H)
    assert changed==[{'domain':'OOD','state':435,'old':5,'new':4}]
    assert F(findings['IID']['root_exact_gain'])==0 and F(findings['OOD']['root_exact_gain'])>0
    result={'status':'INDEPENDENT_FIXED_ARCHITECTURE_FINITE_CERTIFICATE_VERIFIED','states':rows,'findings':findings,
        'changed_actions':changed,'only_B49_parameters_modified':True,'original_schema_and_selector_retained':True,
        'exact_norm_squared':str(delta2),'exact_radius_squared':str(radius2),'checkpoint_gzip_sha256':hashlib.sha256(candidate_file.read_bytes()).hexdigest(),
        'all_state_exact_KEEP_advantage_nonnegative':True,'all_state_exact_value_noninferiority':True,
        'negative_optimization_slack_is_not_used_as_a_certificate':True,'new_random_worlds':0,'new_training_steps':0,
        'inference_calls':4,'exact_policy_DPs':4,'cpu_seconds':time.process_time()-start,
        'population_or_market_guarantee':False}
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
