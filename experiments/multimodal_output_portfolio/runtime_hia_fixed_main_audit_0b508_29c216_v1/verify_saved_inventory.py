"""Rebuild saved Git tree identities. Never executes repository source."""
import gzip
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'hepta-private-ci/experiments/multimodal_output_portfolio/repository_audit_20261227_9325'

def original(name):
    path=OLD/name
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw), dict(path=str(path),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def rebuild(items):
    root={}; count=0
    for item in items:
        parts=item['path'].split('/')
        assert all(x and x not in ('.','..') for x in parts)
        assert item['type'] in ('blob','commit')
        assert item['mode'] in ('100644','100755','120000','160000')
        assert len(item['sha'])==40
        node=root
        for name in parts[:-1]:
            node=node.setdefault(name,{})
            assert isinstance(node,dict)
        assert parts[-1] not in node
        node[parts[-1]]=(item['mode'],item['sha'])
    def visit(node):
        nonlocal count
        count+=1
        values=[]
        for name,value in node.items():
            directory=isinstance(value,dict)
            mode,oid=('40000',visit(value)) if directory else value
            values.append((name.encode()+ (b'/' if directory else b''),mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid)))
        raw=b''.join(value for _,value in sorted(values))
        return hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    return visit(root),count

def main():
    before,before_pin=original('MAIN_C185_INVENTORY.json.gz')
    after,after_pin=original('MAIN_0B508_INVENTORY.json.gz')
    packet,packet_pin=original('MAIN_0B508_API_PACKET.json')
    old_tree,old_dirs=rebuild(before['files'])
    new_tree,new_dirs=rebuild(after['files'])
    assert old_tree=='67f29caa9bab38a5d2f8c568d3133c9002a07f02'
    assert new_tree==packet['commit']['tree']['sha']=='19cae9330095927a5b87c899fd771af12f7fd6ff'
    assert packet['commit']['sha']==after['summary']['head']=='0b508458f7fa0d5b6ac3345eae5100e21929410f'
    old={x['path']:x for x in before['files']};new={x['path']:x for x in after['files']}
    changes=[]
    for path in sorted(old.keys()|new.keys()):
        if old.get(path)!=new.get(path):
            changes.append(dict(path=path,status='added' if path not in old else 'removed' if path not in new else 'modified',before=old.get(path),after=new.get(path)))
    declared={x['filename']:x['status'] for x in packet['compare']['files']}
    assert len(declared)==len(changes)==176
    assert declared=={x['path']:x['status'] for x in changes}
    counts={key:sum(x['status']==key for x in changes) for key in ['added','modified','removed']}
    assert counts==dict(added=172,modified=4,removed=0)
    assert all(x['path'].startswith(('research/hcsn_foundation_20261227/','tools/hcsn/')) for x in changes)
    report=dict(schema='runtime-hia.saved-main-inventory-check.v1',passed=True,base=before['summary']['head'],head=after['summary']['head'],base_tree=old_tree,head_tree=new_tree,base_files=len(old),head_files=len(new),base_directories=old_dirs,head_directories=new_dirs,change_counts=counts,delta_path_count=176,codex_rs_changes=0,source_execution=0,git_mutations=0,scope='Complete saved path/mode/blob identity reconstruction; no claim to semantic review of all bodies or live HEAD.',inputs=[before_pin,after_pin,packet_pin],changes=changes)
    raw=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    target=HERE/'INVENTORY_VERIFICATION.json'
    with target.open('xb') as out:out.write(raw)
    print(json.dumps({key:report[key] for key in ['passed','base','head','base_tree','head_tree','change_counts','delta_path_count','codex_rs_changes']}))

if __name__=='__main__':main()
