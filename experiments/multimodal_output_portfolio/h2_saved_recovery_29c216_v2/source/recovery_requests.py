"""Pure metadata only. No dispatch, retry, provider switch or job call."""
import h2_saved_io as io
import recovery_contract as R


def normal_request(source_sha,binding_path,binding_sha,stage,*,task=None,
                   completions_path=None,completions_sha=None):
    io.require(stage in R.RESOURCE,'one fixed new consumer kind')
    if stage=='join':
        io.require(task is None and type(completions_path) is str and type(completions_sha) is str,
            'one complete hybrid binding, never assumed future success')
        ident='join'
    else:
        io.require(task in R.FRESH_IDS and task.startswith(stage+'_')
            and completions_path is None and completions_sha is None,'fixed new consumer task')
        ident=task
    args=['-I','-B','-u',R.SOURCE_ROOT+'/source/recovery_runner.py',
        '--root',R.SOURCE_ROOT,'--source-sha',source_sha,'--binding',str(binding_path),'--binding-sha',binding_sha,
        '--stage',stage,'--output',R.OUTPUT_ROOT+'/'+ident,'--plan',R.PLAN_PATH,'--plan-sha',R.PLAN_PIN['sha256']]
    if task is not None:args+=['--task',task]
    if stage=='join':args+=['--completions',completions_path,'--completions-sha',completions_sha]
    limits=R.RESOURCE[stage]
    return {'host':'rog','cwd':R.ROOT,'executable':'/usr/bin/python3.14','args':args,
        'timeout_seconds':limits['work_wall']+limits['close_wall']+60,
        'memory_max_bytes':limits['as_bytes'],'cpu_quota_percent':100,'nice':15,
        'idempotency_key':'ndu-h2-saved-recovery-'+ident+'-29c21622-v2'}
