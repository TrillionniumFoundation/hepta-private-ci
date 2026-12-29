"""Expand only the predictor table in Node. Compare its entire packet with the retained Rust run."""
from pathlib import Path
import hashlib,json,random,runpy,subprocess
R=Path(__file__).resolve().parent
ROOT=R.parent
T=ROOT/'typed_trace'
def load(f):return json.loads(f.read_bytes())
def ck(x,name):
    if not x:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def rows():
    cap=1<<64
    a=[0]*151
    yield a
    yield [cap]*151
    yield [-cap]*151
    yield [cap,-cap]*75+[cap]
    for j in range(151):yield a[:j]+[cap]+a[j+1:]
    rng=random.Random(2026122903)
    for _ in range(16):yield [rng.randrange(-cap,cap+1)for j in a]
    for i in range(-11,12,2):yield [i<<47]+a[1:]
def main():
    p=load(T/'plan428.json')['numbers']
    receipt=load(T/'verified428.json')
    ck(sha((T/'native428.json').read_bytes())==receipt['receipt'],'native receipt')
    k=runpy.run_path(str(ROOT/'work429/verify429.py'))
    q,_=k['load'](ROOT/'work427/inputs427.json')
    hwq=k['encode'](q,'predict')
    d=load(ROOT/'work429/results429.json')['formats']['predict']
    ck(sha(hwq)==d['sha256'] and len(hwq)==d['frame_bytes']==171,'frame')
    hrq=bytearray((T/'owner396.hrq').read_bytes())
    ck(sha(hrq)==p['original_hrq'],'starting rates')
    hrq[70:102]=bytes.fromhex(p['weights'])
    hrq[110:142]=bytes.fromhex(p['config'])
    ck(sha(hrq)==p['new_hrq']==receipt['new_hrq'],'updated config')
    data=b''.join(x.to_bytes(16,'big',signed=True)for row in rows()for x in row)
    ck(sha(data)==p['states'],'identical workload')
    r=subprocess.run(['node',str(R/'restore430.mjs'),receipt['config']],input=bytes(hrq)+hwq+data,
                     stdout=subprocess.PIPE,check=True)
    out=json.loads(r.stdout)
    for key in ['weights','states','rates','packet','packet_bytes']:ck(out[key]==p[key],key)
    ck(out['hrq']==p['new_hrq'] and out['pin']==p['config'] and out['encoded']==sha(hwq),'context')
    ck(out['weights']==receipt['weights'] and out['packet']==receipt['packet'],'native input')
    ck(out['output']==p['expected']==receipt['agreement']['result_sha256'],'native output')
    ck(out['ties']==12 and out['rows']==183 and out['output_bytes']==5856,'size')
    ck(out['received']==171 and out['expanded']==906,'layout')
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=='__main__':main()
