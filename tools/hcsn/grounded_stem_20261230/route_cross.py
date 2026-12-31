"""Verify the fourth main-line path delta against the original manifest and a pinned source tree."""
import csv,gzip,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from route_delta import require,sha,snapshot

BASE='5373573ab37386da3967b650334ffb94bc0515f1'
TARGET='45441a2417dfdabac4acd086cc708d1e2d2f9c19'
DELTA='57c9cac651e4026ea673066925582a66d8daa55958df2a4f69c1ba9bba71dcfc'

def rows(name,pin):
    raw=(HERE/name).read_bytes()
    require(sha(raw)==pin,name)
    parsed=list(csv.DictReader(raw.decode('utf-8').splitlines(),delimiter='\t'))
    require(len(parsed)==len({(u.get('side'),u['path']) for u in parsed}),'repeated')
    return parsed

def verify(manifest,checkout,additional):
    past=json.loads((HERE/'route_delta.json').read_bytes())
    second=json.loads((HERE/'route_inventory.json').read_bytes())
    require(second['target']==BASE and past['main_commits'][-1]==second['prior'],'parent')
    b=manifest.read_bytes()
    require(sha(b)==past['manifest']['sha256'],'input')
    tree={}
    for line in gzip.decompress(b).decode('utf8').splitlines():
        git,n,p=line.split('\t')
        require(p not in tree,p)
        tree[p]=(git,int(n))
    require(snapshot(tree)==past['normalized_inventory'][past['main_commits'][2]],'origin')
    for r in rows('route_delta.tsv',past['table_sha256']):
        if r['side']=='main' and r['part3']!='-':
            tree[r['path']]=(r['git_blob'],int(r['bytes']))
    require(snapshot(tree)==past['normalized_inventory'][second['prior']],'delta')
    for r in rows('route_inventory.tsv',second['sha256']):
        tree[r['path']]=(r['git_blob'],int(r['bytes']))
    now=snapshot(tree)
    require(all(now[k]==x for k,x in second['snapshot'].items()),'inventory')
    increment=rows('route_program.tsv',DELTA)
    require(len(increment)==11,'delta size')
    for r in increment:
        p=r['path']
        require(r['status']=='added' and p not in tree and p.startswith('tools/hcsn/'),'addition')
        src=(checkout/p).resolve()
        require(src.is_relative_to(checkout.resolve()),'root')
        v=src.read_bytes()
        require(sha(v)==r['sha256'] and len(v)==int(r['bytes']),p)
        git=hashlib.sha1(b'blob '+str(len(v)).encode()+b'\0'+v).hexdigest()
        require(git==r['git_blob'],'blob')
        tree[p]=(git,len(v))
    baseline=json.loads((HERE/'route_program.json').read_bytes())
    require(baseline['head']==TARGET and snapshot(tree)==baseline['snapshot'],'previous')
    records=rows('route_cross.tsv','a8280ccf4b348b4c88a8c67e11c79e3704ef541d5647edeb0f8c14e8bfe90ee0')
    for r in records:
        p=r['path']
        require(r['status']==('modified' if p in tree else 'added'),'kind')
        src=(additional/p).resolve()
        require(src.is_relative_to(additional.resolve()),p)
        b=src.read_bytes()
        require(sha(b)==r['sha256'] and len(b)==int(r['bytes']),'data')
        oid=hashlib.sha1(b'blob '+str(len(b)).encode('ascii')+b'\0'+b).hexdigest()
        require(oid==r['git_blob'],'git')
        tree[p]=(oid,len(b))
    return dict(base=TARGET,head='f7b7fde8da1ef3c96ef904e51eeef686faf538b6',commits=37,paths=len(records),
                added=sum(v['status']=='added' for v in records),
                touched_bytes=sum(int(r['bytes']) for r in records),
                snapshot=snapshot(tree),all_touched_contents=True,full_checkout=False)

if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
