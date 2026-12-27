"""A few real TRAIN inputs through the full-size typed shared-latent bridge."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
import torch
from common import load_plan,sha_file,json_digest,Q24,write_json
from phase import WorkerCostRuntime

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--arm',required=True);p.add_argument('--bridge-source',required=True);p.add_argument('--device',default='cuda');args=p.parse_args();torch.set_num_threads(2)
 root=Path(args.output);plan=load_plan(root);folder=root/'fit'/args.arm
 artifact=json.loads((folder/'materialization.json').read_text())
 if not artifact['qualified']:raise ValueError('unqualified model')
 receipt=json.loads((root/'features'/(args.arm+'.json')).read_text());binding=artifact['artifact']
 runtime=WorkerCostRuntime(binding['path'],binding['sha256'],receipt['model_source'],args.device)
 if runtime.profile!=receipt['profile']:raise ValueError('shared qualification requires the recorded numerical profile')
 view=plan['views']['final']['fit']
 if sha_file(view['path'])!=view['sha256']:raise ValueError('training view changed')
 with np.load(view['path'],allow_pickle=False) as a:raw=a['raw'][:2].copy()
 expected=runtime.predict(raw)
 sys.path.insert(0,args.bridge_source)
 from runtime_contract import EventScope
 count=[0];original=runtime.model.forward
 def counted(*a,**kw):
  count[0]+=1;return original(*a,**kw)
 runtime.model.forward=counted;rows=[]
 for i,values in enumerate(raw):
  context=json_digest(dict(qualification=True,plan=sha_file(root/'plan.json'),training_view=view['sha256'],row=i))
  out=runtime.shared_step(values,bridge_source=args.bridge_source,scope=EventScope('worker-qualification','research-context',context,'cold-'+str(i)),
   logical_sequence=1,monotonic_micros=100,deadline_micros=1000000,source_frontier=context,ndu_snapshot_digest=json_digest({'qualification_context_only':True}),cell_ids=['cost-consumer','router-advisory'])
  hidden=np.asarray(out['shared_features_q24'],np.float64)/Q24
  assert np.array_equal(hidden,expected['hidden'][i]) and len(hidden)==runtime.model.config.width and np.max(np.abs(hidden))<=1
  assert out['cost']['log_location']==expected['decoded']['log_location'][i]
  assert out['conditional_nonzero_exit_probability']==expected['decoded']['nonzero_exit_probability'][i]
  assert out['decision']=='abstain' and out['confidence_ppm'] is None and out['action_proposal'] is None and out['native_owner_receipt'] is None
  assert out['legacy_quote_readouts'] is None and out['shared_cell_count']==2
  rows.append(dict(training_row=i,full_hidden_width=len(hidden),hidden_exact=True,typed_outputs_exact=True,shared_consumers=2,measured_model_latency_micros=out['measured_inference_latency_micros']))
 assert count[0]==len(raw)
 report=dict(schema='hepta.hcsn.worker-cost-shared-runtime-qualification.v1',qualified=True,arm=args.arm,artifact=binding,
  source_sha256=sha_file(__file__),actual_parameters=sum(p.numel() for p in runtime.model.parameters()),new_shared_body_forwards=count[0],rows=rows,
  profile=runtime.profile,advisory_abstain=True,raw_inputs_from='first two prepared TRAIN executions',qualification_scope_and_ndu_are_fixture_identifiers=True,
  native_owner_receipt_created=False,real_role_policy_training_claim=False,development_or_test_targets_used=False)
 write_json(folder/'shared_runtime_qualification.json',report)
 print(json.dumps(report))

if __name__=='__main__':main()
