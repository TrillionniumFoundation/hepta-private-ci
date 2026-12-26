"""Freeze a new local execution of the original fixed-prime diagnostic."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
OLD=ROOT/'hia_rank4_modular_reproposal_v74/frozen/source_bundle_contents'
INPUT=ROOT/'hia_pocket4_rank4_guard_source_v70/inputs'
KEY='wsp601614-pocket4-rank4-mod65521-workspace-v75'
q=json.loads((OLD/'PROTOCOL_FROZEN.json').read_text())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,o):p.write_text(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
for dirname in ('frozen','inputs'):
    (HERE/dirname).mkdir(exist_ok=False)
(HERE/'frozen/source').mkdir()
input_index=[]
for role,r in q['inputs'].items():
    p=INPUT/r['name'];b=p.read_bytes()
    assert pin(b)=={k:r[k] for k in ('bytes','sha256')}
    assert p.is_file() and not p.is_symlink()
    (HERE/'inputs'/r['name']).write_bytes(b)
    input_index.append({'role':role,'original':str(p),'name':r['name'],**pin(b)})
changes=[]
for name,r in q['sources'].items():
    b=(OLD/r['name']).read_bytes();assert pin(b)=={k:r[k] for k in ('bytes','sha256')}
    if name=='modular_cloud_binding.py':
        original=b.decode();needle="KEY = '"+q['key']+"'"
        assert original.count(needle)==1
        changed=original.replace(needle,"KEY = '"+KEY+"'")
        before=[ast.dump(n) for n in ast.parse(original).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
        after=[ast.dump(n) for n in ast.parse(changed).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
        assert before==after
        b=changed.encode()
        (HERE/'BINDING_KEY_ONLY.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),changed.splitlines(True),fromfile='frozen_v74/modular_cloud_binding.py',tofile='local_v75/modular_cloud_binding.py')))
        changes.append({'name':name,'only_change':'KEY constant','functions_AST_identical':True,'old':{k:r[k] for k in ('bytes','sha256')},'new':pin(b)})
    (HERE/'frozen'/r['name']).write_bytes(b)
    q['sources'][name].update(pin(b))
q['historical_cloud_protocol']={'path':str(OLD/'PROTOCOL_FROZEN.json'),**pin((OLD/'PROTOCOL_FROZEN.json').read_bytes())}
q['key']=KEY
q['state']='FROZEN_LOCAL_SOURCE_NO_EXECUTION_YET'
q['historical_route_metadata']=q.pop('normal_route_metadata')
q['runtime_binding'].update(actual_cloud_image_observed_before_and_after=False,
                          actual_workspace_image_observed_before_and_after=True,
                          execution_context='current ChatGPT workspace; not HeptaRuntime cloud qualification')
q['execution_profile']['name']='workspace-cpu-process-60-v1'
q['execution_profile']['scope']='one local diagnostic process; no cgroup quota claimed'
q['local_execution']={'controller_wall_seconds':65,'controller_kill_grace_seconds':2,
    'signal_alarm_seconds':60,'single_scientific_execution':True,
    'production_mutations':0,'old_runtime_ledgers_changed':False,
    'earlier_cloud_allocation_or_science_outcomes_not_reclassified':True,
    'full_input_admit_and_recheck_retained':True,'new_environment_only_not_new_scientific_method':True}
put(HERE/'frozen/PROTOCOL_FROZEN.json',q)
exe=Path(sys.executable).resolve()
freeze={'schema':'pocket4-fixed-modulus-local-source-freeze-v75','key':KEY,
    'source_changes':changes,'input_files':input_index,
    'python_executable':{'path':str(exe),**pin(exe.read_bytes())},
    'protocol':pin((HERE/'frozen/PROTOCOL_FROZEN.json').read_bytes()),
    'wrapper':pin((HERE/'local_entry.py').read_bytes()),
    'original_scientific_functions_unchanged':True,'numerical_executions':0,
    'source_files':[{'name':r['name'],**pin((HERE/'frozen'/r['name']).read_bytes())} for r in q['sources'].values()]}
put(HERE/'SOURCE_FREEZE.json',freeze)
print(json.dumps({'key':KEY,'input_files':len(input_index),'total_input_bytes':sum(r['bytes'] for r in input_index),'wrapper':freeze['wrapper'],'protocol':freeze['protocol']}))
