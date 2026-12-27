from pathlib import Path
import ast,base64,hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent
if (ROOT/'PROTOCOL_FROZEN.json').exists():
    raise FileExistsError('protocol frozen; do not rebuild the admitted source')
EVIDENCE=ROOT.parent/'q147_evidence_verified'
sha=lambda b:hashlib.sha256(b).hexdigest()
names={
 'representations.npz':'inputs/output/candidate_04/train_inputs/REPRESENTATIONS.npz',
 'groups.json':'inputs/output/candidate_04/train_inputs/GROUPS.json',
 'R.safetensors':'inputs/inputs/models/robust_f32.safetensors',
 'BP4.safetensors':'inputs/output/candidate_04/CANDIDATE_FROZEN.safetensors',
 'candidate.safetensors':'v2/output/CANDIDATE_FROZEN.safetensors',
 'solver_output.npz':'v2/output/SOLVER_OUTPUT.npz',
 'published_certificate.json':'v2/output/CONDITIONAL_OPTIMALITY_CERTIFICATE.json',
 'original_protocol.json':'v2/PROTOCOL_FROZEN.json'}
archive=ROOT.parent/'Q147_ALL_EVIDENCE_20261218.private.zip'
assert sha(archive.read_bytes())=='496deb9c1c4b6b0144c09f5bd76095c9e5b4e266af8febde9bbbbe5771ecc565'
contents=json.loads((EVIDENCE/'COLLECTION_CONTENTS.json').read_bytes());pins={r['path']:r for r in contents['files']}
files={};data={}
for name,source in names.items():
    raw=(EVIDENCE/source).read_bytes();pin=pins[source]
    assert (len(raw),sha(raw))==(pin['bytes'],pin['sha256'])
    files[name]={'bytes':len(raw),'sha256':sha(raw),'original_archive_path':source};data[name]=raw
manifest={'schema':'hepta.Q147.stdlib_witness.v1','source_archive_sha256':sha(archive.read_bytes()),'files':files,'scope':'narrow fixed-B mathematical problem; not Actor, world corpus or root quality'}
data['WITNESS_MANIFEST.json']=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
witness=ROOT/'WITNESS.private.zip'
with zipfile.ZipFile(witness,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,raw in sorted(data.items()):
        info=zipfile.ZipInfo(name,(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
        z.writestr(info,raw)
wb=witness.read_bytes();vb=(ROOT/'verify_witness.py').read_bytes();template=(ROOT/'colab_supervisor_template.py').read_text()
ast.parse(vb)
constants={'WITNESS_SHA':sha(wb),'VERIFIER_SHA':sha(vb),'WITNESS_B64':base64.b64encode(wb).decode(),'VERIFIER_B64':base64.b64encode(vb).decode()}
source=('\n'.join(k+'='+repr(v) for k,v in constants.items())+'\n'+template).encode()
ast.parse(source);assert len(source)<=262144
(ROOT/'COLAB_SOURCE.private.py').write_bytes(source)
review={'schema':'hepta.Q147.colab_stdlib_review.v1','status':'READY_FOR_STATIC_REVIEW_NOT_EXECUTED','source_bytes':len(source),'source_cap_bytes':262144,'source_sha256':sha(source),'witness_bytes':len(wb),'witness_sha256':sha(wb),'verifier_bytes':len(vb),'verifier_sha256':sha(vb),'supervisor_template_sha256':sha(template.encode()),'input_files':files,'limits':{'cpu_seconds':120,'wall_seconds':180,'address_space_bytes':536870912,'cpu_count':1,'stdout_stderr_file_bytes_each':131072},'verification_attempts':1,'optimizer_calls':0,'model_forward_calls':0,'target_backward_calls':0,'policy_value_evaluations':0,'new_candidates':0,'prior_candidate_adoption_unchanged':'REJECTED; retain BP4','provider':'Colab via hepta-compute standard plan/execute; ready status does not establish allocation','publication_boundary':'WITNESS.private.zip and COLAB_SOURCE.private.py contain checkpoint words; Library/provider only, do not push to Git','not_claimed':['original safe-label semantics','hidden migration','Actor arithmetic','full161 or root/NDU quality','generalization'],'local_qualification':'source AST and original artifact SHA/shape inspection only; actual numerical witness not executed locally'}
(ROOT/'REVIEW_PROTOCOL.json').write_text(json.dumps(review,sort_keys=True,indent=2)+'\n')
print(json.dumps({k:review[k] for k in ['status','source_bytes','source_sha256','witness_bytes','witness_sha256','verifier_bytes','verifier_sha256','supervisor_template_sha256']},indent=2))
