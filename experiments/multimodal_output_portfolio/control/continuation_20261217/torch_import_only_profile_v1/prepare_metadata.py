"""Metadata only. Never import or execute profile_import.py."""
from pathlib import Path
import hashlib
import json

BASE = Path(__file__).resolve().parent
SOURCE = (BASE/'profile_import.py').read_bytes()
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
TASK_BASE = '/home/qian-qi/HeptaRuntimeTasks'
UNIT = 'hepta-torch-import-only-profile-v1.service'
UNSET = ['ATEN_CPU_CAPABILITY','DNNL_DEFAULT_FPMATH_MODE','MKL_CBWR',
         'MKL_DEBUG_CPU_TYPE','MKL_NUM_THREADS','OMP_NUM_THREADS',
         'ONEDNN_DEFAULT_FPMATH_MODE','OPENBLAS_NUM_THREADS','LD_LIBRARY_PATH',
         'LD_PRELOAD','PYTHONPATH','PYTHONHOME']
PROPERTIES = ['Restart=no','MemoryAccounting=yes','CPUAccounting=yes',
              'MemoryMax=1073741824','MemorySwapMax=0','CPUQuota=100%',
              'CPUQuotaPeriodSec=100ms','CPUAffinity=0','Nice=15',
              'LimitCPU=10:11','LimitNOFILE=128','LimitCORE=0',
              'RuntimeMaxSec=20s','TimeoutStartSec=2s','TimeoutStopSec=1s',
              'KillMode=control-group','KillSignal=SIGKILL','SendSIGKILL=yes',
              'NoNewPrivileges=yes']


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_blob':hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
    (BASE/name).write_bytes(raw)
    return identity(raw)


args = ['--user','--no-ask-password','--unit='+UNIT,'--wait','--pipe','--collect',
        '--service-type=exec','--description=hepta-torch-import-only:'+identity(SOURCE)['sha256'],
        '--working-directory='+TASK_BASE]
args += ['--property='+p for p in PROPERTIES]
args += ['--property=UnsetEnvironment='+' '.join(UNSET),'--setenv=TMPDIR=/tmp',
         '--setenv=PATH='+str(Path(PYTHON).parent)+':/usr/bin:/bin',
         '--setenv=PYTHONNOUSERSITE=1','--setenv=PYTHONDONTWRITEBYTECODE=1',
         PYTHON,'-I','-B','-u','-c',SOURCE.decode()]
process = {'host':'desktop','executable':'/usr/bin/systemd-run','args':args,
           'cwd':TASK_BASE,'idempotency_key':'ndu-torch-import-only-profile-v1',
           'timeout_seconds':25,'memory_max_bytes':134217728,
           'cpu_quota_percent':100,'nice':15}
process_pin = save('PROCESS.json',process)
save('BUDGET.json',{
    'schema':'hepta.torch-import-only.profile.resource-contract.v1',
    'state':'PREPARED_NOT_EXECUTED','source':identity(SOURCE),'process':process_pin,
    'new_diagnostic_identity':True,'one_ROOT_start_only':True,
    'original_c1b8_or_actual_T_started_retried_modified':False,
    'python':{'path':PYTHON,'bytes':8014048,
        'sha256':'665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a',
        'version':[3,12,3],'flags':['-I','-B','-u'],'no_site':False},
    'systemd_run':{'path':'/usr/bin/systemd-run','bytes':68392,
        'sha256':'de28cc5757d3789efa5f6fed5659893410469f68b42175d4531f5b34d3a09e16'},
    'expected_Torch_version':'2.14.1+cpu',
    'unit':{'name':UNIT,'properties':PROPERTIES,'memory_bytes':1073741824,
        'swap_bytes':0,'CPU_quota_percent':100,'affinity':[0],'nice':15,
        'CPU_soft_hard_seconds':[10,11],'AS_inherited_required':[-1,-1],
        'AS_set_or_raised':False,'whole_service_runtime_seconds':20,
        'actual_limits_checked_before_and_after_import':True,
        'whole_age_from_proc_birth_checked':True,'hard_wall_owner':'systemd RuntimeMaxSec'},
    'outer_H':{'timeout_seconds':25,'memory_max_bytes':134217728,
        'CPU_quota_percent':100,'nice':15,'separate_client_cgroup':True,
        'aggregate_memory_not_claimed_1GiB':True},
    'sampling':{'api':'faulthandler.register(SIGALRM,all_threads=False,chain=True)',
        'one_shot_seconds':5,'timer_arms_cap':3,'repeat_interval':0,
        'rearm_only_from_Python_callback':True,'rearm_only_before_process_age':14.5,
        'absolute_5_10_15_captures_not_guaranteed':True,
        'receiving_thread_not_claimed_main':True,'source_watchdog_threads_or_processes':0},
    'output':{'phase_bytes_cap':16384,'single_phase_bytes_cap':4096,
        'phase_count_cap':12,'native_snapshots_cap':3,'native_frames_each_cap':100,
        'native_string_characters_cap':500,'conservative_structural_bytes_bound':4194304,
        'structural_bound_is_not_OS_pipe_limit':True,'24KiB_cap_not_claimed':True,
        'ordinary_package_stdout_stderr_dev_null':True,
        'credentials_environment_argv_or_locals_printed':False,
        'arbitrary_exception_message_printed':False},
    'environment':{'HOME_home_CODEX_HOME_reassigned':False,'AS_replaced':False,
        'original_unset_list':UNSET,'TMPDIR':'/tmp','source_new_files':0,
        'third_party_import_side_effects_not_claimed_absent':True},
    'calls':{'import_torch':1,'model_weight_candidate_dataset_reads':0,
        'tensor_policy_head_advance_optimizer_or_science':0,'source_child_processes':0},
    'acceptance':['ROOT normal exit 0','whole stdout reception',
        'BEFORE_IMPORT_TORCH resource admission','TORCH_IMPORT_RETURNED original version',
        'COMPLETE_IMPORT_ONLY_DIAGNOSIS same resource domain'],
    'success_cannot_identify_original_c1b8_cause':True,
    'source_AST_compile_import_execution_during_preparation':False,
    'H_calls_during_preparation':0,'Git_ref_calls_during_preparation':0})
print(json.dumps({'metadata_only':True,'source':identity(SOURCE),'process':process_pin},sort_keys=True))
