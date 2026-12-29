"""Reconstitute exactly the rate tables used by the 128-file Python/Node comparison."""
from pathlib import Path
from argparse import ArgumentParser
from collections import Counter
import base64,hashlib,json,runpy,struct
root=Path(__file__).resolve().parent
def need(ok,k):
    if not ok:raise ValueError(k)
def sha(b):return hashlib.sha256(b).hexdigest()
def generate(folder):
    v=runpy.run_path(str(folder/"verify.py"))
    m,ctx=v["m"],v["CTX"]
    s=base64.b64decode((folder/'rates151.b64').read_bytes().strip(),validate=True)
    _,r=m['decode'](s,v['PIN'])
    saved=json.loads((folder/'results.json').read_bytes())['cases']
    unique=tuple(int(sha(b"HRQ1/grid/"+bytes([i]))[:32],16) for i in range(256))
    a,b=r[0],r[-1]
    tables={"spectrum151":r,"owner256":r+(0,)*105,"uniform256":(b,)*256,
            "alternating256":(a,b)*128,"runs256":(a,)*128+(b,)*128,"distinct256":unique,
            "edge256":(0,1,2**128-1,0)*64,"single":(0,)}
    need(set(saved)==set(tables),'frozen sets')
    for n in (1,2,3,7,8,9,31,32,33,64,127,128,129,151,192,255,256):
        tables[f'grid{n}']=(0,2**128-1,1,255,0,2**127,1,2**128-2)*(n//8)+unique[:n%8]
    packed=bytearray()
    counts=Counter()
    js=[]
    files={}
    for name,rates in tables.items():
        raw,pin=v['canonical'](rates)
        if name in saved:
            need(saved[name]['config_sha256']==pin.hex() and sha(raw)==saved[name]['raw_sha256'],name)
        if name=='owner256':
            enc=m['encode'](ctx,rates,pin)
            need(len(enc)==896 and sha(enc)==saved[name]['sidecar_sha256'],'owner length and pin')
            files["owner396.hrq"]=enc
            files["owner396.pin"]=pin
        for mode,wire in m["alternatives"](ctx,rates,pin).items():
            js.append([wire[4],len(wire),sha(wire),raw.hex()])
            packed.extend(struct.pack(">HH32s",len(wire),len(rates),pin)+wire+raw)
            counts[mode]+=1
    node=json.loads((folder/"cold_rates.json").read_bytes())
    transcript=sha(json.dumps(js,separators=(',',':')).encode())
    need(node["transcript_sha256"]==transcript and counts==node["counts"],"compare Node")
    files["vectors396.bin"]=bytes(packed)
    return files,dict(node=transcript,rows=len(js),coordinates=sum(len(j[3])//32 for j in js),modes=counts,
                      inputs={k:dict(sha256=sha(b),size=len(b))for k,b in files.items()})
if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument('--tables',type=Path,default=root.parent/'rate_table')
    p.add_argument('--materialize',action='store_true')
    a=p.parse_args()
    files,info=generate(a.tables)
    for k,b in files.items():
        f=root/k
        if a.materialize and not f.exists():
            with f.open("xb") as h:h.write(b)
        if f.exists():need(f.read_bytes()==b,k)
    print(json.dumps(info,indent=2,sort_keys=True))
