import json,pathlib,hashlib,csv,time,sys
sys.set_int_max_str_digits(50000)
from fractions import Fraction as F
start=time.process_time()
def get(p):return json.loads(p.read_bytes())
def pin(p):
 b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def scalar(x):return dict(exact=str(x),display=float(x))
for label,root in [('241','/tmp/wsp0b80-six-arm-rog-v1'),('confirm64','/tmp/wsp0b80-six-arm-confirm64-rog-v1')]:
 root=pathlib.Path(root);out=pathlib.Path('/tmp/wsp0b80-six-arm-delivery-v1')/label;out.mkdir(exist_ok=True)
 rows=get(root/'evaluation/ALL_CASE_SUMMARIES.json');groups={'all':rows};summary={}
 for key in sorted({r['group'] for r in rows}):groups[key]=[r for r in rows if r['group']==key]
 for split in sorted({r['split'] for r in rows}):
  groups[split]=[r for r in rows if r['split']==split]
  for key in sorted({r['group'] for r in rows}):
   v=[r for r in rows if r['group']==key and r['split']==split]
   if v:groups[key+'/'+split]=v
 arms=tuple(rows[0]['changed_actions']);laws=('learned','independent')
 for group,rs in groups.items():
  gr=dict(worlds=len(rs),states=sum(r['states'] for r in rs),arms={})
  for arm in arms:
   ar=dict(changed_actions=sum(r['changed_actions'][arm] for r in rs),laws={})
   for law in laws:
    xs=[r['laws'][law][arm] for r in rs];d={}
    for metric in ('calls','continuation','first_hit','task_fees','terminal_certificate_calls','cvar95'):
     d['mean_'+metric]=scalar(sum((F(x[metric]['exact']) for x in xs),F(0))/len(xs))
    for sem in ('legacy','posterior_canonical'):
     d['mean_'+sem+'_root']=scalar(sum((F(x[sem]['root_value']['exact']) for x in xs),F(0))/len(xs));d[sem]={}
     for base in ('e6','r3'):
      ss=[x[sem]['comparisons'][base] for x in xs];gs=[F(x['root']['exact']) for x in ss]
      d[sem][base]=dict(positive_roots=sum(g>0 for g in gs),negative_roots=sum(g<0 for g in gs),zero_roots=sum(g==0 for g in gs),negative_states=sum(x['negative_states'] for x in ss),mean_gain=scalar(sum(gs,F(0))/len(gs)),worst_root_gain=scalar(min(gs)))
    d['risk']={}
    for base in ('e6','r3'):
     ds=[F(x['cvar95_difference'][base]['exact']) for x in xs]
     d['risk'][base]=dict(worse=sum(v>0 for v in ds),better=sum(v<0 for v in ds),equal=sum(v==0 for v in ds),mean_difference=scalar(sum(ds,F(0))/len(ds)))
    gs=[F(x['legacy']['comparisons']['e6']['root']['exact']) for x in xs];cs=[F(x['calls']['exact']) for x in xs];ps=[g/c for g,c in zip(gs,cs)]
    d['extra_price']=dict(mixture_break_even=scalar(sum(gs,F(0))/sum(cs,F(0))),all_root_common_ceiling=scalar(min(ps)),positive_ceiling_roots=sum(p>0 for p in ps),zero_ceiling_roots=sum(p==0 for p in ps),negative_ceiling_roots=sum(p<0 for p in ps))
    d['max_all_state_canonical_minus_legacy']=scalar(max(F(x['canonical_minus_legacy_max_absolute']['exact']) for x in xs))
    ar['laws'][law]=d
   gr['arms'][arm]=ar
  summary[group]=gr
 cons=[get(root/'candidate'/r['output_name']/'CONSTRUCTION.json') for r in rows]
 cold={k:sum(x[k] for x in cons) for k in ('candidate_readout_cpu_seconds','own_graph_cpu_seconds','max_dp_cpu_seconds','case_cpu_seconds')}
 for fn in ('joint_C_ACTIONS.u8','C_RAW_OWN_GRAPH.json.gz','C_OPTIMAL.json.gz'):
  cold[fn+'_bytes']=sum((root/'candidate'/r['output_name']/fn).stat().st_size for r in rows)
 result=dict(schema='saved-six-arm-cost-risk-aggregation-v1',new_Actor=0,new_DP=0,new_randomness=0,input=pin(root/'evaluation/ALL_CASE_SUMMARIES.json'),groups=summary,cold_costs=cold,formal_run=get(root/'RUN_RECEIPT.json'),counts=get(root/'evaluation/RESULT.json')['counts'],gates=get(root/'evaluation/RESULT.json')['gates'],extra_price_scope='hypothetical extra price per inclusive decision; one-time compile/graph/DP and hardware prices excluded',readout_timing_scope='point-A+robust-A+terminal-B together, not individually timed')
 (out/'COST_RISK_SUMMARY.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
 with (out/'PER_ROOT_COST_RISK.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['case','group','split','law','arm','root_legacy','root_canonical','gain_e6','calls','continuation','fees','first_hit','certificate_calls','cvar95','risk_delta_e6','risk_delta_r3','break_even_per_call'])
  for r in rows:
   for law in laws:
    for arm in arms:
     x=r['laws'][law][arm];w.writerow([r['case_id'],r['group'],r['split'],law,arm,x['legacy']['root_value']['exact'],x['posterior_canonical']['root_value']['exact'],x['legacy']['comparisons']['e6']['root']['exact']]+[x[k]['exact'] for k in ('calls','continuation','task_fees','first_hit','terminal_certificate_calls','cvar95')]+[x['cvar95_difference'][b]['exact'] for b in ('e6','r3')]+[x['break_even_per_inclusive_call']['exact']])
 print(json.dumps(dict(stage=label,cold=cold,outputs={p.name:pin(p) for p in out.iterdir() if p.is_file()})),flush=True)
print(json.dumps(dict(aggregate_only_cpu=time.process_time()-start)))

