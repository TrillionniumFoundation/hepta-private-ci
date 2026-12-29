"""Independent standard-library metadata checks; never import candidate modules."""
from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import stat
import warnings
import zipfile

BASE = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
SOURCE = BASE/'ndu_theory/ndu_iterative_J_saved_reader_v1r1'
OLD = BASE/'ndu_theory/ndu_iterative_J_saved_reader_v1'
DELIVERY = SOURCE.with_name(SOURCE.name+'_delivery')
OUT = Path(__file__).resolve().parent
checks = []
readset = {}

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path):
    raw = path.read_bytes()
    readset[str(path)] = pin(raw)
    return raw

def need(value, label):
    if not value:
        raise AssertionError(label)
    checks.append(label)

def parsed(path):
    return json.loads(read(path))

def constants(raw):
    out = {}
    for n in ast.parse(raw).body:
        if isinstance(n, ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0], ast.Name):
            try:
                out[n.targets[0].id] = ast.literal_eval(n.value)
            except (ValueError,TypeError):
                pass
    return out

def zip_check(raw, wanted, label):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names)==len(set(names)) and set(names)==set(wanted),label+'.namespace')
        need(not z.comment,label+'.no_comment')
        for item in z.infolist():
            need(not item.is_dir() and not item.flag_bits&1
                 and stat.S_IFMT(item.external_attr>>16) in (0,stat.S_IFREG),
                 label+'.regular.'+item.filename)
            with z.open(item) as f:
                body = f.read()
                need(f.read(1)==b'' and len(body)==item.file_size,label+'.EOF.'+item.filename)
            need(body==wanted[item.filename],label+'.CRC_bytes.'+item.filename)
    return len(names)

mfraw = read(SOURCE/'SOURCE_MANIFEST.json')
need(pin(mfraw)=={'bytes':14326,'sha256':'7fee4124ee5f06a442522cd622e5b3a4d30409fa674b4fc795dbc7228f07c182'},'frozen.R1_manifest')
mf = json.loads(mfraw)
oldraw = read(OLD/'SOURCE_MANIFEST.json')
need(pin(oldraw)=={'bytes':11137,'sha256':'1999b24f5730010cf1693a76c2b6b10102217a44f6f29a0bcbf289c9a1f4ed89'},'frozen.V1_manifest')
oldmf = json.loads(oldraw)
payload = {n:read(SOURCE/n) for n in mf['files']}
oldpayload = {n:read(OLD/n) for n in oldmf['files']}
for name,raw in payload.items():
    need(pin(raw)==mf['files'][name],'R1.payload.'+name)
for name,raw in oldpayload.items():
    need(pin(raw)==oldmf['files'][name],'V1.payload.'+name)
same = sorted(n for n in oldpayload if payload.get(n)==oldpayload[n])
changed = sorted(n for n in oldpayload if n in payload and payload[n]!=oldpayload[n])
new = sorted(set(payload)-set(oldpayload))
need(len(payload)==92 and len(oldpayload)==72 and len(same)==64 and len(new)==20,'exact.payload_counts')
need(changed==sorted(['PROTOCOL_ZH.md','ROOT_SEQUENCE_ZH.md','controls/BUILD_REQUEST.py',
    'controls/INSTALL_SOURCE.py','source/iwr_contract.py','source/normal.py',
    'templates/INPUT.template.json','templates/NORMAL_REQUEST.template.json']),'exact.eight_changed_paths')
need(set(oldpayload)<=set(payload),'no_parent_deletion')
arc = read(DELIVERY/'SOURCE_ORIGINALS.zip')
need(pin(arc)=={'bytes':594104,'sha256':'da59350b45dacc38bedab677b0e470a113f90b496ed57683be51d5f82a889c3f'},'frozen.R1_ZIP')
members = zip_check(arc,{**payload,'SOURCE_MANIFEST.json':mfraw},'R1_ZIP')
v1zip = payload['provenance/v1_reader/SOURCE_ORIGINALS.zip']
old_members = zip_check(v1zip,{**oldpayload,'SOURCE_MANIFEST.json':oldraw},'V1_preserved_ZIP')
need(payload['provenance/v1_reader/SOURCE_MANIFEST.json']==oldraw,'V1_original_manifest')
for n in changed:
    need(payload['provenance/v1_reader/'+n]==oldpayload[n],'preserved.changed_original.'+n)
peer = BASE/'repo_audit/iterative_J_saved_reader_peer_v1'
for a,b in [('PEER_HANDOFF.json','HANDOFF.json'),('PEER_REVIEW_ZH.md','REVIEW_ZH.md')]:
    need(payload['provenance/v1_reader/'+a]==read(peer/b),'preserved.independent_peer.'+a)
identity_old=b'ndu-iterative-J-saved-reader-29c21622-v1'
identity_new=b'ndu-iterative-J-saved-reader-29c21622-v1r1'
for name in ['controls/BUILD_REQUEST.py','controls/INSTALL_SOURCE.py']:
    need(oldpayload[name].replace(identity_old,identity_new)==payload[name],'only.namespace.'+name)
expected_contract=oldpayload['source/iwr_contract.py'].replace(identity_old,identity_new).replace(
    b"PROFILE = 'ndu.iterative-J.saved-originals-reader.v1'",b"PROFILE = 'ndu.iterative-J.saved-originals-reader.v1r1'")
need(expected_contract==payload['source/iwr_contract.py'],'only.KEY_PROFILE.contract')
for name in ['templates/INPUT.template.json','templates/NORMAL_REQUEST.template.json']:
    need(oldpayload[name].replace(identity_old,identity_new)==payload[name],'only.namespace.'+name)
