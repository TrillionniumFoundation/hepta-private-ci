"""Bounded GPU collection, then CPU fitting; frozen numerical sources unchanged."""
import argparse
import json
from pathlib import Path
import torch
from common import sha_file
from phase import collect
from fit_solver_admissible import fit

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ('output','arm','parent','parent-sha256','model-source','scale'):p.add_argument('--'+key,required=True)
 p.add_argument('--initial-body',action='store_true');p.add_argument('--device',default='cuda');p.add_argument('--cpu-threads',type=int,default=2);p.add_argument('--time-budget',type=float,default=150)
 args=p.parse_args()
 if args.cpu_threads<1 or not 0<args.time_budget<=240:p.error('invalid bounded segment')
 print(json.dumps({'event':'segment_controller','source_sha256':sha_file(__file__),'arm':args.arm}),flush=True)
 collect(args)
 if str(args.device).startswith('cuda'):
  torch.cuda.synchronize();torch.cuda.empty_cache()
 print(json.dumps({'event':'gpu_collection_returned','arm':args.arm,'remaining_work':'CPU fitting only if complete'}),flush=True)
 root=Path(args.output)
 if not (root/'features'/(args.arm+'.json')).exists():return
 folder=root/'fit'/args.arm
 if (folder/'report.json').exists():
  report=json.loads((folder/'report.json').read_text())
  if report['selection_sha256']!=sha_file(folder/'selection.json') or report['patch_sha256']!=sha_file(folder/'head_patch.npz'):raise ValueError('existing fitted arm changed')
  print(json.dumps({'event':'existing_fit_verified','arm':args.arm}),flush=True)
 else:fit(args)

if __name__=='__main__':main()
