import sys,os,hashlib,json,subprocess
from pathlib import Path
t,b,o=map(Path,sys.argv[1:4]);i=int(sys.argv[4]);p=t/'joint-head-control-v1';e=p/'encoder-trained-across-inputs-v1';study=p/'absolute-frozen-encoder-risk-560-v1'
src=b/'history-controller-144-effective-recovery-v2/source';plan=json.loads((t/'PLAN.json').read_bytes())
sys.path[:0]=[str(study),str(e/'training-and-inference-source-v1'),str(e),str(p/'all-public-560-transfer-v1'),str(t),str(t/'native-deployment-v1'),str(b/'real-event-value-v1'),str(src)]
import torch
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.use_deterministic_algorithms(True)
opts=[o/'proper-learning-kaggle-qualification-readback-v1/retained',o/'proper-learning-independent-rog-qualification-v1/retained']
ret=next(q for q in opts if (q/'qualification/slot-00/FINAL.pt').is_file() and hashlib.sha256((q/'qualification/slot-00/FINAL.pt').read_bytes()).hexdigest()==plan['checkpoint_sha256'])
subprocess.run(['/usr/bin/ionice','-c','3','-p',str(os.getpid())],check=True)
from absolute_science import run
run(t,ret,study,i)
