"""Freeze actual trained models; fold the anchored head with the exact f64 oracle.

No optimizer, target search, dataset split selection, or new model training.
Retained Torch FP32 logits are transported for measured native comparisons.
"""
import argparse,hashlib,importlib.util,json,struct,sys,time
from pathlib import Path
import numpy as np
from model_format import encode,SHAPES
HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--raw-results',type=Path,required=True)
parser.add_argument('--anchored-results',type=Path,required=True)
parser.add_argument('--data',type=Path,required=True)
parser.add_argument('--oracle',type=Path,default=HERE/'fixtures/numpy_oracle.py')
parser.add_argument('--output',type=Path,required=True,help='New export directory.')
args=parser.parse_args()
RAW=args.raw_results;ANCHOR=args.anchored_results;DATA=args.data
fixtures=args.output;fixtures.mkdir(parents=True,exist_ok=False)
expected_oracle='57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199'
assert hashlib.sha256(args.oracle.read_bytes()).hexdigest()==expected_oracle
(fixtures/'numpy_oracle.py').write_bytes(args.oracle.read_bytes())
started=time.perf_counter()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def archive(path):
 with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
spec=importlib.util.spec_from_file_location('_native_trained_oracle',fixtures/'numpy_oracle.py');oracle=importlib.util.module_from_spec(spec);sys.modules[spec.name]=oracle;spec.loader.exec_module(oracle)
raw_checkpoint=RAW/'qvi_271_selected.npz';anchored_checkpoint=ANCHOR/'qvi_anchored_271_selected.npz'
raw=archive(raw_checkpoint);raw_params={k:raw[k].astype(np.float64) for k in SHAPES}
anchored=archive(anchored_checkpoint);core={k:anchored['core.'+k].astype(np.float64) for k in SHAPES}
scale=anchored['scale'].astype(np.float64);assert scale.shape==(8,) and np.isfinite(scale).all() and np.all(scale>0)
phi_anchor=oracle.forward(core,anchored['anchor'].astype(np.float64))['features'][0]
folded={k:v.copy() for k,v in core.items()};folded['readout']=core['readout']/scale[:,None];folded['offset']=core['offset']-phi_anchor@folded['readout']
(fixtures/'trained_raw.hcsnq').write_bytes(encode(raw_params));(fixtures/'trained_anchored_folded.hcsnq').write_bytes(encode(folded))
split=archive(RAW/'split.npz');assert all(np.array_equal(v,archive(ANCHOR/'split.npz')[k]) for k,v in split.items())
with np.load(DATA,allow_pickle=False) as z:
 assert z.files==['train'];rows=z['train'][split['validation']]
xy=rows[:,:16].astype(np.float32).reshape(-1,8,2)/50.-1.
change=np.concatenate((np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)),axis=1)
position=np.broadcast_to(np.linspace(-1,1,8,dtype=np.float32)[None,:,None],(*xy.shape[:2],1))
unique=np.concatenate((xy,change,position),axis=-1)
labels=rows[:,-1].astype(np.uint8);assert len(labels)==1495
inputs=b'HCSNI01\0'+struct.pack('>3I',len(labels),8,10)+unique.astype('<f4').tobytes()+labels.tobytes()
(fixtures/'development_inputs.bin').write_bytes(inputs)
model_records=[]
for label,path,params in [('trained_raw',RAW/'qvi_271_dev_predictions.npz',raw_params),('trained_anchored_folded',ANCHOR/'qvi_anchored_271_dev_predictions.npz',folded)]:
 original=archive(path);assert np.array_equal(original['labels'],labels);assert original['logits'].shape==(1495,10)
 (fixtures/(label+'.torch_logits.bin')).write_bytes(b'HCSNP01\0'+struct.pack('>2I',1495,10)+original['logits'].astype('<f4').tobytes())
 x=np.repeat(unique[:1],10,axis=1).astype(np.float64);r=oracle.forward(params,x,record_trace=True)
 data=b'HCSNQT01'+struct.pack('>2I',1,80)+x.astype('<f8').tobytes()
 for tick in range(80):
  for field in ['boundary','observations','drive','target','boundary_velocity','active','age','escape','events']:data+=np.asarray(r['trace'][field][0,tick],dtype='<f8').tobytes()
 for field in ['features','logits','event_count']:data+=np.asarray(r[field][0],dtype='<f8').tobytes()
 (fixtures/(label+'.golden')).write_bytes(data)
 model_records.append({'name':label,'model_sha256':sha(fixtures/(label+'.hcsnq')),'torch_predictions_sha256':sha(path),'torch_accuracy':float(np.mean(original['logits'].argmax(-1)==labels)),'torch_source_dtype':'float32','deployment_dtype':'float64'})
# Pure algebra consistency against the anchored expression in the SAME f64 core.
feature=oracle.forward(core,np.repeat(unique[:3],10,axis=1).astype(np.float64))['features']
expression=(feature-phi_anchor)/scale@core['readout']+core['offset'];equivalent=feature@folded['readout']+folded['offset']
error=float(abs(expression-equivalent).max());assert error<2e-10
record={'schema':'hcsn.qvi.actual-trained-export.v1','raw_checkpoint_sha256':sha(raw_checkpoint),'anchored_checkpoint_sha256':sha(anchored_checkpoint),'dataset_sha256':sha(DATA),'split_sha256':sha(RAW/'split.npz'),'oracle_sha256':sha(fixtures/'numpy_oracle.py'),'anchor_sha256_f32':hashlib.sha256(anchored['anchor'].tobytes()).hexdigest(),'scale':scale.tolist(),'phi_anchor_f64':phi_anchor.tolist(),'fold_algebra_max_error':error,'formula':'W_eff=W_prime/scale[:,None]; offset_eff=offset_prime-phi_theta(anchor)@W_eff','parameters_per_model':166,'buffer_policy':'Physics/grid constants are reconstructed from the fixed mathematical contract; retained float32 derived buffers are not interpreted as extra parameters. Native f64 differences from prior Torch f32 are measured separately.','models':model_records,'export_seconds':time.perf_counter()-started,'training_executed':False,'official_test_used':False}
(fixtures/'TRAINED_EXPORT.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
