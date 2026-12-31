"""Fixed six-summary, three-local-CLI experiment on already qualified exact lines."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from readonly_binding import LEDGER_ROOT,BindingError,strict_json,sha_bytes
from envelope_ledger import prepare_batch,empty
from ledger_model import Removal,message_wire,state_wire,columns_wire,canonical_json,context_wire


def timed(result,name,call):
    row={'phase':name,'completed':False}
    result.setdefault('phases',[]).append(row)
    wall,cpu=time.perf_counter(),time.process_time()
    try:
        value=call();row['completed']=True;return value
    finally:row.update(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu)


def private_write(path,data):
    if len(data)>8*1024**2:raise BindingError('private output file byte cap exceeded')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as stream:stream.write(data)
    if path.stat().st_mode&0o777!=0o600:raise BindingError('private artifact mode mismatch')
    return {'name':path.name,'bytes':len(data),'sha256':sha_bytes(data)}


def exact_compare(result,name,left,right):
    row={'name':name,'completed':False,'equal':False}
    result.setdefault('comparisons',[]).append(row)
    equal=left==right
    row.update(completed=True,equal=bool(equal))
    if not equal:raise BindingError('exact comparison failed: '+name)


def call_cli(name,initial_state,operations,out,result):
    document={'schema':'hepta.affine-ledger.cli-input.v1','initial_state':initial_state,'operations':operations}
    encoded=canonical_json(document)+b'\n'
    inp=out/(name+'_INPUT.private.json');target=out/(name+'_OUTPUT.private.json')
    row={'name':name,'process_attempted':False,'process_started':False,'terminal_received':False,'successful_call':False}
    result.setdefault('cli_calls',[]).append(row)
    row['input']=private_write(inp,encoded)
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    started=time.perf_counter();process=None
    stdout=stderr=b''
    try:
        row['process_attempted']=True
        process=subprocess.Popen([sys.executable,'-B',str(LEDGER_ROOT/'envelope_cli.py'),
            '--input',str(inp),'--output',str(target)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            preexec_fn=lambda:os.umask(0o077))
        row.update(pid=process.pid,process_started=True)
        try:stdout,stderr=process.communicate(timeout=55)
        except subprocess.TimeoutExpired:
            process.kill();stdout,stderr=process.communicate();row['timeout']=True
        row.update(terminal_received=True,exit_code=process.returncode)
        if process.returncode!=0:raise BindingError('local CLI failed: '+name)
        if stderr:raise BindingError('unexpected local CLI stderr: '+name)
        if not target.is_file() or target.stat().st_size>8*1024**2:raise BindingError('CLI output absent or too large')
        if target.stat().st_mode&0o777!=0o600:raise BindingError('CLI private output mode mismatch')
        payload=target.read_bytes()
        row['output']={'name':target.name,'bytes':len(payload),'sha256':sha_bytes(payload)}
        parsed=strict_json(payload)
        row['output_parse_completed']=True
        if parsed.get('schema')!='hepta.affine-ledger.cli-result.v1' or parsed.get('status')!='completed':
            raise BindingError('CLI output status/schema')
        if parsed.get('input_sha256')!=sha_bytes(encoded) or inp.read_bytes()!=encoded:
            raise BindingError('CLI input identity changed')
        events=parsed.get('events')
        if type(events) is not list or len(events)!=len(operations):raise BindingError('CLI event count mismatch')
        row['core_traces']=[parsed['initial_restore_trace']]
        for event in events:
            row['core_traces'].extend(event[k] for k in ('decode_trace','transition_trace') if event.get(k))
        row['event_statuses']=[event.get('status') for event in events]
        if any(status!='completed' for status in row['event_statuses']):raise BindingError('CLI transition was rejected')
        row['successful_call']=True
        return parsed
    except BaseException as exc:
        row['error']={'type':type(exc).__name__,'message':str(exc)}
        if process is not None and process.poll() is None:
            try:
                process.kill();stdout,stderr=process.communicate(timeout=10)
                row.update(terminal_received=True,exit_code=process.returncode,cleanup_kill_requested=True)
            except Exception as cleanup:
                row['terminal_unknown']=True
                row['cleanup_error']={'type':type(cleanup).__name__,'message':str(cleanup)}
        raise
    finally:
        final=resource.getrusage(resource.RUSAGE_CHILDREN)
        row.update(wall_seconds=time.perf_counter()-started,
            waited_cpu_seconds=(final.ru_utime+final.ru_stime)-(usage.ru_utime+usage.ru_stime),
            waited_process_peak_rss_kib=final.ru_maxrss)
        for key,data in [('stdout',stdout),('stderr',stderr)]:
            try:row[key]=private_write(out/(name+'_'+key.upper()+'.private.log'),data)
            except Exception as exc:row.setdefault('log_write_errors',{})[key]={'type':type(exc).__name__,'message':str(exc)}
        if row.get('log_write_errors') and row['successful_call']:
            raise BindingError('CLI log persistence failed')


def run_experiment(context,columns,shards,withdraw,out,result):
    n=len(columns[0]);m=len(columns)
    if len(shards)!=4 or not 0<=withdraw<4:raise BindingError('exactly four logical shards required')
    indices=[i for start,stop in shards for i in range(start,stop)]
    if indices!=list(range(n)) or any(type(a) is not int or type(b) is not int or not 0<=a<b<=n for a,b in shards):
        raise BindingError('shards must be a disjoint ordered cover')
    if len(context.rows)!=m or any(len(col)!=n for col in columns):raise BindingError('rectangular exact columns required')
    traces=result.setdefault('core_traces',{})
    def prepare(name,raw,origin):
        result['batch_preparations_attempted']=result.get('batch_preparations_attempted',0)+1
        traces[name]={}
        value=timed(result,'prepare_'+name,lambda:prepare_batch(context,name,origin,raw,trace=traces[name]))
        result['batch_preparations_completed']=result.get('batch_preparations_completed',0)+1
        return value
    central=prepare('central-all',columns,'central-reference')
    batches=[]
    for index,(start,stop) in enumerate(shards):
        batches.append(prepare('logical-shard-'+str(index),tuple(col[start:stop] for col in columns),'fixed-logical-shard'))
    start,stop=shards[withdraw]
    reduced=tuple(col[:start]+col[stop:] for col in columns)
    excluded=prepare('central-withdraw-reference',reduced,'central-reference')
    traces['empty']={}
    initial=timed(result,'empty_state',lambda:empty(context,trace=traces['empty']))
    reference={'schema':'hepta.affine-ledger.private-references.v1','context':context_wire(context),
               'central_full':columns_wire(central.columns),'central_without_withdrawn':columns_wire(excluded.columns),
               'withdraw_shard':withdraw,'shard_raw_sha256':[batch.raw_sha256 for batch in batches]}
    result['reference_file']=private_write(out/'REFERENCE_ENVELOPES.private.json',canonical_json(reference)+b'\n')
    result['batch_summaries']=[{'tag':batch.tag,'raw_sha256':batch.raw_sha256,
        'segments_total':sum(len(col) for col in batch.columns),
        'segments_min_per_column':min(map(len,batch.columns)),
        'segments_max_per_column':max(map(len,batch.columns)),
        'message_bytes':len(canonical_json(message_wire(batch)))} for batch in [central]+batches+[excluded]]
    forward_ops=[{'op':'apply','message':message_wire(batch)} for batch in batches]
    forward_ops.append({'op':'apply','message':message_wire(batches[2])})
    forward=timed(result,'cli_forward',lambda:call_cli('FORWARD',state_wire(initial),forward_ops,out,result))
    exact_compare(result,'central_vs_forward_visible',reference['central_full'],forward['state']['visible'])
    exact_compare(result,'duplicate_full_state_identity',forward['events'][3]['after_state_sha256'],forward['events'][4]['after_state_sha256'])
    exact_compare(result,'forward_context',context_wire(context),forward['state']['context'])
    exact_compare(result,'forward_retained_tags',[batch.tag for batch in batches],[x['tag'] for x in forward['state']['additions']])
    exact_compare(result,'forward_tombstones',[],forward['state']['tombstones'])
    reverse_ops=[{'op':'apply','message':message_wire(batch)} for batch in reversed(batches)]
    reverse=timed(result,'cli_reverse',lambda:call_cli('REVERSE',state_wire(initial),reverse_ops,out,result))
    exact_compare(result,'reverse_vs_forward_full_state',forward['state'],reverse['state'])
    remove=Removal(context,batches[withdraw].tag)
    withdrawal_ops=[{'op':'apply','message':message_wire(message)} for message in (remove,batches[withdraw],remove)]
    removed=timed(result,'cli_withdrawal',lambda:call_cli('WITHDRAWAL',forward['state'],withdrawal_ops,out,result))
    exact_compare(result,'withdrawal_vs_central_reference',reference['central_without_withdrawn'],removed['state']['visible'])
    exact_compare(result,'late_addition_does_not_revive',removed['events'][0]['after_state_sha256'],removed['events'][1]['after_state_sha256'])
    exact_compare(result,'duplicate_tombstone_identity',removed['events'][1]['after_state_sha256'],removed['events'][2]['after_state_sha256'])
    exact_compare(result,'withdrawal_keeps_all_additions',forward['state']['additions'],removed['state']['additions'])
    exact_compare(result,'permanent_tombstone',[batches[withdraw].tag],removed['state']['tombstones'])
    result['state_sizes']={name:len(canonical_json(item)) for name,item in
                          [('empty',state_wire(initial)),('full',forward['state']),('withdrawn',removed['state'])]}
    result['wire_totals']={'cli_input_bytes':sum(row['input']['bytes'] for row in result['cli_calls']),
        'cli_output_bytes':sum(row['output']['bytes'] for row in result['cli_calls']),
        'distinct_shard_message_bytes':sum(len(canonical_json(message_wire(batch))) for batch in batches),
        'scope':'Canonical local serialization sizes; no network traffic measured.'}
    result['executed_cli_operations']=sum(len(row['event_statuses']) for row in result['cli_calls'])
    result['all_exact_comparisons_passed']=all(row['completed'] and row['equal'] for row in result['comparisons'])
