"""Read bytes/AST/YAML only; never import candidate, compiler or runtime code."""
from collections import Counter
from pathlib import Path
import sys
import ast
import difflib
import hashlib
import json
import subprocess
import zipfile
import zlib
import yaml

ROOT = Path(sys.argv[1]).resolve()
OLD = ROOT / "before"
NEW = ROOT / "capsule"
CHECKS = 0


def need(value, name):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(name)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def functions(raw):
    text = raw.decode()
    return {n.name: (ast.get_source_segment(text, n) + "\n").encode()
            for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}


def read_json(path):
    return json.loads(path.read_bytes())


original = Path(sys.argv[2])
raw = original.read_bytes()
need(pin(raw) == {"bytes": 15523206, "sha256": "22c16a3f79bfe423191abd162e06d667c58d18dbb813438347119cfcad26888d"}, "original full compressed archive")
prefix = 'hepta-gaussian-prior-reference-r2-53295324661-1-artifact/'
transport = read_json(NEW / 'inputs/ACCEPTED_REFERENCE_ARTIFACT_FILES_R0.json')
with zipfile.ZipFile(original) as z:
    need(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())) == 406, "original CRC and unique namespace")
    need(set(z.namelist()) == set(transport['files']), "all 406 transported original members")
    for info in z.infolist():
        body = z.read(info)
        need(transport['files'][info.filename] == {**pin(body), 'crc32': info.CRC}, "actual original member pin")
        need((zlib.crc32(body) & 0xffffffff) == info.CRC, "each original member CRC")
    for p in OLD.rglob('*'):
        if not p.is_file():
            continue
        name = p.relative_to(OLD).as_posix()
        origin = prefix + ('published_workflow.yml' if name.endswith('.yml') else 'frozen/' + name)
        need(p.read_bytes() == z.read(origin), "every preserved original source byte")
    need(z.read(transport['reference_member']) == (ROOT / 'private_inputs/REFERENCE_ACCEPTED.zip').read_bytes(), "exact private inner archive retained")
need(sum(row['bytes'] for row in transport['files'].values()) == 15401880, "original expanded count")

manifest = read_json(NEW / 'CONTROL_MANIFEST_R1.json')
actual = {p.relative_to(NEW).as_posix() for p in NEW.rglob('*') if p.is_file()}
need(actual == set(manifest['files']) | {'CONTROL_MANIFEST_R1.json'}, "public closed source namespace")
need('inputs/REFERENCE_ACCEPTED.zip' not in actual, "private original not inserted into public Git capsule")
source_bytes = 0
python_count = 0
for name, wanted in manifest['files'].items():
    body = (NEW / name).read_bytes()
    need(pin(body) == wanted, 'source identity ' + name)
    source_bytes += len(body)
    if name.endswith('.py'):
        tree = ast.parse(body, filename=name)
        python_count += 1
        need(len(body.splitlines()) < 500, "original Python line bound")
        need(not any(isinstance(n, ast.ImportFrom) and n.module == '__future__' for n in ast.walk(tree)), "original Python convention")
need(python_count == 26, "frozen workflow AST inventory")

old_paths = {p.relative_to(OLD).as_posix() for p in OLD.rglob('*') if p.is_file() and not p.name.endswith('.yml')}
changed = sorted(n for n in old_paths if (OLD / n).read_bytes() != (NEW / n).read_bytes())
need(changed == sorted(['CONTROL_MANIFEST_R1.json', 'REFERENCE_ACCEPTANCE_TEMPLATE_R1.json',
    'check_control_source.py', 'ci/ci_common.py', 'ci/collect_artifact.py',
    'ci/prepare_actions.py', 'source/review_saved.py']), "only seven revised original paths")
protected = [n for n in old_paths if n.startswith('prototype/') or
    n.startswith('source/') and n != 'source/review_saved.py']
protected += ['ci/held_service.py', 'ci/launch_actions.py', 'CONTROL_PLAN_R1.json',
              'inputs/CALL_INVENTORY_R1.json', 'inputs/COMPILER_SOURCE_INVENTORY.json']
for n in protected:
    need((OLD / n).read_bytes() == (NEW / n).read_bytes(), 'full protected original ' + n)
origin = read_json(NEW / 'NATIVE78_SOURCE_ORIGIN_R3.json')
need(set(origin['source_paths_byte_identical']) == old_paths - set(changed), "complete true byte-identical list")

