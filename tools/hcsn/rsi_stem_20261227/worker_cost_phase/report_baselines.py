"""Report predefined constant/category baselines after metadata selection is sealed."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from common import load_plan,sha_file,write_json
from data import load_view
from fit import candidate_heads,compressed,infer,metrics,pack

def main():
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args();torch.set_num_threads(2)
 root=Path(args.output);plan=load_plan(root);folder=root/'fit'/'metadata'
 selected=json.loads((folder/'selection.json').read_text());report=json.loads((folder/'report.json').read_text())
 if report['selection_sha256']!=sha_file(folder/'selection.json'):raise ValueError('metadata selection not sealed')
 train=load_view(plan,'final','fit');cost,failure,stats,unused,unused2=candidate_heads(train)
 fixed={name:pack(*cost[name],*failure[name]) for name in ('constant','exe_shrink20')}
 dev=load_view(plan,'final','validation');results={}
 for name,patch in fixed.items():
  results[name]={}
  for partition,data in [('train',train),('development',dev)]:
   x,inv,unused,unused2,unused3=compressed(data);pred=infer(x,patch)
   expanded={k:(v[inv] if isinstance(v,np.ndarray) else v) for k,v in pred.items()}
   results[name][partition]=metrics(data,expanded)
 result=dict(schema='hepta.hcsn.worker-cost-fixed-baselines.v1',plan_sha256=sha_file(root/'plan.json'),metadata_selection_sha256=sha_file(folder/'selection.json'),
  source_sha256=sha_file(__file__),predefined_in_frozen_source=True,development_used_for_selection=False,worker_test_used=False,
  results=results,selected_metadata_model=report['metrics'])
 write_json(folder/'predefined_baselines.json',result)
 print(json.dumps({'event':'baseline_report_complete','development':{name:{k:row['development'][k] for k in ('log_mse','group_log_mse','brier','group_brier','log_loss')} for name,row in results.items()}}))

if __name__=='__main__':main()
