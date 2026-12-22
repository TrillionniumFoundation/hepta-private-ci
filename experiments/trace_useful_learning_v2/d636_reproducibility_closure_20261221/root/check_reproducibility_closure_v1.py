from pathlib import Path, PurePosixPath
from collections import Counter
import gzip, hashlib, io, json, tarfile, time, zipfile

started = time.perf_counter()
base = Path('/private/tmp/hepta-d636-reproducibility-closure-d01ae8c518bc-v1')
package = base / 'd636-reproducibility-closure-v1'
out = Path('/private/tmp/hepta-d636-reproducibility-root-check-d01ae8c518bc-v1')

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def pinned(path, size, digest):
    need(path.is_file() and not path.is_symlink(), 'regular file: ' + str(path))
    raw = path.read_bytes()
    need(len(raw) == size and sha(raw) == digest, 'identity: ' + str(path))
    return raw

archive = base / 'D636_REPRODUCIBILITY_CLOSURE_20261221.tar.gz'
pinned(archive,14530639,'581b3a730180b4582c127b79e88cff494180527c8184011ce137c010ec00374f')
pinned(package/'MANIFEST.json',13945,'7266db11e2a73445e31a378d4cb43983e592fbdf5f1d45b5727707910b41fc3a')
manifest = read(package/'MANIFEST.json')
files = {r['path']: r for r in manifest['files']}
need(len(files) == len(manifest['files']) == 44, '44 original content files')
for name, item in files.items():
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts and str(p) == name, 'canonical member')
    pinned(package/name,item['bytes'],item['sha256'])
with tarfile.open(archive,'r:gz') as t:
    members = t.getmembers()
    regular = [m for m in members if m.isfile()]
    need(len({m.name for m in members}) == len(members) and len(regular) == 45, '45 unique regular members')
    need(all(m.isfile() or m.isdir() for m in members), 'archive types')
    seen = set()
    prefix = 'd636-reproducibility-closure-v1/'
    for member in regular:
        need(member.name.startswith(prefix), 'archive root')
        name = member.name[len(prefix):]
        need(name in files or name == 'MANIFEST.json', 'listed archive member')
        need(t.extractfile(member).read() == (package/name).read_bytes(), 'archive/disk bytes')
        seen.add(name)
    need(seen == set(files)|{'MANIFEST.json'}, 'complete archive namespace')

original_audit = Path('/private/tmp/hepta-d636-nonhcsn-research-audit-d01ae8c518bc-v1/D636_NON_HCSN_SOURCE_AUDIT_20261221.tar.gz')
pinned(original_audit,1302196,'e2f871138258c5c52248f15ea97897ed16e34ab06825ccf9d38c8e30dcc3b8d2')
compact = pinned(package/'input/COMPACT_RECORDS.jsonl.gz',1047897,'86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487')
raw = gzip.decompress(compact)
need(len(raw)==8243223 and sha(raw)=='4db179df498f0755bdf2e3f14540dccf7d65bc7b05b1164857c95d368a54f944','compact expanded identity')
rows = [json.loads(line) for line in raw.splitlines()]
need(len(rows)==15000 and len({(r['arm'],r['episode_id']) for r in rows})==15000,'complete paired rows')
arms = {r['arm'] for r in rows}
need(len(arms)==25 and len({r['episode_id'] for r in rows})==600,'paired not independent episodes')
expected_tiers = {'new':300,'a':100,'b1':50,'b2':50,'c':50,'d':50}
need(all(dict(Counter(r['tier'] for r in rows if r['arm']==arm))==expected_tiers for arm in arms),'25 arm tier axes')
alter = read(package/'alter-verification/RESULT.json')
public = read(package/'alter-verification/VERIFIED_PUBLIC_INPUTS.json')
download = read(package/'alter-verification/DOWNLOAD_RESULT.json')
need(alter['completed'] and alter['status']=='PASS' and alter['saved_row_projection_equal'] and alter['record_count']==15000,'preserved projection result')
need(len(public['files'])==public['count']==51 and sum(r['bytes'] for r in public['files'])==79139517,'51 source identities')
download_by_path = {r['path']:r for r in download['files']}
for item in public['files']:
    original = download_by_path[item['path']]
    need(all(item[k]==original[k] for k in ['bytes','sha256','git_blob']),'source provenance')
    need('/34349f603323864809f3b44d037432250d21ef9c/' in item['public_url'],'fixed public revision')
for name in ['scientific_imports','new_bootstrap','model_forwards','robot_rollouts','action_or_state_decode','strict_outcome_re_evaluation']:
    need(alter[name]==0,'scope: '+name)
need((package/'alter-bootstrap-inputs/record_audit_result/COMPACT_RECORDS.jsonl.gz').read_bytes()==compact,'bootstrap input bytes')