function_records = {}
for p in sorted((OLD).rglob('*.py')):
    n = p.relative_to(OLD).as_posix()
    before, after = functions(p.read_bytes()), functions((NEW / n).read_bytes())
    function_records[n] = {
        'unchanged': sorted(k for k in before.keys() & after.keys() if before[k] == after[k]),
        'changed': sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        'added': sorted(after.keys() - before.keys()), 'removed': sorted(before.keys() - after.keys())}
need(not any(function_records['ci/held_service.py'][k] for k in ('changed','added','removed')), "all held service functions unchanged")
need(not any(function_records['ci/launch_actions.py'][k] for k in ('changed','added','removed')), "all launch functions unchanged")
need(function_records['ci/ci_common.py']['changed'] == ['work_path'], "common function changes only identity path")
need(function_records['ci/prepare_actions.py']['added'] == ['stage_accepted_reference'], "one new transport function")

old_reader = (OLD / 'source/review_saved.py').read_text()
expected_reader = old_reader.replace('    import oracle_lift\n','').replace('numeric_checks','accepted_positive_comparisons')
expected_reader = expected_reader.replace('                oracle_lift.check(bytes.fromhex(standard["source_hex"]), output)\n','')
expected_reader = expected_reader.replace('"standard_numeric_saved_checks": accepted_positive_comparisons','"accepted_reference_positive_comparisons": accepted_positive_comparisons')
expected_reader = expected_reader.replace('              "independent_raw_Fraction_and_binary64_path": True,','              "original_independent_reference_previously_reviewed": True,\n              "actual_new_reference_evaluations": 0,')
new_reader = (NEW / 'source/review_saved.py').read_text()
need(expected_reader == new_reader, "full reader exact no-recompute derivation")
def conditions(text):
    return [ast.dump(n, include_attributes=False).replace('accepted_positive_comparisons','numeric_checks')
            for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
            and n.func.value.id == 'C' and n.func.attr == 'need']
need(conditions(old_reader) == conditions(new_reader), "all original acceptance C.need conditions retained")
need(not any(isinstance(n, ast.Import) and any(a.name == 'oracle_lift' for a in n.names)
             for n in ast.walk(ast.parse(new_reader))), "no reader oracle import")

acceptance = read_json(NEW / 'REFERENCE_ACCEPTANCE_TEMPLATE_R1.json')
proof_raw = (NEW / 'inputs/REFERENCE_SAVED_REVIEW_R1.json').read_bytes()
proof = json.loads(proof_raw)
need(pin(proof_raw) == acceptance['independent_saved_review'] and proof['status'] == 'passed' and
     proof['outer_exit_code'] == 0 and proof['whole_stdout_checks'] == 68339, "actual completed saved reference review")
need(acceptance['archive'] == transport['reference_archive'] and
     acceptance['original_outer_archive'] == transport['original_archive'], "same frozen original reference")
with zipfile.ZipFile(ROOT / 'private_inputs/REFERENCE_ACCEPTED.zip') as z:
    need(len(z.namelist()) == 167 and z.testzip() is None, "same original inner full CRC")
    need(pin(z.read('RESULT.json')) == acceptance['result'], "same original RESULT")
    need(pin(z.read('REFERENCE_BINDING.json')) == acceptance['binding'], "same original binding")
    need(z.read('CALL_INVENTORY_R1.json') == (NEW/'inputs/CALL_INVENTORY_R1.json').read_bytes(), "same original 78 call order")

inventory = read_json(NEW / 'inputs/CALL_INVENTORY_R1.json')
need(len(inventory['standard_ids']) == 51 and len(inventory['positive_ids']) == 13, "fixed standard inventory")
need(len({r['id'] for r in inventory['calls']}) == 78 and
     [r['ordinal'] for r in inventory['calls']] == list(range(78)), "unique full call sequence")
need(Counter(r['group'] for r in inventory['calls']) ==
     Counter({'standard':51, 'repeat':13, 'abi':12, 'adjacency':2}), "separate four counts")
need(Counter(r['layout'] for r in inventory['calls'] if r['group']=='abi') ==
     Counter({'extent':3, 'null':3, 'overflow':3, 'alias':3}), "four ABI classes")

