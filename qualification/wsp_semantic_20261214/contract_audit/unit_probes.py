"""Synthetic contract probes of pinned original labels and option rendering.

These are arithmetic/interface checks, not model or market experiments.
Pass --sources pointing at the authorized pinned source copies.
"""
import argparse,ast,hashlib,json,math,sys,types
from bisect import bisect_left,bisect_right
from decimal import Decimal
from pathlib import Path
from typing import Dict,List
PINS={'data.py':'4872d45df535f787fbc92dfb6af0df5e5bb7570dd2bc636a6ed9dae7da172f9e',
      'dataset.py':'bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b',
      'common.py':'09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f',
      'public_tick_contract.py':'55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d'}
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def source(root,name):
    b=(root/name).read_bytes();assert hashlib.sha256(b).hexdigest()==PINS[name];return b
def selected(root,name,names,namespace):
    nodes=[n for n in ast.parse(source(root,name)).body if isinstance(n,ast.FunctionDef)and n.name in names
           or isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id in names for t in n.targets)]
    exec(compile(ast.Module(body=nodes,type_ignores=[]),name,'exec'),namespace)
    return namespace
def main():
    p=argparse.ArgumentParser();p.add_argument('--sources',required=True,type=Path);p.add_argument('--output',required=True,type=Path);args=p.parse_args()
    base=dict(math=math,Decimal=Decimal,bisect_left=bisect_left,bisect_right=bisect_right,digest=digest,ContractError=ValueError)
    d=selected(args.sources,'data.py',{'HORIZONS','MAX_GAP_MS','TTL_MS','observed_receipt','label'},dict(base))
    ds=selected(args.sources,'dataset.py',{'HORIZONS','BIN_EDGES_BPS','BIN_TEXT','CAUSAL_STATE_FIELDS','finite','integer','causal_state','question','teacher_bins','rows_for_training'},dict(base))
    c=selected(args.sources,'common.py',{'render_criterion','render_options'},dict(json=json,Dict=Dict,List=List))
    module=types.ModuleType('frozen_public_tick_probe');sys.modules[module.__name__]=module
    exec(compile(source(args.sources,'public_tick_contract.py'),'public_tick_contract.py','exec'),module.__dict__)
    question=ds['question'](300);rendered=c['render_options'](question)
    assert list(question['crit'])==list(map(str,range(7)))
    assert [x.split(': ',1)[0]for x in rendered]==list(map(str,range(7)))
    records=[]
    for move in [-12,-10,-5,-3,-2,-1,0,1,2,3,5,10,12]:
        groups=[module.TickGroup(t,((100000,100000),),())for t in range(0,530000,10000)]
        endpoint=100000+10*move;groups.append(module.TickGroup(530000,((endpoint,endpoint),),()))
        history=groups[:24];anchor=history[-1].event_ms
        quotes=[dict(t=g.event_ms,mid=(g.bid_int+g.ask_int)/200000,bid=g.bid_int/100000,ask=g.ask_int/100000,
                     known_at_ms=g.event_ms,receipt='synthetic')for g in groups]
        inp={'quotes':[dict(t=q['t'],bid=q['bid'],ask=q['ask'])for q in quotes[:24]]}
        sample=dict(anchor_ms=anchor,reference_mid=1.,input_gap=False,known_at_ms=anchor,
                    input_snapshot=inp,sample_id=digest(inp),scope='synthetic',
                    targets=[None,None],outcome_receipts=[None,None],label_reasons=['PENDING','PENDING'])
        d['label'](sample,quotes,[q['t']for q in quotes],530001)
        dataset=dict(schema='heptatrader.neuron-dataset.v1',source_kind='REAL_PAPER_RUNTIME',
                     instrument='EUR.USD',scope='synthetic',samples=[sample])
        rows,_=ds['rows_for_training'](dataset,dict(training_end_ms=530001,validation_start_ms=530002,validation_end_ms=630001))
        assert len(rows)==1 and rows[0]['horizon_sec']==300
        offline=module.label_outcome(groups,history)
        assert sample['targets'][0]==offline['target_scaled_original_binary64']
        assert rows[0]['target_class']==offline['primary_operational_class']
        records.append(dict(exact_move_bps=move,original_target_scaled=sample['targets'][0],
            original_bps_hex=offline['bps_original_binary64_hex'],training_class=rows[0]['target_class'],
            offline_operational_class=offline['primary_operational_class'],exact_class=offline['secondary_exact_class'],
            binary64_boundary_disagreement=offline['label_boundary_ambiguity']))
    representative=[r['training_class']for r in records if r['exact_move_bps']in [-12,-5,-2,0,2,5,12]]
    assert representative==list(range(7))
    out=dict(schema='hepta.wsp.price-label-contract-probes.v1',complete=True,source_sha256=PINS,
             synthetic_only=True,probes=len(records),representative_classes=representative,
             options=rendered,all_original_vs_offline_operational_labels_equal=True,
             boundary_disagreements=sum(r['binary64_boundary_disagreement']for r in records),records=records,
             scope='Pinned source execution on constructed data; no claim about complete real tick reconstruction or model accuracy.')
    args.output.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
