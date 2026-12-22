"""Assemble the R3 CUDA comparison or the R4 capability-aware replay from tracked code."""
from pathlib import Path
import sys
folder=Path(__file__).resolve().parent
base=folder.parent
a=(base/'rank_cuda/check.py').read_text().split('def test(dtype):')[0]
b=(base/'label_boundary/gpu/qualify.py').read_text().split('result=dict(schema=')[0]
q=a+(folder/'gpu_crossover.py').read_text()+"""
cross=crossover()
"""+b+"""
fy=run(torch.float64)
fy.pop('sample')
v=dict(schema='hcsn.gpu.crossover_and_FY.r3',cross=cross,fy=fy,passed=cross['passed'] and fy['passed'])
Path('r3_gpu.json').write_text(json.dumps(v,allow_nan=False))
print(v)
"""
if sys.argv[1]=='r4':
    q=q.replace("device='cuda'","device=device").replace("torch.cuda.synchronize()","sync()").replace("torch.cuda.get_device_name()","devname")
    q=q.replace('def crossover():', '''device='cuda' if torch.cuda.is_available() else 'cpu'
devname=torch.cuda.get_device_name() if device=='cuda' else 'CPU'
def sync():
    if device=='cuda':
        torch.cuda.synchronize()
def crossover():''')
    q=q.replace("schema='hcsn.gpu.crossover_and_FY.r3'","schema='hcsn.crossover_and_FY.r4',device=device,torch_version=str(torch.__version__),cuda_passed=(device=='cuda' and cross['passed'] and fy['passed'])")
    q=q.replace("'r3_gpu.json'","'r4_result.json'")
elif sys.argv[1]!='r3':raise ValueError('r3 or r4')
compile(q,'entry','exec')
Path(sys.argv[2]).write_text(q)
