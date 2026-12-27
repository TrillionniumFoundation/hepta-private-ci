"""Construct a new release from pinned original source; no candidate execution."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
BASE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_colab_prospective_allocation_v1/source_metadata')
OUT = Path(__file__).resolve().parent/'adapter_overlay'
sha=lambda b:hashlib.sha256(b).hexdigest()
changes=[]
def read(name):
    p=BASE/(name+'.original')
    if not p.exists():p=BASE.parent.parent/'runtime_hia_colab_encoder_execution_v1/source_metadata'/(name+'.original')
    return p.read_text()
def replace(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a),n)
    return s.replace(a,b)
def save(name,s):
    ast.parse(s,filename=name)
    old=read(name)
    (OUT/name).write_text(s)
    (OUT/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='original/'+name,tofile='new/'+name)))
    changes.append({'name':name,'old_sha256':sha(old.encode()),'new_sha256':sha(s.encode())})

s=read('resource_profiles.py')
s=replace(s,'    if declaration.get("schema") == PRIVATE_OWNED_ENCODER_SCHEMA:',"    if declaration.get('schema') == 'hepta-colab-private-inputs-owned-gpu-v1':\n        import colab_private_owned_gpu as gpu\n        gpu.validate_bound_profile(profile, declaration)\n    elif declaration.get('schema') == PRIVATE_OWNED_ENCODER_SCHEMA:")
save('resource_profiles.py',s)
s=read('account_launcher.py')
a="        if (not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', task_id)\n                or args.provision_key != 'hc-' + hashlib.sha256(task_id.encode()).hexdigest()[:40]):\n            raise ScopedProfileError('PRIVATE_INPUT_PROVISION_TASK_MISMATCH')"
b="        if context.get('schema') == 'hepta-colab-private-inputs-owned-gpu-v1':\n            import colab_private_owned_gpu as gpu\n            gpu.validate_launcher_context(context, args.provision_key)\n        elif (not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', task_id)\n                or args.provision_key != 'hc-' + hashlib.sha256(task_id.encode()).hexdigest()[:40]):\n            raise ScopedProfileError('PRIVATE_INPUT_PROVISION_TASK_MISMATCH')"
s=replace(s,a,b);save('account_launcher.py',s)
s=read('hepta_colab.py')
s=replace(s,'import colab_private_owned_encoder as private_owned','import colab_private_owned_encoder as private_owned\nimport colab_private_owned_gpu as private_gpu')
s=replace(s,'    if schema == private_owned.SCHEMA:\n        return private_owned','    if schema == private_owned.SCHEMA:\n        return private_owned\n    if schema == private_gpu.SCHEMA:\n        return private_gpu')
s=replace(s,"task_wall = private_owned.TASK_WALL_SECONDS if protocol is private_owned else protocol.PROCESS_PROFILE['wall_seconds']","task_wall = protocol.TASK_WALL_SECONDS if protocol in (private_owned, private_gpu) else protocol.PROCESS_PROFILE['wall_seconds']")
s=replace(s,'            if protocol is private_owned:','            if protocol in (private_owned, private_gpu):')
s=replace(s,'                    if private is private_owned:','                    if private in (private_owned, private_gpu):')
s=replace(s,"for name, cap in zip(private.PREPARATION_ARTIFACTS, (1 << 20, 4 << 20)):","for name, cap in zip(private.PREPARATION_ARTIFACTS,\n                                (4 << 20, 1 << 20) if private is private_gpu else (1 << 20, 4 << 20)):")
s=replace(s,"                payload['phase_capture'] = job['private_input'].get('phase_capture')","                payload['phase_capture'] = job['private_input'].get('phase_capture')\n                if protocol is private_gpu:\n                    payload.update(private_gpu.payload_fields(self.profile, payload['private_inputs']))")
s=replace(s,'            self.ledger.reconcile(job_id, receipt, manifest)',"            if job.get('private_input') and job['private_input']['contract'].get('schema') == private_gpu.SCHEMA:\n                if receipt.get('resource_contract') != private_gpu.GPU_RESOURCE_CONTRACT:\n                    raise IntegrityError('GPU_RECEIPT_EXPLICIT_RESOURCE_CONTRACT')\n                if manifest is not None and manifest.get('resource_contract') != private_gpu.GPU_RESOURCE_CONTRACT:\n                    raise IntegrityError('GPU_MANIFEST_EXPLICIT_RESOURCE_CONTRACT')\n            self.ledger.reconcile(job_id, receipt, manifest)")
save('hepta_colab.py',s)
adapter_sha=sha(s.encode())

s=read('remote_runner.py')
gpu_schema='hepta-colab-private-inputs-owned-gpu-v1'
old_schema='hepta-colab-private-inputs-owned-encoder-v1'
old_name='private-owned-encoder-cpu1560-as16g-art96m-v1'
gpu_name='private-owned-t4-encoder-1560-assets2g-results128m-v1'
s=replace(s,'"88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c"',repr(adapter_sha))
pin=sha((OUT/'colab_private_owned_gpu.py').read_bytes())
s=replace(s,'    protocols = {','    protocols = {\n        '+repr(gpu_schema)+': '+repr(pin)+',')
needle='    if (isinstance(payload.get("private_inputs"), dict)\n            and payload["private_inputs"].get("schema") == "'+old_schema+'"):'
s=replace(s,needle,'    if (isinstance(payload.get("private_inputs"), dict)\n            and payload["private_inputs"].get("schema") == '+repr(gpu_schema)+'):\n        return gpu_payload_resources(payload)\n'+needle)
s=replace(s,"resource_contract['name'] != '"+old_name+"'","resource_contract['name'] not in ("+repr(old_name)+','+repr(gpu_name)+")")
s=replace(s,'resource_contract["name"] == "'+old_name+'"','resource_contract["name"] in ('+repr(old_name)+','+repr(gpu_name)+')')
s=replace(s,'_HEPTA_PAYLOAD["private_inputs"].get("schema") == "'+old_schema+'"','_HEPTA_PAYLOAD["private_inputs"].get("schema") in ('+repr(old_schema)+','+repr(gpu_schema)+')')
needle='                while observe_leader() is None:\n                    if cancellation_pending():'
replacement='''                while observe_leader() is None:
                    if resource_contract['name'] == '''+repr(gpu_name)+''' and phase == 'science':
                        # A sampled leader RSS monitor, not a cgroup or aggregate guarantee.
                        with open('/proc/%d/status' % proc.pid) as status_file:
                            fields = dict(line.split(':',1) for line in status_file if ':' in line)
                        resident = fields.get('VmRSS', '0 kB').split()
                        if len(resident)!=2 or resident[1]!='kB':
                            raise RuntimeError('gpu_rss_observation_format')
                        rss = int(resident[0])*1024
                        item['max_observed_leader_rss_bytes'] = max(item.get('max_observed_leader_rss_bytes',0),rss)
                        if rss > 8 << 30:
                            reason = 'gpu_child_rss_monitor_limit'
                            break
                    if cancellation_pending():'''
s=replace(s,needle,replacement)
save('remote_runner.py',s)
s=read('stage_registered_runner.py')
s=replace(s,'READONLY_ADAPTER_ABI = frozenset({','READONLY_ADAPTER_ABI = frozenset({\n    '+repr(adapter_sha)+',  # explicit new closure, old-job readonly methods preserved')
s=replace(s,'PROFILE_SOURCE_BY_ADAPTER = {','PROFILE_SOURCE_BY_ADAPTER = {\n    '+repr(adapter_sha)+': '+repr(sha((OUT/'resource_profiles.py').read_bytes()))+',')
old_launcher='6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b'
new_launcher=sha((OUT/'account_launcher.py').read_bytes())
a='    for name, expected in COMMON_SOURCE_PINS.items():\n        need(control["files"].get(name) == original["files"].get(name) == expected,\n             "STAGE_REGISTERED_COMMON_SOURCE_UNSUPPORTED")'
b='''    # The new launcher adds only a separate GPU private-context branch.
    # Keep exact per-version source admission for both old and new closures.
    need(original['files']['hepta_colab.py'] != '''+repr(adapter_sha)+''',
         'STAGE_NEW_GPU_USE_NORMAL_RUN_STATUS')
    for name, expected in COMMON_SOURCE_PINS.items():
        if name == 'account_launcher.py':
            for retained in (control, original):
                pin = '''+repr(new_launcher)+''' if retained['files']['hepta_colab.py'] == '''+repr(adapter_sha)+''' else '''+repr(old_launcher)+'''
                need(retained['files'].get(name) == pin, 'STAGE_EXACT_VERSIONED_LAUNCHER')
        else:
            need(control['files'].get(name) == original['files'].get(name) == expected,
                 'STAGE_REGISTERED_COMMON_SOURCE_UNSUPPORTED')'''
s=replace(s,a,b)
save('stage_registered_runner.py',s)
(OUT/'EXACT_SOURCE_DIFFS.json').write_text(json.dumps({'changes':changes,'candidate_imported':False},sort_keys=True,indent=2)+'\n')
print(json.dumps({'changed_modules':len(changes),'new_protocol_sha256':pin,'all_AST':True,'candidate_imported':False}))
