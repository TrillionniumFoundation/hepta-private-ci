"""Read-only original execution receipts; no scientific module or payload import."""
from bounded_io import need, unique, pin


def unwrap(value):
    if type(value) is dict and value.get('status')=='fulfilled':value=value['value']
    need(type(value) is dict and value.get('isError') is not True,'successful original tool envelope')
    if 'content' not in value:return value
    texts=[x['text'] for x in value['content'] if x.get('type')=='text']
    need(len(texts)==1,'one original JSON tool object')
    return unique(texts[0].encode())


def durable_receipt(status,logs,job):
    status,logs=unwrap(status),unwrap(logs)
    need(status['job_id']==logs['job_id']==job and status['state']=='succeeded' and
        status['exit_code']==0 and status['output_complete'] is True and
        status['output_durable'] is True and status['terminal_publication_confirmed'] is True and
        status['timed_out'] is False and status['cancelled'] is False,'original durable successful identity')
    sizes={}
    for name in ('stdout','stderr'):
        row=logs[name]; raw=bytes.fromhex(row['bytes_hex'])
        need(row['offset']==0 and row['eof'] is True and row['size']==row['next_offset']==len(raw) and
            status['log_bytes'][name]==dict(seen=len(raw),stored=len(raw)) and
            status['log_synced'][name] is True and status['log_truncated'][name] is False and
            status['log_errors'][name] is None,'entire original log channel and synchronization')
        sizes[name]=pin(raw)
    return dict(job_id=job,state='succeeded',exit_code=0,logs=sizes,
        original_terminal_and_full_logs_verified=True)


def verify(controls,read):
    results={}
    for kind,contract in controls['executions'].items():
        if 'combined' in contract:
            records=unique(read(contract['combined']))
            need(type(records) is list and len(records)==2,'two original combined terminal records')
            status,logs=records
        else:
            status=unique(read(contract['status']));logs=unique(read(contract['logs']))
        results[kind]=durable_receipt(status,logs,contract['job_id'])
    need(set(results)=={'filter','reward_export','parent_producer'},'all three independent predecessor identities')
    producer=unique(read(controls['producer_result']))
    need(producer['complete'] is True and producer['worlds']==177 and
        producer['counts']['states']==76984 and producer['counts']['parent_Q_words_equal']==461904 and
        producer['counts']['parent_actions_equal']==76984 and producer['parent_head_calls']==76984 and
        producer['original_producer']['full_Q_and_sigmoid_AST_preserved'] is True,
        'complete previously successful exact original parent producer')
    return dict(complete=True,executions=results,producer_result=controls['producer_result'],
        producer_source_bindings=dict(metadata_inputs=producer['metadata_inputs'],
            source_files=producer['source_files'],parent_body=producer['parent_body']),
        historical_unknown147_reused=False,metadata_identity_unknown_not_replayed=True)
