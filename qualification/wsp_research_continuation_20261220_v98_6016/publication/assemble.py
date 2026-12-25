from pathlib import Path
import hashlib, json, shutil

ROOT=Path('/tmp/wsp601614-v98-publication')
TREE=ROOT/'tree'
PREFIX='qualification/wsp_research_continuation_20261220_v98_6016'
CANONICAL='qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
items=[]

def add(source, relative, expected=None):
    src=Path(source); raw=src.read_bytes()
    pin={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if expected:
        assert all(pin[k]==expected[k] for k in pin),str(src)
    target=TREE/relative
    assert not target.exists() and not Path(relative).is_absolute() and '..' not in Path(relative).parts
    target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    items.append({'path':relative,**pin,'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'source_path':str(src)})

assert not TREE.exists(), 'immutable initial assembly'
TREE.mkdir(parents=True)
whitelists=[
('/tmp/wsp601614-H3-public-delivery-v1/PUBLIC_WHITELIST.json','H3'),
('/tmp/wsp601614-fixed-b49-projection-v98/public_v1/PUBLIC_WHITELIST.json','projection'),
('/tmp/wsp601614-fixed-b49-projection-v98/public_precheck_v1/PUBLIC_WHITELIST.json','precheck'),
('/tmp/wsp601614-neuron-shards-v103/account_control_sunfo_r1/E00/failure_public_v1/PUBLIC_WHITELIST.json','E00')]
for name,kind in whitelists:
    m=json.loads(Path(name).read_text());total=0
    for x in m['files']:
        src=x.get('path',x.get('source_path'))
        if kind=='H3':rel=x['repository_relative_path']
        elif kind=='E00':rel=x['public_path']
        else:rel=('fixed_b49_q147_projection/' if kind=='projection' else 'projection_retraction_precheck/')+x['relative_path']
        add(src,PREFIX+'/'+rel,x);total+=x['bytes']
    if 'file_count' in m:assert len(m['files'])==m['file_count']
    if 'total_bytes' in m:assert total==m['total_bytes']
    add(name,PREFIX+'/publication/'+kind+'_PUBLIC_WHITELIST.json')

theory=Path('/tmp/wsp601614-root-v98-theory')
root_recount={'ROOT_RECOUNT_H3.py','ROOT_RECOUNT_H3_V1_FAILED.py.txt','ROOT_RECOUNT_H3_V1_FAILURE.json','H3_ROOT_RECOUNT.json'}
for name in sorted(root_recount):add(theory/name,PREFIX+'/new32_H3_actual/root_audit/'+name)
for p in sorted(theory.rglob('*')):
    if p.is_file() and p.name not in root_recount:
        assert p.suffix in {'.py','.md','.json'},p
        add(p,PREFIX+'/first_hit_four_constraints/'+str(p.relative_to(theory)))

v=Path('/tmp/wsp601614-neuron-V-shards-v104')
freeze=json.loads((v/'SOURCE_FREEZE.json').read_text())
for x in freeze['files']:add(v/x['name'],PREFIX+'/neuron_V_shards_v104/'+x['name'],x)
for name in ['SOURCE_FREEZE.json','ROOT_SOURCE_REVIEW.json']:
    add(v/name,PREFIX+'/neuron_V_shards_v104/'+name)
add(ROOT/'literature/PRIMARY_SOURCE_UPDATE_ZH.md',PREFIX+'/literature/PRIMARY_SOURCE_UPDATE_ZH.md')
add(ROOT/'document'/Path(CANONICAL).name,CANONICAL)
add(ROOT/'update_report.py',PREFIX+'/publication/update_report.py')
assert len({x['path'] for x in items})==len(items)
out={'schema':'wsp-v98-preformat-assembly-v1','parent_commit':'8eb55e912cfd17d006e3807dec5988c454afdb32','base_tree':'80e15b0662b6d4c5bffa8b5a186a5ae3a4160e82','canonical_path':CANONICAL,'prefix':PREFIX,'files':items,'file_count':len(items),'total_bytes':sum(x['bytes'] for x in items)}
(ROOT/'ASSEMBLY.private.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'files':len(items),'bytes':out['total_bytes']}))
