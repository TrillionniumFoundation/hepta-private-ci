"""Frozen carrier text/JSON/hash/argv inspection; never launches a child."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
checks=[]
def need(label,value):
    checks.append({'label':label,'passed':bool(value)})
    if not value:
        raise ValueError(label)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

raw={n:(HERE/n).read_bytes() for n in ['LAUNCHER.txt','RUN.json','PROCESS.json','CONTRACT.md','BUDGET.json','SOURCE_final.txt','INPUT_final.json']}
pins={'LAUNCHER.txt':'9e2db537e39d1b316dfd6641a58b9093ef7066de','RUN.json':'51253b5b6e0a2a05f1e1d078649b6545fba62cc4','PROCESS.json':'076a357a2fe2041d06619972ebd6f497087ad009','CONTRACT.md':'71aba581da5b1c1bd406df9f87aa165958822390','BUDGET.json':'25ee7db45071edbe578ff0ea70db3a3be46bafd5'}
for n,pin in pins.items():
    need(n+'_identity',git(raw[n])==pin)
run=json.loads(raw['RUN.json'])
proc=json.loads(raw['PROCESS.json'])
budget=json.loads(raw['BUDGET.json'])
inp=json.loads(raw['INPUT_final.json'])
s=raw['LAUNCHER.txt'].decode()
need('full_launcher_size_lines',len(raw['LAUNCHER.txt'])==15430 and raw['LAUNCHER.txt'].count(b'\n')==331)
need('launcher_sha_run',sha(raw['LAUNCHER.txt'])==run['launcher_sha256'])
for field,name in [('source','SOURCE_final.txt'),('input','INPUT_final.json'),('launcher_source','LAUNCHER.txt'),('run','RUN.json')]:
    need(field+'_process_sha',proc[field]['sha256']==sha(raw[name]))
    need(field+'_process_bytes',proc[field]['bytes']==len(raw[name]))
    need(field+'_process_git',proc[field]['git_blob']==git(raw[name]))
need('source_run_identity',run['source']==proc['source']==budget['source'])
need('input_run_identity',run['input']==proc['input']==budget['input'])
need('budget_launcher_identity',budget['launcher']==proc['launcher_source'])
need('budget_run_identity',budget['run']==proc['run'])
py=inp['python']
flags=['-I','-S','-B','-u']
child=[py,*flags,run['source']['path'],run['source']['sha256'],run['input']['path'],run['input']['sha256'],run['data_root'],run['child_out']]
parent=[py,*flags,proc['launcher_source']['path'],proc['launcher_source']['sha256'],proc['run']['path'],proc['run']['sha256'],'one-child']
need('child_argv_exact',child==run['child_argv']==proc['actual_child_python_argv_required'])
need('parent_argv_exact',parent==proc['actual_parent_python_argv_required'])
need('shell_exec_only',proc['arguments']['cmd'].split()==['exec',*parent])
need('sys_argv_lengths',len(child[5:])==6 and len(parent[5:])==5)
need('process_workdir',proc['arguments']['workdir']==run['cwd'])
need('process_no_login',proc['arguments']['login'] is False)
need('distinct_output_namespaces',len({run['data_root'],run['child_out'],run['parent_out']})==3)
need('single_popen',s.count('subprocess.Popen(')==1)
need('no_run_retry_calls','subprocess.run(' not in s and 'subprocess.call(' not in s)
need('no_scientific_module_import','exec(compile(' not in s and 'importlib' not in s)
need('direct_session_flags','start_new_session=True, shell=False' in s and 'close_fds=True' in s)
need('no_stdin_input','stdin=subprocess.DEVNULL' in s)
need('cleanup_uses_original_deadline',"first = report.get('termination_started_monotonic')" in s and 'first+TERM_GRACE+KILL_GRACE-time.monotonic()' in s)
need('parent_alarm_200','CHILD_SECONDS, TERM_GRACE, KILL_GRACE, PARENT_SECONDS = 180, 2, 3, 200' in s)
need('parent_AS_not_group',run['resources']['parent_AS_soft_hard']==[128<<20,256<<20] and run['resources']['combined_AS_or_RSS_limit'] is None)
need('parent_CPU_soft_hard',run['resources']['parent_CPU_soft_hard']==[20,161])
need('child_CPU_soft_hard',run['resources']['child_RLIMIT_CPU']==[160,161])
need('no_cgroup',proc['cgroup_hard_limit_claim'] is False and run['resources']['cgroup_limits'] is False)
need('one_parent_one_child',run['scientific_processes']=={'children_created_by_science':0,'direct_science_children':1,'launcher_parents':1})
need('six_parent_files',len(budget['parent_output_caps'])==budget['normal_parent_output_files']==6)
need('parent_cap_sum',sum(budget['parent_output_caps'].values())==budget['parent_cap_sum']==1179648)
need('science_caps_exact',budget['source_output_caps']==inp['output_caps'])
need('science_twenty',budget['normal_source_output_files']==20)
need('two_namespace_cap',budget['parent_total_cap']+budget['source_hard_total_cap']==budget['combined_namespace_total_cap']==6<<20)
need('partial_logs_not_complete',"report['logs_complete'] = all(eof.values()) and report['log_overflow'] is None" in s)
need('child_argv_receipt_exact',"receipt['argv'] == argv[5:]" in s)
need('child_all_present_hashes',"'child full identity'" in s and "'all actual child files'" in s)
need('unknown_exit0_boundary',proc['publication']['UNKNOWN_exit0_does_not_mean_all_LPs_closed'] is True)
need('manifest_terminal_boundary',proc['publication']['accept_transport_requires_normal_terminal_and_both_manifests'] is True)
report={'schema':'cached-breakpoint-v2-carrier-static-v1','scope':'source text, fixed JSON and exact arithmetic only; no launcher/science execution','count':len(checks),'all_passed':all(x['passed'] for x in checks),'checks':checks}
(HERE/'CARRIER_CHECKS.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['count','all_passed']}))