bundle = pinned(package/'input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip',12318004,'17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b')
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    names = z.namelist()
    need(len(names)==len(set(names))==657,'exact outer ZIP namespace')
    inner_raw = z.read('BUNDLE_MANIFEST.json')
    need(len(inner_raw)==302254 and sha(inner_raw)=='19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522','original inner manifest')
    inner = json.loads(inner_raw)
    logical = {r['logical_path']:r for r in inner['files']}
    need(len(logical)==len(inner['files'])==861,'861 logical paths')
    objects = {r['object'] for r in inner['files']}
    need(len(objects)==656 and set(names)==objects|{'BUNDLE_MANIFEST.json'},'656 complete CAS objects')
    need(sum(r['bytes'] for r in logical.values())==29464452,'logical byte total')
    for name,item in logical.items():
        p = PurePosixPath(name)
        need(not p.is_absolute() and '..' not in p.parts and str(p)==name,'canonical logical path')
        saved=z.read(item['object'])
        need(len(saved)==item['bytes'] and sha(saved)==item['sha256'],'fixed object identity')
        need(pinned(base/'fixed-c-logical'/name,item['bytes'],item['sha256'])==saved,'all861 actual logical bytes')
closure=read(package/'fixed-c-input-closure/RESULT.json')
need(closure['completed'] and closure['status']=='PASS' and closure['batch_count']==40 and closure['case_count_per_phase']==305,'closure status')
batches=closure['batches'];cases=closure['case_outputs']
need(len(batches)==40 and {(r['phase'],r['batch_index']) for r in batches}=={(phase,i) for phase in ['construct','audit'] for i in range(20)},'40 batch axis')
need(len(cases)==610 and {(r['phase'],r['index']) for r in cases}=={(phase,i) for phase in ['construct','audit'] for i in range(305)},'610 case axis')
need(sum(len(r['input_files']) for r in batches)==160,'input roles')
need(sum(r['payload_reference_count'] for r in batches)==closure['payload_references_verified']==5185,'payload references')
need(sum(r['payload_unique_objects'] for r in batches)==closure['payload_objects_verified_per_batch_sum']==4885,'per batch dedup count')
for name,item in closure['source_files_read'].items():
    need(all(item[k]==logical[name][k] for k in ['bytes','sha256','object']),'closure input identity')
expanded_cases=0
for batch in batches:
    phase,index=batch['phase'],batch['batch_index']
    need(batch['case_indices']==list(range(16*index,min(305,16*(index+1)))),'case roster')
    for item in batch['input_files'].values():
        source=logical[item['logical_path']]
        need(item['bytes']==source['bytes'] and item['sha256']==source['sha256'],'batch input binding')
    path=base/'fixed-c-logical'/batch['result_logical_path']
    saved=pinned(path,batch['result']['bytes'],batch['result']['sha256'])
    with zipfile.ZipFile(io.BytesIO(saved)) as z:
        for row in [r for r in cases if r['phase']==phase and r['batch_index']==index]:
            compressed=z.read(row['member'])
            need(len(compressed)==row['compressed']['bytes'] and sha(compressed)==row['compressed']['sha256'],'case compressed identity')
            expanded=gzip.decompress(compressed)
            need(len(expanded)==row['expanded']['bytes'] and sha(expanded)==row['expanded']['sha256'],'case expanded identity')
            need(row['scientific_result_json_decoded'] is False,'preserved decode scope')
            expanded_cases+=1
    if phase=='audit':
        candidate_path=base/'fixed-c-logical'/batch['input_files']['CANDIDATES.zip']['logical_path']
        construction=base/'fixed-c-logical'/f'formal_receipts/construct/{index:02d}/result'
        need(candidate_path.read_bytes()==construction.read_bytes(),'actual construction/audit bytes')
need(expanded_cases==610,'all case bytes')
jobs={}
for job in ['1a29caef178-d253-8a9b','1a29ca36314-d253-89c7','1a29c9d6d14-d253-8959','1a29c9906be-d253-8903']:
    state=read(Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')/job/'exit.json')
    need(state['exit_code']==0 and not state.get('timed_out') and not state.get('cancelled'),'actual terminal job')
    jobs[job]=state
locks=[r for r in manifest['files'] if PurePosixPath(r['path']).name.startswith('.hepta-lock-')]
need(len(locks)==6 and all(r['bytes']==0 and r['sha256']==sha(b'') for r in locks),'six empty helper locks')
out.mkdir(exist_ok=False)
result={'schema':'hepta.root.reproducibility-closure-check.v1','passed':True,'archive_sha256':sha(archive.read_bytes()),'manifest_sha256':sha((package/'MANIFEST.json').read_bytes()),'original_regular_members':45,'original_tar_entries':len(members),'content_files':44,'empty_helper_lock_files':6,'alter_rows':15000,'alter_paired_episodes':600,'alter_arms':25,'alter_public_input_identities':51,'root_public_projection_reexecuted':False,'fixed_c_logical_files_rechecked':861,'fixed_c_unique_objects':656,'fixed_c_batches':40,'fixed_c_case_gzip_rechecked':expanded_cases,'fixed_c_payload_refs_in_preserved_report':5185,'jobs':jobs,'original_audit_archive_unchanged':True,'root_scientific_imports':0,'root_model_calls':0,'root_optimizer_calls':0,'root_graph_decodes':0,'root_case_scientific_json_decodes':0,'wall_seconds':time.perf_counter()-started,'checker_sha256':sha(Path(__file__).read_bytes()),'scope':'Full package and original-object identities, all actual861 materialized paths, saved610 gzip bytes and complete input/output axes. Original projection code reviewed and result retained; no repetition of ALTER public record projection or scientific experiments.'}
(out/'ROOT_REPRODUCIBILITY_CHECK.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
