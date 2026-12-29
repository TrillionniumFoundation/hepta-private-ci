"""Prepare in-place A to C update only for the isolated working copy."""
from pathlib import Path
import sys
import base64
import lzma
import json
from hashlib import sha256
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'c'))
import candidate
import assemble
import port

def driver(payload):
    raw=assemble.read(ROOT/'isolated.in',assemble.DRIVER).decode()
    first=raw[:raw.index('def write_blob(')]
    check=raw[raw.index('def check(dst)'):raw.index('if __name__')]
    first=first.replace('@@TRIAL@@','a1fbd3eeb9e3ca77106635799b10ad541c01bb4c').replace('@@PAYLOAD@@',payload)
    check=check.replace("log=dst/'check.log'", "log=dst/'check_c.log'").replace(
        "if line.startswith(('hepta-agentd/src/', 'hepta-infer-worker-host/src/')):",
        """if ': error' in line or line.startswith(('error:', 'error[')):""").replace(
        "failures.append(line[:300])","failures.append(line[:340].replace(str(dst),'<trial>').replace(str(Path.home()),'<home>'))")
    text=first+check+(ROOT/'d/upgrade.in').read_text()
    compile(text,'upgrade','exec')
    return text.encode()

def build(roots):
    src=candidate.load(roots)
    a=src['main']|port.patch(src)
    delta={p:t for p,t in candidate.patch(src).items() if a.get(p)!=t}
    patch=port.render(a,delta).encode()
    path='docs/modules/MODULES.json'
    data=(roots['latest']/path).read_bytes()
    if port.blob(data)!='e4a5965a06b0af917130bd929158e714684a91bc' or len(delta)!=8:
        raise ValueError("catalogue or delta mismatch")
    encode=lambda b:base64.b64encode(b).decode()
    payload=encode(lzma.compress(json.dumps({'patch':encode(patch),path:encode(data)},sort_keys=True).encode()))
    script=driver(payload)
    if not (sha256(data).hexdigest().encode() in script and sha256(patch).hexdigest().encode() in script):
        raise ValueError("digest mismatch")
    return script

if __name__=='__main__':
    if len(sys.argv)!=6:
        raise SystemExit("MAIN ROBUST RSI LATEST NEW_SCRIPT")
    job=build(dict(zip((*port.REVISIONS,'latest'),map(Path,sys.argv[1:5]))))
    with Path(sys.argv[5]).open("xb") as f:f.write(job)
    print(len(job),sha256(job).hexdigest())
