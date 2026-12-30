"""Check the public archive manifests against both the bridge and the receipt scripts."""
from pathlib import Path
import hashlib,json,argparse,ast
def check(x):
    if not x:raise ValueError('manifest mismatch')
def read(path,sha):
    b=path.read_bytes();check(hashlib.sha256(b).hexdigest()==sha);return json.loads(b)
def rows(p):
    nodes=ast.parse(p.read_text()).body
    node=next(n for n in nodes if isinstance(n,ast.Assign)and getattr(n.targets[0],'id',None)=='ROWS')
    return json.loads(ast.literal_eval(node.value.args[0]))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('r11_manifest',type=Path);p.add_argument('r18_manifest',type=Path)
    p.add_argument('--files',type=Path,help='write fixed commit, relative path and Git blob map locally')
    a=p.parse_args();here=Path(__file__).resolve().parent
    x=read(a.r11_manifest,'5494aa549528657f93f20473a5f0880b355b5b6f121ca4f010c9c10292af57b2')
    y=read(a.r18_manifest,'2e876eea3d9bbed280101f30f4269f49e954cfeb93fd5966f81c11851f6d6bd3')
    ids=read(here/'history_recovery_map.json','3549fae74fa2f0290fbb41466a26c4da5fff908e0b36b2eabdc28939db5eb7a4')
    items={};total=0
    for i,script in enumerate(['history_ordered.py','history_reset_option.py']):
        for k,n,sha in rows(here/script):
            if i==0:
                paths=[z['path']for z in x['files']if z['sha256']==sha and z['bytes']==n]
                root='tools/hcsn/calibrated_operator_r11_20261031/'
                tip='452bdc162b5f4543e9b4c0204a658b54456eb142'
            else:
                paths=[p for p,h in y['files'].items()if h==sha]
                root='tools/hcsn/continuous_task_r18_20261101/'
                tip='b35dc241271a111c27b1a5fea72ad0112b43cd1a'
            check(len(paths)==1 and '..' not in paths[0] and not paths[0].startswith('/') and k not in items)
            total+=n;items[k]=[tip,root+paths[0],ids[k],n,sha]
    check(len(items)==len(ids)==len(set(ids.values()))==200)
    if a.files:
        with a.files.open('x')as w:json.dump(items,w,sort_keys=True)
    print(json.dumps(dict(manifest_matches=len(items),bytes=total,unique_ids=len(set(ids.values())))))
if __name__=='__main__':main()
