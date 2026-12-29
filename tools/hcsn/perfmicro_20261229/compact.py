"""Produce a smaller offline installer from the same manifest and verified tree."""
from pathlib import Path
import json,lzma,sys
from compose import sha,extract,enc,change,require,PUBLIC,PREV
from cache import PIN,TRIAL
def generate(folder,receipt):
    manifest=json.loads(receipt.read_bytes())
    original=(folder/'restore.py').read_text()
    require(sha(original.encode())==manifest['files']['restore.py'] and manifest['trial']==TRIAL,'source')
    old,bundle=extract(original)
    bundle['changes']=[]
    bundle['blobs']={}
    payload=enc(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()))
    script=change(original,old,payload)
    script=change(script,'BASE = "0cf15ef38da5904b6c2c99cb7488fc75324a4201"','BASE = "'+PUBLIC+'"')
    script=change(script,'    raw = git(src, "ls-tree", "-rz", "--full-tree", BASE)',f'''    require(src.resolve()==src and dst.resolve()==dst and not dst.is_relative_to(src) and not src.is_relative_to(dst), "distinct roots")
    pin=src/"protocol/pin130.json"
    require(pin.resolve()==pin and hashlib.sha256(pin.read_bytes()).hexdigest()=="{PIN}", "old installation")
    require(json.loads(pin.read_bytes())["revision"]=="{PREV}", "old package")
    require(git(src, "rev-parse", "refs/isolated/public-tree").decode().strip()==PUBLIC, "old isolated tree")
    raw = git(src, "ls-tree", "-rz", "--full-tree", BASE)''')
    script=change(script,'len(entries) == 10423','len(entries) == 10633')
    require(len(script.encode())<400000,'installer size')
    compile(script,'install.py','exec')
    with (folder/'install.py').open('xb') as f:f.write(script.encode())
    return dict(candidate=manifest['trial'],source=PUBLIC,prior=PREV,size=len(script.encode()),sha256=sha(script.encode()))
if __name__=='__main__':
    print(json.dumps(generate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
