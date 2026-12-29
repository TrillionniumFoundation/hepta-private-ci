"""Use exact targets generated on Colab. No updates or downloads."""
import hashlib,json,platform
from pathlib import Path
from fractions import Fraction as F
import torch
from tools.hcsn.linear_work_scan_20261228.second_order import renewal_scan
from tools.hcsn.linear_work_scan_20261228.scan import KEYS
from hvp186 import dataset,sha,enc,need
def execute(n,split,dtype):
    x,d=dataset(n)
    p=torch.tensor(list(map(float,x)),dtype=dtype,requires_grad=True)
    v=torch.tensor(list(map(float,d)),dtype=dtype)
    state=(p[-2].view(1,1),p[-1].view(1,1))
    acc=[]
    for lo,hi in [(0,split),(split,n)]:
        if lo==hi:continue
        maps=p[5*lo:5*hi].view(1,hi-lo,1,5)
        b,a=renewal_scan(dict(zip(KEYS,maps.unbind(-1))),state)
        acc.append(torch.stack((b,a),dim=-1).reshape(-1))
        state=(b[:,-1],a[:,-1])
    y=torch.cat(acc)
    loss=y.square().sum()+y.sum().square()
    g,=torch.autograd.grad(loss,p,create_graph=True)
    h,=torch.autograd.grad(g@v,p)
    return [float(loss.detach())]+g.detach().tolist()+h.detach().tolist()
def main():
    torch.set_num_threads(1)
    raw=Path('colab.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest()=='2a135701032c9857435bcc565507690d88480c33f901f3d7f88a134df3afd8ff')
    o=json.loads(raw)
    need(o['exact_sha']==sha([r['integer_ratios']for r in o['records']]))
    rows=[]
    for z in o['records']:
        n,m=z['steps'],z['axes']
        need(m==5*n+2 and len(z['tests'])==2*n)
        exact=[F(a,b) for a,b in z['integer_ratios']]
        for dtype,cut,_,_,_,digest in z['tests']:
            typ,tol={'torch.float32':(torch.float32,4e-5),'torch.float64':(torch.float64,2e-12)}[dtype]
            vals=execute(n,cut,typ)
            need(len(vals)==len(exact)==2*m+1)
            err=[abs(float(F.from_float(v)-f))for v,f in zip(vals,exact)]
            need(max(err)<=tol)
            rows.append(dict(n=n,split=cut,dtype=dtype,values=vals,exact_errors=[err[0],max(err[1:1+m]),max(err[1+m:])],same_as_sequential=sha(vals)==digest))
    need(len(rows)==58)
    out=enc(dict(profile='hcsn-cross-hvp-v1',exact_sha=o['exact_sha'],torch=str(torch.__version__),
        python=platform.python_version(),device='cpu',training_updates=0,rows=rows))
    with Path('actual186.json').open('xb')as f:f.write(out)
    print('real',len(out),hashlib.sha256(out).hexdigest(),len(rows),sum(r['same_as_sequential']for r in rows))
if __name__=='__main__':main()
