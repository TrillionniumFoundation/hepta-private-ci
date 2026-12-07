"""Independent stored-byte/claim audit; does not run the numerical study."""
import collections
from fractions import Fraction
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT=Path(__file__).resolve().parent
p=ROOT/'signed-self-results.tar.gz'
raw=p.read_bytes()
git=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
assert len(raw)==168410
assert hashlib.sha256(raw).hexdigest()=='fcf6f7ae8cbaef11921ebcb66555f4080e0ae3c66af699730b364bd6b87837b9'
assert git(raw)=='78744ab6431f076be99019347357a0bb11db4a2d'
with tarfile.open(p,'r:gz') as t:
    members=t.getmembers()
    assert len(members)==36 and len({m.name for m in members})==36
    assert all(m.isfile() and not PurePosixPath(m.name).is_absolute()
               and '..' not in PurePosixPath(m.name).parts for m in members)
    assert sum(m.size for m in members)==1308701
    files={m.name:t.extractfile(m).read() for m in members}
manifest=json.loads(files['ORIGINAL_FILE_MANIFEST.json'])
assert set(manifest['files'])==set(files)-{'ORIGINAL_FILE_MANIFEST.json'}
for name,desc in manifest['files'].items():
    b=files[name]
    assert desc['bytes']==len(b)
    assert desc['sha256']==hashlib.sha256(b).hexdigest()
    assert desc['git_blob_sha']==git(b)
sm=json.loads(files['source-v2/SOURCE_MANIFEST.json'])
for name,desc in sm['files'].items():
    b=files['source-v2/'+name]
    assert desc['bytes']==len(b) and desc['sha256']==hashlib.sha256(b).hexdigest()
    assert desc['git_blob_sha']==git(b)
assert hashlib.sha256(files['inputs/TABLES.json']).hexdigest()=='536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79'
seal=json.loads(files['attempt-01/PROPOSAL_SEAL.json'])
assert seal['source_commit']=='91bff90361a0d3cc2815d2d41a4ea88befb0469f'
for key,name in [('proposal','PROPOSALS.json'),('search_log','SEARCH.jsonl')]:
    b=files['attempt-01/'+name]
    assert seal[key]['sha256']==hashlib.sha256(b).hexdigest()
    assert seal[key]['git_blob_sha']==git(b)
pr=json.loads(files['attempt-01/PROPOSALS.json'])
vr=json.loads(files['attempt-01/VERIFICATION.json'])
assert len(pr['candidates'])==len(vr['candidate_results'])==96
assert len({v['cell_id'] for v in pr['candidates']})==48
assert vr['proposals_sha256']==hashlib.sha256(files['attempt-01/PROPOSALS.json']).hexdigest()
assert all(c['source']=='uniform_fallback' and
           all(w==c['weight_denominator'] for w in c['weight_numerators'])
           for c in pr['candidates'])
assert len({c['id'] for c in pr['candidates']})==96
assert {c['id'] for c in pr['candidates']}=={c['id'] for c in vr['candidate_results']}
ratios=collections.Counter()
frac=lambda d:Fraction(int(d['numerator']),int(d['denominator']))
target=1-Fraction(1,2**24)
for c in vr['candidate_results']:
    w=c['witness']; expected=19 if c['path_index']==0 else 8
    assert c['status']=='FAIL' and c['candidate_source']=='uniform_fallback'
    assert c['visited_boxes']==0 and c['passed_leaves']==[]
    assert w['candidate']==c['id'] and frac(w['u'])==-30
    assert frac(w['lower'])==frac(w['upper'])==expected>target
    assert w['strict_lower_exceeds_target'] is True
    ratios[str(expected)]+=1
assert vr['candidate_counts']=={'FAIL':96} and vr['cell_counts']=={'FAIL':48}
assert files['attempt-01/BOX_CHECKS.jsonl']==b''
assert pr['lp_calls']==177
for data in [pr,vr]:
    assert data['fits']==data['network_forwards']==data['fresh_episodes']==0
outer=json.loads(files['attempt-01-outer/OUTER_EXECUTION.json'])
assert outer['study_exit_code']==0 and outer['failure'] is None and not outer['outer_timeout']
audit=json.loads(files['postrun-review-01/AUDIT.json'])
assert audit['passed'] and audit['failures']==[] and audit['total_checks']==5173
report={
    'schema':'hepta.hcsn.root-stored-archive-review.v1',
    'archive_sha256':hashlib.sha256(raw).hexdigest(),'archive_git_blob':git(raw),
    'archive_members':len(files),'member_identity_checks':len(manifest['files']),
    'source_identity_checks':len(sm['files']),'candidate_links_and_witnesses_checked':96,
    'unique_self_blocks':48,'actual_uniform_witness_ratios':dict(ratios),
    'proposal_seal_matches':True,'fixed_tables_matches':True,'outer_exit_zero':True,
    'reported_separate_audit_checks':5173,'lp_calls':177,
    'new_study_runs':0,'new_geometry_calls':0,'new_fits':0,'new_forwards':0,
    'passed':True,
    'scope':'Stored-byte identity, provenance and finite-result claim audit only. Does not rerun or independently prove the full interval kernel, LP infeasibility, arbitrary weights or nonlinear stability.'
}
with (ROOT/'SIGNED_SELF_ROOT_ARCHIVE_REVIEW.json').open('x') as f:
    json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(report,sort_keys=True))