need(payload['RESOURCE_BOUNDS_ZH.md']==oldpayload['RESOURCE_BOUNDS_ZH.md'],'resource_document.unchanged')
need(payload['source/run_saved.py']==oldpayload['source/run_saved.py'],'outer.unchanged')
need(payload['source/reader_io.py']==oldpayload['source/reader_io.py'],'I/O_and_budget.unchanged')
pc = constants(payload['source/preexec_placement.py'])
wrapper = pc['WRAPPER'].encode('utf8')
need(pc['CPU']==23 and type(pc['CPU']) is int and pc['OUTER_PYTHON']=='/usr/bin/python3','exact.CPU23_outer')
need(pin(wrapper)==pc['WRAPPER_PIN']=={'bytes':508,'sha256':'c7f9bbf4a84bb1eab6c2dd856b5eb3457a4c639696cb0549a7af4dc15f7e9c67'},'exact.wrapper_AST_literal_pin')
need(wrapper==payload['provenance/placement/PREEXEC.original.py'],'exact.wrapper_preserved_source')
historic=json.loads(payload['provenance/placement/ORIGINAL_NORMAL_REQUEST.json'])
need(historic['executable']=='/usr/bin/python3' and historic['args'][:4]==['-I','-B','-S','-c']
    and historic['args'][4].encode('utf8')==wrapper and historic['args'][5]=='22',
    'historical_CPU22_request_proves_only_wrapper_source')
producer=BASE/'runtime_hia/iterative_J_data_relocation_v1/source_package/source/run_once.py'
producerraw=read(producer)
need(producerraw==payload['provenance/producer/run_once.py'],'producer.original_stdout_source')
print_expected=ast.parse("print(__import__('json').dumps(receipt, sort_keys=True, allow_nan=False), flush=True)").body[0]
need(any(ast.dump(n)==ast.dump(print_expected) for n in ast.walk(ast.parse(producerraw))
         if isinstance(n,ast.Expr)), 'producer.exact_receipt_print_AST')
packetraw=read(DELIVERY/'SOURCE_PACKET.json')
need(pin(packetraw)=={'bytes':792497,'sha256':'b3c35b7d538ab20964d192dab7ee77f29277a537c7dd702c5e805d649490411c'},'frozen.packet')
packet=json.loads(packetraw)
need(base64.b64decode(packet['archive']['base64'],validate=True)==arc,'packet.complete_ZIP')
need(packet['source_manifest']==pin(mfraw) and packet['payload_count']==92,'packet.source_identity')
installer=read(DELIVERY/'INSTALL_SOURCE.py')
need(installer==payload['controls/INSTALL_SOURCE.py'],'external.installer_identical')
request=parsed(DELIVERY/'INSTALL_NORMAL_REQUEST.json')
need(request['args']==['-I','-B','-S','-c',installer.decode('utf8')]
    and request['stdin'].encode('utf8')==packetraw,'formal.stdin_and_exact_installer')
need(set(request)=={'host','executable','args','cwd','idempotency_key','cpu_quota_percent',
    'memory_max_bytes','nice','timeout_seconds','stdin'},'formal.no_unexpected_fields')
need(request['host']=='desktop' and request['executable']=='/usr/bin/python3'
    and request['cwd']=='/home/qian-qi/HeptaRuntimeTasks'
    and request['idempotency_key']=='ndu-iterative-J-saved-reader-source-install-29c21622-v1r1'
    and request['memory_max_bytes']==256<<20 and request['timeout_seconds']==330
    and request['cpu_quota_percent']==100 and request['nice']==15,'formal.fixed_resources')
review=json.loads(payload['templates/ROOT_REVIEW.template.json'])
need(all(review[k] is False for k in ['producer_source_and_peer_reviewed','actual_complete_normal_admitted',
    'actual_archive_and_receipt_pins_reviewed','same_key_attempts_reconciled',
    'resources_currently_observed','saved_only_scope_and_limits_approved']), 'review.six_false_flags')
need(review['global_first_run_assertion'] is None and review['new_scientific_execution_authorized'] is False,
    'review.no_first_run_or_scientific_permission')
astrows=[]
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter('always')
    for name,raw in payload.items():
        if name.endswith('.py'):
            tree=ast.parse(raw,filename=name);compile(tree,name,'exec');astrows.append(name)
    tree=ast.parse(wrapper,filename='WRAPPER.literal.py');compile(tree,'WRAPPER.literal.py','exec')
need(len(astrows)==60,'AST.exact60_payloads')
need(len(caught)==0,'AST.zero_warnings')
result={'schema':'repo-audit.iterative-J-reader-v1r1.metadata.v1','passed':True,
    'source_manifest':pin(mfraw),'parent_manifest':pin(oldraw),'archive':pin(arc),
    'payloads':len(payload),'members':members,'preserved_parent_members':old_members,
    'same_parent_files':same,'changed_parent_files':changed,'new_files':new,
    'checks_count':len(checks),'checks':checks,'AST_payloads':astrows,'AST_wrapper_literal':True,
    'warnings':[],'readset':readset,'candidate_imports':0,'candidate_calls':0,
    'reader_executions':0,'H_calls':0,'Git_ref_writes':0,'actual_result':None}
dest=OUT/'METADATA_CHECK.json'
with dest.open('xb') as f:
    f.write(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8')+b'\n')
print(json.dumps({'passed':True,'checks':len(checks),'AST_payloads':len(astrows),
    'AST_wrapper_literal':True,'output':str(dest),'pin':pin(dest.read_bytes())},sort_keys=True))
