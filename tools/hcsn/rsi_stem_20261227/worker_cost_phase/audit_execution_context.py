"""Metadata-only encoding/collision audit, after model selection; no outcomes."""
import argparse
import json
from pathlib import Path
import platform
import sys
import numpy as np
import torch
from common import load_plan,sha_file,Q24,write_json

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--arm',required=True);args=p.parse_args();torch.set_num_threads(2)
 root=Path(args.output);plan=load_plan(root)
 receipt=json.loads((root/'features'/(args.arm+'.json')).read_text())
 if receipt['plan_sha256']!=sha_file(root/'plan.json') or sha_file(receipt['path'])!=receipt['sha256']:raise ValueError('feature receipt changed')
 binding=plan['unique_encoder_inputs']
 if sha_file(binding['path'])!=binding['sha256']:raise ValueError('input cache changed')
 with np.load(binding['path'],allow_pickle=False) as a:q=a['input_q24']
 with np.load(receipt['path'],allow_pickle=False) as a:hidden=a['hidden']
 results={};known=None
 for partition in ('fit','validation'):
  view=plan['views']['final'][partition]
  if sha_file(view['path'])!=view['sha256']:raise ValueError('prepared view changed')
  with np.load(view['path'],allow_pickle=False) as a:raw=a['raw'];features=a['features'];indices=a['feature_index']
  encoded=q[indices].astype(np.float64)/Q24
  body_input=torch.as_tensor(encoded).to(torch.bfloat16).float().numpy()
  raw_keys={row.tobytes() for row in raw}
  results[partition]=dict(rows=len(raw),unique_raw=len(raw_keys),unique_normalized_unclipped=len(np.unique(features,axis=0)),
   unique_q24_inputs=len(np.unique(q[indices],axis=0)),unique_bfloat16_inputs=len(np.unique(body_input,axis=0)),
   unique_full_hidden=len(np.unique(hidden[indices],axis=0)),q24_to_bfloat16_max_abs=float(np.abs(encoded-body_input).max()))
  if partition=='fit':known=raw_keys
  else:results[partition].update(raw_unique_also_in_train=len(raw_keys&known),raw_presentations_also_in_train=sum(row.tobytes() in known for row in raw))
 report=dict(schema='hepta.hcsn.worker-encoding-audit.v1',arm=args.arm,source_sha256=sha_file(__file__),plan_sha256=sha_file(root/'plan.json'),
  outcomes_used=False,worker_test_used=False,encoding=results,environment=dict(python=sys.version,platform=platform.platform(),numpy=np.__version__,torch=str(torch.__version__),hip=torch.version.hip,cpu_threads=torch.get_num_threads()),
  full_model_profile=receipt['profile'],interpretation='Equal inputs are not independent task episodes; quantization collisions can discard distinctions before readout fitting.')
 write_json(root/'fit'/args.arm/'encoding_audit.json',report)
 print(json.dumps({'event':'encoding_audit_complete','arm':args.arm,'encoding':results}))

if __name__=='__main__':main()