workflow_raw = (ROOT / 'hepta-gaussian-prior-native-r3.yml').read_bytes()
workflow = yaml.safe_load(workflow_raw)
protocol = read_json(NEW / 'NATIVE78_PROTOCOL_R3.json')
job = workflow['jobs']['qualification']
need(workflow['on'] == {'push':{'branches':['main'],'paths':[protocol['workflow'],protocol['capsule']+'/**']}}, "exact new push scope")
need(workflow['permissions'] == {'contents':'read','actions':'read'}, "only explicit transport read permission")
need(workflow['concurrency']['cancel-in-progress'] is False and job['timeout-minutes']==20, "original whole job upper limit")
need(job['env']['QUALIFICATION_PHASE']=='native' and job['env']['CAPSULE_REL']==protocol['capsule'] and
     job['env']['CAPSULE_SHA256']==pin((NEW/'CONTROL_MANIFEST_R1.json').read_bytes())['sha256'], "workflow and manifest binding")
steps={s['id']:s for s in job['steps'] if 'id' in s}
d=steps['reference_input']
need(d['uses']=='actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093' and
     d['with']['run-id']==53295324661 and d['with']['name']==transport['original_artifact_name'] and
     d['with']['repository']==protocol['repository'] and set(d['with'])=={'repository','run-id','name','path','github-token'}, "single original artifact transport")
need(steps['native']['timeout-minutes']==11 and steps['prepare']['timeout-minutes']==2,
     "bounds sufficient for unchanged 590s controller and 90s preparation")
need(steps['prepare']['run'].count('sys.argv[1]')==1 and
     '-1-input"' in steps['prepare']['run'], "exact input argv binding")
for step in job['steps']:
    if 'run' in step:
        p = subprocess.run(['bash','-n'],input=step['run'].encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        need(p.returncode==0 and p.stdout==p.stderr==b'', 'shell syntax only '+step['name'])
need(job['if']=="github.run_attempt == 1 && contains(github.event.head_commit.message, '[PRIOR-NATIVE-R3-ONCE]')", "one independent reviewed trigger")
need('REFERENCE_TRANSPORT_OUTCOME' in job['steps'][-1]['env'] and
     'test "$REFERENCE_TRANSPORT_OUTCOME" = success' in job['steps'][-1]['run'], "transport failure cannot pass job")
need(protocol['resources']==read_json(OLD/'CONTROL_PLAN_R1.json')['resources'], "original resource gates unchanged")

diffs=[]
for n in changed:
    diffs.extend(difflib.unified_diff((OLD/n).read_text().splitlines(True),(NEW/n).read_text().splitlines(True),fromfile='reference_R2/'+n,tofile='native_R3/'+n))
diffs.extend(difflib.unified_diff((OLD/'hepta-gaussian-prior-reference-r2.yml').read_text().splitlines(True),workflow_raw.decode().splitlines(True),fromfile='reference_R2/workflow.yml',tofile='native_R3/workflow.yml'))
patch=''.join(diffs).encode();(ROOT/'REFERENCE_R2_TO_NATIVE_R3.patch').write_bytes(patch)
reader_patch=''.join(difflib.unified_diff(old_reader.splitlines(True),new_reader.splitlines(True),fromfile='reference_R2/source/review_saved.py',tofile='native_R3/source/review_saved.py')).encode()
(ROOT/'SAVED_READER_NO_RECOMPUTE_R3.patch').write_bytes(reader_patch)
report={'schema':'hepta.gaussian-prior-native78.static-reconciliation.r3','status':'passed_static_only',
        'checks':CHECKS,'new_reference_compiler_VM_native_calls':0,'candidate_imports':0,
        'original_reference_zip':pin(raw),'control_manifest':pin((NEW/'CONTROL_MANIFEST_R1.json').read_bytes()),
        'workflow':pin(workflow_raw),'source_files':len(actual),'python_sources':python_count,
        'source_payload_bytes_excluding_manifest':source_bytes,'changed_original_paths':changed,
        'added_paths':sorted(actual-old_paths),'unchanged_original_paths':sorted(old_paths-set(changed)),
        'functions':function_records,'reader_all_original_acceptance_conditions_unchanged':True,
        'reader_removed_oracle_imports':1,'reader_removed_oracle_check_per_original_positive':13,
        'original_transport_members_checked':406,'reference_original_inner_members':167,
        'reference_original_expanded_bytes':15401880,'actual_native_call_inventory':dict(Counter(r['group'] for r in inventory['calls'])),
        'whole_control_delta':pin(patch),'reader_delta':pin(reader_patch),
        'scope':'source equality, AST, data pin, YAML and bash -n only; no runtime guard or controller execution'}
(ROOT/'STATIC_RECONCILIATION_R3.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:report[k] for k in ['status','checks','source_files','python_sources','control_manifest','workflow','whole_control_delta']},sort_keys=True))
