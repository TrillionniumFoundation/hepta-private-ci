from pathlib import Path
import ast
import difflib
import hashlib
import json

base=Path('/workspace/library-files/hepta_private_ci_29c21622_work/root_iterative_J_data_execution_v1')
old=(base/'OBSERVE_CURRENT_ENVIRONMENT.py').read_text()
source=old.replace("OUTPUT = ROOT / 'preflight_current_environment_v1'", "OUTPUT = ROOT / 'preflight_current_environment_v2'")
source=source.replace('WORK, CLOSE, TOTAL = 420, 60, 480', 'WORK, CLOSE, TOTAL = 1260, 60, 1320')
source=source.replace('resource.setrlimit(resource.RLIMIT_CPU, (240, 300))', 'resource.setrlimit(resource.RLIMIT_CPU, (600, 660))')
source=source.replace('before = environment = numeric = resources = after = None', '''before = environment = numeric = resources = after = None
    profile = {'source': 'original serial full-byte inventory with timing-only wrapper',
               'file_calls_started': 0, 'file_calls_finished': 0, 'bytes_read': 0,
               'file_wall_seconds': 0.0, 'slow_files': [], 'latest_file': None,
               'phases': [], 'original_inventory_order_and_checks_unchanged': True}
    env_module = original_whole = None

    def measured(label, fn):
        t = time.monotonic(); u = resource.getrusage(resource.RUSAGE_SELF)
        returned = False
        try:
            v = fn(); returned = True; return v
        finally:
            end = resource.getrusage(resource.RUSAGE_SELF)
            profile['phases'].append({'label': label, 'returned': returned,
                'wall_seconds': time.monotonic()-t,
                'user_cpu_seconds': end.ru_utime-u.ru_utime,
                'system_cpu_seconds': end.ru_stime-u.ru_stime})

    def measured_whole(*args, **kwargs):
        # The exact original whole() performs every byte read and identity
        # check. This wrapper changes neither arguments, return nor exceptions.
        t = time.monotonic(); profile['file_calls_started'] += 1
        profile['latest_file'] = str(args[0]) if args else str(kwargs.get('value'))
        complete = False; result = None
        try:
            result = original_whole(*args, **kwargs)
            complete = True; profile['file_calls_finished'] += 1
            if type(result) is dict: profile['bytes_read'] += result['bytes']
            return result
        finally:
            duration = time.monotonic()-t
            profile['file_wall_seconds'] += duration
            if duration >= 1.0 and len(profile['slow_files']) < 64:
                profile['slow_files'].append({'path': profile['latest_file'],
                    'wall_seconds': duration, 'returned': complete})
            if complete and profile['file_calls_finished'] % 2048 == 0:
                print(json.dumps({'schema':'root.environment-inventory.progress.v1',
                    'completed_files':profile['file_calls_finished'],
                    'bytes_read':profile['bytes_read'],
                    'elapsed_seconds':time.monotonic()-began},sort_keys=True),flush=True)''')
needle="""        torch, np, environment = sw_environment.cached_environment(
            binding['provider_root'], binding['replay_provider_root'], binding['preparation'], retain=retain, check=check)
        sw_environment.cached_environment(binding['provider_root'], binding['replay_provider_root'],
                                         binding['preparation'], retain=retain, check=check, before=environment)"""
replacement="""        # Source configure has admitted the provider files. Reopen the complete
        # controls used by the timing wrapper before importing them.
        controls = Path(binding['provider_root']) / 'controls'
        provider_manifest = json.loads((controls.parent / 'SOURCE_MANIFEST.json').read_bytes())
        for name in ('desktop_io', 'desktop_contract', 'desktop_normal', 'desktop_admission', 'desktop_environment'):
            if pin((controls / (name+'.py')).read_bytes()) != provider_manifest['files']['controls/'+name+'.py']:
                raise ValueError('Original whole-file metadata controls for timing')
        sys.path.insert(0, str(controls))
        import desktop_environment as env_module
        import desktop_io as original_io
        if Path(env_module.__file__).resolve() != controls/'desktop_environment.py' or env_module.whole is not original_io.whole:
            raise ValueError('The timing wrapper calls the actual original whole-file reader')
        original_whole = env_module.whole
        env_module.whole = measured_whole
        torch, np, environment = measured('complete_environment_before_and_numeric_import', lambda:
            sw_environment.cached_environment(binding['provider_root'], binding['replay_provider_root'],
                binding['preparation'], retain=retain, check=check))
        measured('complete_environment_after', lambda:
            sw_environment.cached_environment(binding['provider_root'], binding['replay_provider_root'],
                binding['preparation'], retain=retain, check=check, before=environment))
        env_module.whole = original_whole"""
assert source.count(needle)==1
source=source.replace(needle,replacement)
source=source.replace("    closing()\n    result =", "    if env_module is not None and original_whole is not None:\n        env_module.whole = original_whole\n    closing()\n    result =")
source=source.replace("'schema': 'root.iterative-J.current-environment-observation.v1'", "'schema': 'root.iterative-J.current-environment-observation.v2'")
source=source.replace("'resources': resources, 'numeric_environment': numeric, 'combined_environment': environment,", "'resources': resources, 'numeric_environment': numeric, 'combined_environment': environment,\n              'inventory_timing_profile': profile,\n              'resource_limits': {'work_seconds':WORK,'close_seconds':CLOSE,'absolute_seconds':TOTAL,'cpu_seconds':[600,660]},")
compile(ast.parse(source),'observer-r2','exec',dont_inherit=True)
with (base/'OBSERVE_CURRENT_ENVIRONMENT_R2.py').open('x') as f:f.write(source)
with (base/'OBSERVER_R1_TO_R2.patch').open('x') as f:f.write(''.join(difflib.unified_diff(old.splitlines(True),source.splitlines(True),fromfile='v1',tofile='v2')))
r=json.loads((base/'ENVIRONMENT_NORMAL_REQUEST.json').read_text())
r['args'][4]=source;r['timeout_seconds']=1380
r['idempotency_key']='ndu-shared-W-iterative-J-29c21622-data-v1-current-environment-profiled-v2'
with (base/'ENVIRONMENT_R2_NORMAL_REQUEST.json').open('x') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
review={'schema':'root.iterative-J.observer-r2-source-review.v1','source_sha256':hashlib.sha256(source.encode()).hexdigest(),
 'source_bytes':len(source.encode()),'reason':'v1 ended at 420 seconds during original complete environment os.read',
 'serial_inventory_checks_and_bytes_unchanged':True,'original_whole_called_once_per_original_call':True,
 'metadata_only':True,'model_native_target_candidate_calls':0,'work_seconds_old_new':[420,1260],
 'CPU_soft_hard_old_new':[[240,300],[600,660]],'closing_seconds_unchanged':60,
 'scientific_iteration_caps_unchanged':True,'actual_outcome':None}
with (base/'ROOT_OBSERVER_R2_REVIEW.json').open('x') as f:json.dump(review,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(review))
