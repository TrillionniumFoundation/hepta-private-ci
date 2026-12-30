"""Metadata-only whole source and installer review; no project execution."""
import ast, base64, gzip, hashlib, io, json, zipfile
from pathlib import Path
B=Path('/workspace/library-files/hepta_private_ci_29c21622_work'); D=B/'ndu_root/home_volume_source_review_v1'
S=B/'runtime_hia/four_modal_joint_home_volume_source_v1/source_package'; P=B/'runtime_hia/four_modal_joint_home_volume_source_v1_delivery'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p):return json.loads(p.read_bytes())
h=read(P/'HANDOFF.json'); raw=(S/'SOURCE_MANIFEST.json').read_bytes(); m=json.loads(raw)
assert pin(raw)==h['source_manifest'] and pin(raw)['sha256']=='3e1b9d6a1e04d6ee8dcd72ab1a7987330feb2d93f27dd3274de49469cbc13707'
files=dict(m['files'],**{'SOURCE_MANIFEST.json':pin(raw)})
assert len(files)==619 and {str(p.relative_to(S)) for p in S.rglob('*') if p.is_file()}==set(files)
asts=0
for name,w in files.items():
    b=(S/name).read_bytes(); assert pin(b)==w
    if name.endswith('.py'):ast.parse(b,filename=name);asts+=1
zraw=(P/'SOURCE_ORIGINALS.zip').read_bytes();assert pin(zraw)==h['source_zip']
with zipfile.ZipFile(io.BytesIO(zraw)) as z:
    assert len(z.namelist())==619 and set(z.namelist())==set(files)
    for name,w in files.items():assert pin(z.read(name))==w
parent=read(B/'runtime_hia/four_modal_joint_dual_volume_source_v1/source_package/SOURCE_MANIFEST.json')
same=[n for n,w in parent['files'].items() if m['files'].get(n)==w]
changed=[n for n,w in parent['files'].items() if n in m['files'] and m['files'][n]!=w]
assert len(same)==563 and set(changed)==set(h['changed_payloads']) and set(parent['files'])<=set(m['files'])
assert all(n in same for n in parent['files'] if n.startswith('dependencies/'))
c=read(P/'INSTALL_CONTRACT.json'); code=(P/'INSTALL_SOURCE.py').read_text()
assert code==(S/'controls/INSTALL_SOURCE.py').read_text() and c['storage_layout']==read(S/'STORAGE_LAYOUT.json')
assert c['storage_layout']['free_bytes_min']=={'home':(72+53)*(1<<30)}
assert c['storage_layout']['free_inodes_min']=={'home':1000016}
parts=[]; normals={}
for mode in ('stage0','stage1','stage2','stage3','install'):
    f=P/'normals'/('INSTALL_'+mode.upper()+'.normal.json'); n=read(f); p=json.loads(n['stdin'])
    assert pin(f.read_bytes())==h['normals'][f.name]
    assert n=={'host':'desktop','executable':'/usr/bin/python3','args':['-I','-B','-u','-c',code], 'cwd':'/home/qian-qi/HeptaRuntimeTasks','env':{},'stdin':n['stdin'],'idempotency_key':h['KEY']+'-source-'+mode,'timeout_seconds':300,'memory_max_bytes':805306368,'cpu_quota_percent':100,'nice':15}
    assert n['stdin'].encode()==(P/'inputs'/('INSTALL_'+mode.upper()+'.stdin.json')).read_bytes() and len(n['stdin'].encode())<1<<20
    assert p['contract']==c and p['mode']==mode
    if mode.startswith('stage'):
        i=int(mode[-1]); assert p['part']['index']==i; b=base64.b64decode(p['part']['base64'],validate=True)
        assert pin(b)==c['parts'][i];parts.append(b)
    else:assert p['part'] is None
    normals[mode]=pin(f.read_bytes())
compressed=b''.join(parts);assert pin(compressed)==c['transport'] and gzip.decompress(compressed)==zraw
assert asts==206
admission={'passed':True,'source_manifest':pin(raw),'source_zip':pin(zraw),'whole_members':619,'AST_only':206,'unchanged_parent_payloads':563,'changed_parent_payloads':26,'full_installer_read':True,'five_formal_normals':normals,'dispatch_authorized':'Five create-only source transport/install stages only','scientific_execution_authorized':False,'actual':None}
(D/'ROOT_INSTALL_SOURCE_ADMISSION.json').write_text(json.dumps(admission,indent=2)+'\n'); print(json.dumps(admission))
