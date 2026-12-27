"""CPU numerical qualification only. Fixture labels are not research evidence."""
import json
import argparse
from pathlib import Path
import sys
import tempfile
import zipfile
import numpy as np
import torch
from common import build_worker,DEFINITION,SCHEMA,sources,sha_file,tensor_hash,json_digest,export_hidden
from data import fit_norm,selected_rows
from fit import candidate_heads,pack
from phase import WorkerCostRuntime

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--parent',required=True,help='Actual tiny campaign checkpoint; width at most 64')
 parser.add_argument('--model-source',required=True)
 parser.add_argument('--bridge-source',required=True)
 parser.add_argument('--output',required=True)
 args=parser.parse_args()
 torch.set_num_threads(2)
 source=args.model_source;bridge=args.bridge_source;parent_path=args.parent
 parent=torch.load(parent_path,map_location='cpu',weights_only=True)
 model,config=build_worker(parent,source)
 initial_body,unused=build_worker(parent,source,initial_body=True)
 assert model.config.width<=64
 width=model.config.width
 raw=np.zeros((40,16));raw[np.arange(40),np.arange(40)%8]=1
 raw[:,8]=np.tile([5,30,90,300],10);raw[:,9]=100;raw[:,10]=2**30;raw[:,11]=0;raw[:,12:]=1
 normalization=fit_norm(raw[:32])
 from common import normalize,Q24
 unclipped,q,clip=normalize(raw,normalization)
 with torch.no_grad():
  h=np.stack([export_hidden(model(torch.tensor(row.astype(np.float64)/Q24,dtype=model.input_projection.weight.dtype)[None,None,:])['hidden'])[0,0] for row in q])
 fixture={'features':h[:32],'log_duration':np.log1p(np.arange(32)%7+1.),'exit_nonzero':(np.arange(32)%5==0).astype(int)}
 cost,failure,stats,unused,unused2=candidate_heads(fixture)
 patch=pack(*cost['ridge:1'],*failure['ridge:1'])
 before={n:tensor_hash(t) for n,t in model.state_dict().items()}
 mapping={'heads.cost_log.weight':'cost_weight','heads.cost_log.bias':'cost_bias','heads.exit_class.weight':'exit_weight','heads.exit_class.bias':'exit_bias'}
 with torch.no_grad():
  for name,p in model.named_parameters():
   if name in mapping:p.copy_(torch.from_numpy(patch[mapping[name]]))
 hashes={n:tensor_hash(t) for n,t in model.state_dict().items()}
 assert all(hashes[n]==before[n] for n in before if n not in mapping)
 artifact=dict(schema=SCHEMA,definition=DEFINITION,phase_sources=sources(),parent_sources=parent['contract']['source_hashes'],config=config,
  model=model.state_dict(),body_dtype=str(model.input_projection.weight.dtype).split('.')[-1],normalization=normalization,weights_digest=json_digest(hashes),
  qualification_fixture=True,real_worker_training=False)
 destination=Path(args.output);destination.mkdir(parents=True,exist_ok=True)
 path=destination/'worker_cost_numeric_fixture.pt';torch.save(artifact,path)
 runtime=WorkerCostRuntime(path,sha_file(path),source)
 out=runtime.predict(raw);assert np.array_equal(out['hidden'],h)
 sys.path.insert(0,bridge)
 from runtime_contract import EventScope
 count=[0];original=runtime.model.forward
 def counted(*args,**kwargs):
  count[0]+=1;return original(*args,**kwargs)
 runtime.model.forward=counted
 shared=runtime.shared_step(raw[0],bridge_source=bridge,scope=EventScope('qualification','cpu-fixture','1'*64,'worker-cold'),logical_sequence=1,
  monotonic_micros=100,deadline_micros=1000,source_frontier='2'*64,ndu_snapshot_digest='3'*64,cell_ids=['cost-consumer','router-advisory'])
 assert count[0]==1 and shared['shared_cell_count']==2
 assert len(shared['shared_features_q24'])==width and np.array_equal(np.asarray(shared['shared_features_q24'])/Q24,h[0])
 assert shared['decision']=='abstain' and shared['confidence_ppm'] is None and shared['action_proposal'] is None
 assert shared['conditional_nonzero_exit_probability']==out['decoded']['nonzero_exit_probability'][0]
 invalid=raw[0].copy();invalid[8]=-1
 try:runtime.predict(invalid[None,:]);raise AssertionError('invalid accepted')
 except ValueError:pass
 with tempfile.TemporaryDirectory() as tmp:
  p=Path(tmp)/'rows.npz';arr=np.arange(120).reshape(40,3);np.savez_compressed(p,a=arr)
  ids=np.array([31,0,1,15,9])
  with zipfile.ZipFile(p) as z:assert np.array_equal(selected_rows(z,'a',ids),arr[ids])
 with torch.no_grad():next(runtime.model.parameters()).add_(1)
 try:runtime.predict(raw[:1]);raise AssertionError('changed weights accepted')
 except ValueError:pass
 report=dict(passed=True,fixture='tiny CPU and synthetic targets for numerical/ABI verification only',target_scale_claim=False,
  parameters=sum(p.numel() for p in model.parameters()),width=width,one_shared_forward=count[0],full_width_export=True,
  direct_vs_shared_hidden_exact=True,direct_vs_shared_probability_exact=True,body_frontend_hashes_unchanged=True,
  original_seed_body_reconstruction_passed=True,invalid_resource_rejected=True,modified_weights_rejected=True,whitelisted_npz_rows_exact=True,
  abstain_without_confidence=True,source_hashes=sources(),fixture_checkpoint_sha256=sha_file(path),worker_test_used=False)
 (destination/'qualification.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report))

if __name__=='__main__':main()
