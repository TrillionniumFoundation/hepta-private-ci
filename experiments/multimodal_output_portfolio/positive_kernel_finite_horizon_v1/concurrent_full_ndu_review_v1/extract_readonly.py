"""Read fixed Git objects and exact local evidence. Never import candidate code."""
from pathlib import Path
import hashlib, json, subprocess, difflib

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = BASE / 'repo_audit_concurrent_full_ndu_b46_v1'
REPO = BASE / 'hepta-private-ci'
HEAD = 'b46f69e733a703bcb02e0c0cab28f0ed50db7bf2'
OLD = 'b4fb7e2f41dad512a4c87a6e1333cd2a8f449cbc'
PREFIX = 'experiments/multimodal_output_portfolio/full_ndu_pullback_20261227/'

def unwrap(o):
    for _ in range(12):
        if isinstance(o, dict) and o.get('status') == 'fulfilled' and 'value' in o:
            o = o['value']; continue
        if isinstance(o, dict) and 'content' in o:
            content = o['content']
            if isinstance(content, str): o = json.loads(content); continue
            o = o.get('structuredContent') or json.loads(next(v['text'] for v in content if v.get('type') == 'text'))
            continue
        return o
    raise ValueError('wrapper depth')

def save(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f: f.write(b)

def jb(o): return (json.dumps(o, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode()

raw = (BASE/'root_full_ndu_plan_publication_v1/CONCURRENT_COMPARE.original.json').read_bytes()
compare = unwrap(json.loads(raw))
assert compare['base_commit']['sha'] == OLD
assert compare['commits'][-1]['sha'] == HEAD
assert len(compare['files']) == 36 and len(compare['commits']) == 8
rows = []
for item in compare['files']:
    name = item['filename']; assert name.startswith(PREFIX) and item['status'] == 'added'
    rel = name[len(PREFIX):]
    data = subprocess.run(['git', 'show', HEAD+':'+name], cwd=REPO, check=True, capture_output=True, timeout=30).stdout
    blob = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    assert blob == item['sha']
    save(OUT/'originals'/rel, data)
    old = BASE/'ndu_full_ndu_pullback_v1'/rel
    prior = old.read_bytes() if old.is_file() else None
    rows.append({'path':name,'relative':rel,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'git_blob':blob,
                 'our_original_exists':prior is not None, 'our_original_same':prior==data if prior is not None else None,
                 'our_original_sha256':hashlib.sha256(prior).hexdigest() if prior is not None else None})
    if prior is not None and prior != data and rel.endswith(('.py','.md','.json')):
        diff = ''.join(difflib.unified_diff(prior.decode().splitlines(True), data.decode().splitlines(True),
                      fromfile='our_frozen/'+rel,tofile='concurrent/'+rel))
        save(OUT/'diffs'/(rel.replace('/','__')+'.patch'),diff.encode())
save(OUT/'COMPARE.parsed.json',jb(compare))
save(OUT/'FILE_IDENTITIES.json',jb({'fixed_base':OLD,'fixed_head':HEAD,'files':rows,'count':len(rows)}))
save(OUT/'CONCURRENT_COMPARE.original.json',raw)
save(OUT/'CONCURRENT_COMMIT.original.json',(BASE/'root_full_ndu_plan_publication_v1/CONCURRENT_COMMIT.original.json').read_bytes())
print(json.dumps({'files':len(rows),'bytes':sum(x['bytes'] for x in rows),'different_from_our_existing':[x['relative'] for x in rows if x['our_original_exists'] and not x['our_original_same']], 'no_candidate_execution':True},indent=2))
