"""Fixed original16-dev endpoint evaluator; imported only after candidate commit."""
from fractions import Fraction as F
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import struct
import zipfile

def exact(x):
    assert type(x) in (int,float) and math.isfinite(x)
    return F.from_float(float(x))
def fraction(x):return F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
def packed(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def word(x):return struct.unpack('<Q',struct.pack('<d',float(x)))[0]
def number(x):
    a=struct.unpack('<d',struct.pack('<Q',x))[0];assert math.isfinite(a);return a
def sha(b):return hashlib.sha256(b).hexdigest()
def read(pin):
    b=Path(pin['path']).read_bytes();assert len(b)==pin['bytes'] and sha(b)==pin['sha256'];return b


def load_environment(plan,guard):
    p=plan['endpoint_inputs'];reader_raw=read(p['reader'])
    sp=importlib.util.spec_from_file_location('hildreth_qualified_source49',p['reader']['path'])
    rn=importlib.util.module_from_spec(sp);sp.loader.exec_module(rn)
    owner=json.loads(read(p['owner_recovery_result']))
    peer=json.loads(read(p['new_independent_peer']))
    assert owner['work']['baseline_rn']['full_rows_completed']==26064
    assert peer['status']=='PASS' and peer['original_candidate_sha256']=='0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e'
    assert peer['work']['states']==8688
    prior=json.loads(read(p['exact_keep']));export=json.loads(read(p['export_protocol']))
    vv=json.loads(read(p['owner_values']))['worlds']
    specs={v['member']:v for v in export['files']}
    worlds=[];offset=0
    for index,v in enumerate(vv):
        guard();name=f"{index+9:02}_{v['id']}.zip";spec=specs['original/'+name]
        b=Path(p['original_dir'],name).read_bytes()
        assert len(b)==spec['bytes']==v['archive']['bytes'] and sha(b)==spec['sha256']==v['archive']['sha256']
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            binding=json.loads(z.read('BINDINGS.json'));g=json.loads(z.read('GRAPH.json'))
            arrays={k:z.read(k) for k in ('ORIGINAL_H.f64le','ORIGINAL_KEEP_scores.f64le','ORIGINAL_KEEP_actions.i64le')}
        assert binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256']=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
        for k,a in arrays.items():assert sha(a)==binding['arrays'][k]['sha256']
        n=len(g['states']);assert n==prior['world_state_counts'][index]
        assert sorted(g['order'])==list(range(n))
        rank={s:i for i,s in enumerate(g['order'])}
        masks=[sum(int(x)<<a for a,x in enumerate(row)) for row in g['masks']]
        h=[list(struct.unpack_from('<49Q',arrays['ORIGINAL_H.f64le'],s*392)) for s in range(n)]
        scores=[list(struct.unpack_from('<6Q',arrays['ORIGINAL_KEEP_scores.f64le'],s*48)) for s in range(n)]
        keep=list(struct.unpack('<'+'q'*n,arrays['ORIGINAL_KEEP_actions.i64le']))
        assert keep==prior['keep_actions'][offset:offset+n]==v['keep_actions']
        kv=[fraction(x) for x in prior['keep_values'][offset:offset+n]]
        assert kv==[fraction(x) for x in v['keep_values']]
        assert all(number(row[-1])==1 and all(abs(number(x))<=1 for x in row) for row in h)
        assert all(rn.first_index_argmax(row,mask)==a for row,mask,a in zip(scores,masks,keep))
        edges=[[[(exact(pr),int(child),exact(fee)) for pr,child,fee in act] for act in row] for row in g['edges']]
        terminal=[[exact(x) for x in row] for row in g['terminal']]
        for s,row in enumerate(edges):
            for act in row:
                for pr,child,fee in act:assert pr>=0 and fee>=0 and rank[child]>rank[s]
        root=g['initial']
        worlds.append({'id':v['id'],'n':n,'order':g['order'],'initial':root,'h':h,'scores':scores,
             'masks':masks,'keep':keep,'kv':kv,'edges':edges,'terminal':terminal,
             'floor':[fraction(x) for x in v['floor']],
             'root_keep_gross':fraction(v['keep_gross'][root]),'root_keep_fees':fraction(v['keep_fees'][root])})
        offset+=n
    assert offset==8688 and len(worlds)==16
    return {'worlds':worlds,'reader':rn,'baseline_RN_rows_reused':26064,
            'baseline_reuse_scope':'Pinned new owner source49 receipt and independent local-equation peer; no baseline Q or B arithmetic repeated.'}


def evaluate(env,q,guard,prefix):
    prefix=Path(prefix);rn=env['reader'];qw=[word(x) for x in q]
    assert len(qw)==147
    work={'candidate_RN':{},'state_argmax':0,'exact_value_equations':0,'exact_value_edge_terms':0,
          'gross_cost_edge_terms':0,'baseline_RN_rows_recomputed':0,'new_backbone_forwards':0}
    world_summaries=[];proof=[];worst=None;total_floor_bad=0
    with prefix.with_suffix('.PROGRESS.private.jsonl').open('x') as log, prefix.with_suffix('.RN_ROWS.private.bin').open('xb') as rowfile:
        def trace(obj):log.write(json.dumps(obj,sort_keys=True)+'\n');log.flush();rowfile.flush()
        for w in env['worlds']:
            guard();actions=[];qrows=[]
            for s in range(w['n']):
                if s%128==0:
                    trace({'world':w['id'],'phase':'RN','rows_completed':s,'work':work})
                    guard()
                scores=w['scores'][s].copy();words=[]
                for a in range(3):
                    v=rn.full_row_score(qw[a*49:(a+1)*49],w['h'][s],work['candidate_RN'])
                    scores[a+1]=v;words.append(v)
                action=rn.first_index_argmax(scores,w['masks'][s]);actions.append(action)
                qrows.append([f'{x:016x}' for x in words]);work['state_argmax']+=1
                rowfile.write(struct.pack('<4Q',*words,action))
            values=[F()]*w['n'];gross=[F()]*w['n'];fees=[F()]*w['n']
            for step,s in enumerate(reversed(w['order'])):
                if step%128==0:
                    trace({'world':w['id'],'phase':'VALUE_CHECK','states_completed':step,'work':work});guard()
                a=actions[s];assert w['masks'][s]&(1<<a)
                if a in (0,4,5):values[s]=gross[s]=w['terminal'][s][a]
                else:
                    edges=w['edges'][s][a-1]
                    values[s]=sum((pr*(values[child]-fee) for pr,child,fee in edges),F())
                    gross[s]=sum((pr*gross[child] for pr,child,fee in edges),F())
                    fees[s]=sum((pr*(fee+fees[child]) for pr,child,fee in edges),F())
                    work['exact_value_edge_terms']+=len(edges);work['gross_cost_edge_terms']+=2*len(edges)
                assert values[s]==gross[s]-fees[s];work['exact_value_equations']+=1
            gains=[a-b for a,b in zip(values,w['kv'])]
            floor_bad=sum(a<b for a,b in zip(values,w['floor']));total_floor_bad+=floor_bad
            for s,gain in enumerate(gains):
                if gain<0 and (worst is None or gain<worst[0]):worst=(gain,w['id'],s)
            root=w['initial']
            summary={'world':w['id'],'states':w['n'],'root':root,'KEEP_root_value':packed(w['kv'][root]),
                'candidate_root_value':packed(values[root]),'root_gain':packed(gains[root]),'root_gain_f64':float(gains[root]),
                'KEEP_root_gross':packed(w['root_keep_gross']),'KEEP_root_fees':packed(w['root_keep_fees']),
                'candidate_root_gross':packed(gross[root]),'candidate_root_fees':packed(fees[root]),
                'negative_states':sum(v<0 for v in gains),'positive_states':sum(v>0 for v in gains),
                'floor_violations':floor_bad,'action_flips':sum(a!=b for a,b in zip(actions,w['keep']))}
            world_summaries.append(summary)
            wp={'world':w['id'],'candidate_q_words':qrows,'actions':actions,
                 'values':[packed(v) for v in values],'gross':[packed(v) for v in gross],'fees':[packed(v) for v in fees]}
            proof.append(wp);trace({'phase':'WORLD_COMPLETE','summary':summary,'certificate':wp,'work':work})
        summary={'status':'PASS' if total_floor_bad==0 else 'FAIL_KEEP_FLOOR','worlds':world_summaries,
            'negative_states':sum(x['negative_states'] for x in world_summaries),
            'positive_states':sum(x['positive_states'] for x in world_summaries),
            'positive_roots':sum(fraction(x['root_gain'])>0 for x in world_summaries),
            'negative_roots':sum(fraction(x['root_gain'])<0 for x in world_summaries),
            'action_flips':sum(x['action_flips'] for x in world_summaries),'floor_violations':total_floor_bad,
            'worst_negative':None if worst is None else {'gain':packed(worst[0]),'world':worst[1],'state':worst[2]},
            'baseline_RN_rows_reused':env['baseline_RN_rows_reused'],'fresh_validation':False}
    return summary,{'worlds':proof},work
