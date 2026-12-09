"""Run the original width-32 optimizer, preserve exact FP64 packet, gradients, and runtime identity."""
import hashlib,json,os,resource,sys,time
from pathlib import Path
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S))
import torch, numpy
from scripts.joint_generation_v4_gradients import train_fixture
from scripts.joint_generation_v4_io import read_packet
from scripts.joint_generation_v4_model import JointGeneratorV4

def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    pins=json.loads((S/'SOURCE-MANIFEST.json').read_bytes())
    for f,h in pins.items():assert sha((S/f).read_bytes())==h
    root=S/'calibrated-model';root.mkdir();torch.set_num_threads(1);torch.set_num_interop_threads(1)
    b=time.monotonic_ns();c=time.process_time_ns();model,_,_,info=train_fixture();weights=model.export_weights()
    out=root/'weights.heptapk'
    with out.open('xb') as f:f.write(weights);f.flush();os.fsync(f.fileno())
    meta,tensors=read_packet(out.read_bytes());reload=JointGeneratorV4(width=32,depth=1);reload.load_state_dict(tensors,strict=True);assert reload.export_weights()==weights
    (root/'ORIGINAL-TRAINING-RETURNS.json').write_text(json.dumps(info,sort_keys=True,allow_nan=False))
    result=dict(weights=sha(weights),bytes=len(weights),historical_equal=sha(weights)=='fd5a17c0a5a706175130a88104aee00f762d0c923a2a090197f7e02e85be3fb5',
                upstream_commit='e2802a53a82529b9a206f77fcdfa98dd65918bfc',sources=pins,numerical_profile=meta.get('kind'),torch=torch.__version__,numpy=numpy.__version__,python=sys.version,
                wall_ns=time.monotonic_ns()-b,cpu_ns=time.process_time_ns()-c,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,decision_trials=0)
    (root/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
if __name__=='__main__':main()
