"""Root byte/AST/transport admission; never imports project/runtime code."""
from pathlib import Path
import ast,base64,hashlib,io,json,math,zipfile

R=Path(__file__).resolve().parent
B=R.parents[1]
S=B/'repo_audit/exact_joint_law_hia_task_owned_v1/source_package'
D=B/'repo_audit/exact_joint_law_hia_task_owned_v1_delivery'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def js(b):
    def pairs(rows):
        out={}
        for k,v in rows:
            assert k not in out;out[k]=v
        return out
    def finite(word):
        x=float(word);assert math.isfinite(x);return x
    def bad(word):raise ValueError(word)
    return json.loads(b,object_pairs_hook=pairs,parse_float=finite,parse_constant=bad)
def zipall(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        infos=z.infolist();assert len(infos)==len({x.filename for x in infos})
        assert all(not x.is_dir() and not x.flag_bits&1 for x in infos)
        values={x.filename:z.read(x) for x in infos};assert all(len(values[x.filename])==x.file_size for x in infos)
    return values
mf=(S/'SOURCE_MANIFEST.json').read_bytes()
assert pin(mf)=={'bytes':13633,'sha256':'267832c406aa24cb5730e6ba2110959f664ec1262fdd1b4e77e4f05da0348fe0'}
m=js(mf);assert m['actual'] is None and m['source_only'] is True
files={p.relative_to(S).as_posix():p.read_bytes() for p in S.rglob('*') if p.is_file()}
assert all(not p.is_symlink() for p in S.rglob('*'))
rows={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in m['files']}
assert len(rows)==len(m['files'])==80 and set(files)==set(rows)|{'SOURCE_MANIFEST.json'}
assert all(pin(files[n])==v for n,v in rows.items())
raw=(D/'SOURCE_ORIGINALS.zip').read_bytes()
assert pin(raw)=={'bytes':1349334,'sha256':'a2472ed310a9097330322f1cab3ea9f9592a003459d4c95534c1094292363bf2'}
assert zipall(raw)==files
asts=[]
for n,b in files.items():
    if n.endswith('.py'):
        tree=ast.parse(b,filename=n);compile(tree,n,'exec',dont_inherit=True);asts.append(n)
installer=(D/'INSTALL_AND_STAGE.py').read_bytes();tree=ast.parse(installer)
contract=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='CONTRACT' for t in n.targets))
assert contract['zip']==pin(raw) and contract['manifest_sha256']==pin(mf)['sha256'] and contract['members']==81
normals={}
assembled=b''
for i in range(3):
    name=f'NORMAL_STAGE_{i:02d}.json';n=js((D/name).read_bytes());normals[name]=pin((D/name).read_bytes())
    assert n['args']==['-I','-B','-u','-c',installer.decode(),'stage',str(i)]
    part=js(n['stdin']);assert part['schema']=='ndu.hia.task-owned.source-part.v1' and type(part['index']) is int and part['index']==i
    b=base64.b64decode(part['base64'],validate=True);assert pin(b)==contract['parts'][i];assembled+=b
    assert n['idempotency_key']==m['namespace']+f'-source-stage-{i:02d}'
    assert len(n['stdin'].encode())<=1<<20
assert assembled==raw
name='NORMAL_INSTALL_REQUEST.json';n=js((D/name).read_bytes());normals[name]=pin((D/name).read_bytes())
assert n['args']==['-I','-B','-u','-c',installer.decode(),'install']
assert n['idempotency_key']==m['namespace']+'-source-install-v1'
assert js(n['stdin'])=={'schema':'ndu.hia.task-owned.source-install.v1','source_zip':pin(raw),'source_manifest_sha256':pin(mf)['sha256']}
for name in normals:
    n=js((D/name).read_bytes())
    assert set(n)=={'args','cpu_quota_percent','cwd','env','executable','host','idempotency_key','memory_max_bytes','nice','stdin','timeout_seconds'}
    assert n['host']=='x230' and n['executable']=='/home/qian/hepta-hia-release-e8e4620c-270d-r3/venv/bin/python3'
    assert n['cwd']=='/home/qian/HeptaRuntimeTasks' and n['env']=={'LC_ALL':'C.UTF-8','PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1'}
    assert (n['timeout_seconds'],n['cpu_quota_percent'],n['memory_max_bytes'],n['nice'])==(120,100,256<<20,15)
parent=js(files['provenance/parent/SOURCE_MANIFEST.original.json'])
parent_pins={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in parent['files']}
for n,b in files.items():
    if n.startswith('minimum_source/'):
        assert pin(b)==parent_pins['source/'+n.removeprefix('minimum_source/')]
    elif n.startswith('provenance/parent/') and n!='provenance/parent/SOURCE_MANIFEST.original.json':
        assert pin(b)==parent_pins[n.removeprefix('provenance/parent/')]
for bits in (225,340):
    mapping=js(files[f'fixtures/{bits}_SOURCE_MAP.json'])
    archive=files['fixtures/225_ORIGINALS.zip' if bits==225 else 'fixtures/340_CASES_ORIGINAL.zip']
    assert pin(archive)=={k:mapping['archive'][k] for k in ('bytes','sha256')}
    members=zipall(archive)
    stream=members[mapping['member'] if bits==225 else mapping['member']['path']]
    expected=({'bytes':mapping['member_bytes'],'sha256':mapping['member_sha256']} if bits==225 else {k:mapping['member'][k] for k in ('bytes','sha256')})
    assert pin(stream)==expected
    selected=files[f'fixtures/{bits}_CASE.original.jsonl']
    off=mapping['row_offset'] if bits==225 else mapping['byte_offset'];assert stream[off:off+len(selected)]==selected
    assert js(selected)['case']==(45 if bits==225 else 113)
    assert stream.splitlines(keepends=True)[45 if bits==225 else 113]==selected
    a=js(files['fixtures/225_ROOT_ADMISSION.original.json' if bits==225 else 'fixtures/340_ROOT_COMPLETE_ADMISSION.json'])
    assert a['passed'] is True
    if bits==225:
        assert a['functional_archive']==pin(archive) and a['cases']==pin(stream)
    else:
        assert a['artifacts']['CASES_ORIGINAL.zip']==pin(archive) and a['independent_saved_integer_relations']['cases']==pin(stream)
        assert a['artifacts']['CASE_INDEX.json']==pin(files['fixtures/340_CASE_INDEX.json'])
        assert a['saved_reader_job']['result']==pin(files['fixtures/340_SAVED_RESULT.json'])
result={'schema':'ndu.hia.task-owned.root-source-install-admission.v1','passed':True,
        'source_manifest':pin(mf),'source_zip':pin(raw),'installer':pin(installer),'members':len(files),
        'AST_files':len(asts),'transport_normals':normals,'whole_source_fixture_archives_verified':True,
        'three_stage_and_install_authorized':True,'actual_native_service_authorized_here':False,
        'old_provider_configuration_recovered':False,'project_functions_executed':0,'actual':None}
(R/'ROOT_SOURCE_INSTALL_AUTHORIZATION.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
