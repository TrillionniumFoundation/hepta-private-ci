"""Original byte/word consistency readback; no hidden, head, Bellman or PDI replay."""
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import zipfile
import frame_groups as G
import retained_world as W
import world_journal as J


def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def verify(job, work, budget, prefix):
    job=Path(job)
    request_raw=(job/'REQUEST.json').read_bytes(); request=json.loads(request_raw)
    protocol_raw=(Path(request['source_root'])/'PROTOCOL.json').read_bytes(); p=json.loads(protocol_raw)
    if pin(protocol_raw)['sha256']!=request['protocol_sha256']:
        raise ValueError('original complete protocol')
    final_raw=(job/'owner/OWNED_FINAL.json').read_bytes(); final=json.loads(final_raw)
    external_raw=(job/'OUTER_EXIT.json').read_bytes(); external=json.loads(external_raw)
    process=final['process']
    if (final['terminal']!='SUCCEEDED' or final['request_sha256']!=pin(request_raw)['sha256']
            or final['protocol_sha256']!=request['protocol_sha256'] or not final['scientific_complete']
            or process['child_exit_code']!=0 or not process['child_reaped']
            or not process['all_children_absent_echild'] or not process['cleanup_certain']
            or not process['scientific_cost_complete'] or process['unexpected_descendants']
            or process['timed_out'] or external['exit_code']!=0 or external['signal'] is not None
            or external['request_sha256']!=pin(request_raw)['sha256']
            or not 0<=external['waited_cpu_seconds']<=30 or not 0<=external['wall_seconds']<=45):
        raise ValueError('original owner success, complete wait4 cost and cleanup required')
    prefix['owner_qualified']=True
    archive=job/'owner/RESULTS.zip'; body=archive.read_bytes()
    if pin(body)!={k:final['archive'][k] for k in ('bytes','sha256')}:
        raise ValueError('whole original results archive')
    prefix['archive']=pin(body);budget()
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names=z.namelist();manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'))
        if (len(names)!=len(set(names)) or set(names)!=set(manifest)|{'ARTIFACT_MEMBERS.json'}
                or len(names)!=final['archive']['members']):raise ValueError('complete original coverage')
        for name,expected in manifest.items():
            budget();raw=z.read(name)
            if pin(raw)!=expected or (job/'owner/science'/name).read_bytes()!=raw:
                raise ValueError('whole archive member/CRC/standalone binding')
            prefix['verified_files'].append(dict(path=name,**expected))
            work['archive_member_bytes_verified']=work.get('archive_member_bytes_verified',0)+len(raw)
            budget()
        result=json.loads(z.read('RESULT.json'))
        if result['status']!='COMPLETE' or result['protocol_sha256']!=request['protocol_sha256']:
            raise ValueError('original complete science result')
        if p['mode']=='DRAW':
            seal=json.loads(z.read('DRAW_SEAL.json'));table=json.loads(z.read('WORLDS_FROZEN.json'))
            entropy=z.read('ENTROPY.bin');history=json.loads(z.read('HISTORY_14516.json'))
            if (len(entropy)!=65536 or pin(entropy)!=seal['entropy'] or len(history)!=14516
                    or pin(z.read('WORLDS_FROZEN.json'))!=seal['worlds_file']
                    or pin(z.read('HISTORY_14516.json'))!=seal['history'] or seal['history']!=p['history14516']
                    or len(set(history))!=14516 or history!=sorted(history) or len(table['cases'])!=2048
                    or len(seal['partitions'])!=64
                    or seal['source_files']!=p['source_files'] or result['work']['entropy_calls_completed']!=1):
                raise ValueError('complete once-only entropy and full2048 potential table')
            seen=set(history);seeds_seen=set()
            for index,entry in enumerate(seal['partitions']):
                budget();part_raw=z.read(f'PARTITION_{index:03}.json');part=json.loads(part_raw)
                seed=z.read(f'SEEDS_{index:03}.bin');rows=table['cases'][index*32:(index+1)*32]
                if (index!=entry['batch_index'] or part['batch_index']!=index
                        or part['domain']!=('IID' if index%2==0 else 'OOD') or part['n']!=32
                        or pin(part_raw)!=entry['partition'] or pin(seed)!=entry['seeds']
                        or seed!=entropy[index*1024:(index+1)*1024]
                        or pin(J.canonical(rows)+b'\n')!={'bytes':part['schedule_rows_bytes'],'sha256':part['schedule_rows_sha256']}):
                    raise ValueError('all64 original32 partitions before any graph')
                for i,row in enumerate(rows):
                    fingerprint=J.digest(J.canonical({k:row['public'][k] for k in p['schedule_fields']}))
                    word=seed[i*32:(i+1)*32]
                    if (row['fingerprint']!=fingerprint or fingerprint in seen or word in seeds_seen
                            or row['ordinal']!=index*32+i or row['seed_sha256']!=J.digest(word)
                            or row['domain']!=part['domain'] or row['domain_index']!=(index//2)*32+i):
                        raise ValueError('original unique schedule and seed binding')
                    seen.add(fingerprint);seeds_seen.add(word)
            if len(seeds_seen)!=2048 or len(seen)!=16564: raise ValueError('all2048 latent schedules with no retry or filtering')
            return dict(mode='DRAW',worlds=2048,draw_seal=pin(z.read('DRAW_SEAL.json')),
                archive=pin(body),owner=pin(final_raw),external=pin(external_raw))
        batch=json.loads(z.read('BATCH_RESULT.json'));setup=json.loads(z.read('SETUP.json'))
        groups=json.loads(z.read('retained/MANIFEST.json'))
        if (batch['schema']!='hepta-fit53-fixed48-five-arm-batch-v1' or batch['complete_worlds']!=32
                or not groups['complete'] or len(groups['worlds'])!=32 or len(groups['groups'])!=29
                or z.read('retained/CURRENT_WORLD.bin') or setup['partition']!=batch['partition']
                or setup['batch_index']!=p['batch_index'] or setup['head_sha256']!=batch['head_sha256']
                or pin(z.read('BATCH_RESULT.json'))!=result['details']['batch']):
            raise ValueError('complete fixed32 batch and empty CURRENT')
        config=json.loads(Path(request['inputs']).read_bytes())
        draw_raw=Path(config['draw_archive']).read_bytes()
        if pin(draw_raw)!=p['input_pins']['draw_archive']:raise ValueError('full original draw archive')
        with zipfile.ZipFile(io.BytesIO(draw_raw)) as draw:
            all_rows=json.loads(draw.read('WORLDS_FROZEN.json'))['cases']
        rows=all_rows[p['batch_index']*32:(p['batch_index']+1)*32]
        part=setup['partition']
        if pin(J.canonical(rows)+b'\n')!={'bytes':part['schedule_rows_bytes'],'sha256':part['schedule_rows_sha256']}:
            raise ValueError('same complete fixed32 schedules')
        observations=[]
        for group in groups['groups']:
            budget();data=z.read('retained/'+group['name'])
            members=[m for m in groups['worlds'] if m['group']==group['name']]
            inspected=G.inspect_group(data,group,members,work,budget)
            if inspected['tail_status']!='EMPTY':raise ValueError('complete committed group has a tail')
            for m in members:
                index,world=G.decode(data[m['start']:m['end']],work,budget)
                obs=W.verify_world(world,rows[index],setup['head_sha256'],work,budget)
                if index!=len(observations):raise ValueError('whole original world order')
                observations.append(obs);prefix['verified_worlds'].append(dict(index=index,sha256=J.digest(world)))
                budget()
        if len(observations)!=32:raise ValueError('all32 original scientific worlds')
        for arm in W.ARMS[1:]:
            if [r['differences_f64_le_hex'][arm] for r in observations]!=batch['differences_f64_le_hex'][arm]:
                raise ValueError('original batch scalar observations')
        for arm in ("EDIT","GD128_FULL","GD128_EIGHTH"):
            if [r['fixed48_descriptive_differences_f64_le_hex'][arm] for r in observations]!=batch['fixed48_descriptive_differences_f64_le_hex'][arm]:
                raise ValueError('original descriptive paired observations')
        if [r['oracle_whole_policy_guards'] for r in observations]!=batch['oracle_whole_policy_guards']:
            raise ValueError('all stored oracle whole-policy choices')
        ledger=[json.loads(line) for line in z.read('retained/LEDGER.jsonl').splitlines()]
        events=['GROUPS_INITIALIZED','MODEL_CONTEXT_STARTED','MODEL_CONTEXT_COMPLETED']
        events += [e for _ in range(32) for e in ('WORLD_APPEND_STARTED','WORLD_GROUPED')]+['BATCH_COMPLETED']
        if [e['event'] for e in ledger]!=events or ledger[-1]['record']['differences_f64_le_hex']!=batch['differences_f64_le_hex']:
            raise ValueError('complete original append ledger')
        return dict(mode='BATCH',batch_index=p['batch_index'],domain=part['domain'],worlds=observations,
            original_work=result['original_work'],body_work=result['body_work'],archive=pin(body),
            owner=pin(final_raw),external=pin(external_raw),complete_states=batch['complete_states'],
            cost_inclusive_whole_owner=external,cost_body=result['cost_before_final_receipt'],
            cost_scope='Nested body/owner are not summed with inclusive external wait4.')


def main():
    started=time.monotonic();work={};prefix=dict(verified_files=[],verified_worlds=[],owner_qualified=False)
    def budget():
        if time.process_time()>20 or time.monotonic()-started>30:raise TimeoutError('readback20CPU/30wall')
    result=None;error=None
    try:
        result=dict(status='COMPLETE',record=verify(sys.argv[1],work,budget,prefix))
    except BaseException as exc:
        error=exc;result=dict(status='FAILED',error=dict(type=type(exc).__name__,message=str(exc)),traceback=traceback.format_exc())
    result.update(schema='hepta-fit53-fixed48-five-arm-readback-v1',work=work,prefix=prefix,
        self_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-started,
        model_calls=0,hidden_calls=0,head_calls=0,DP_calls=0,solver_calls=0,
        authority='Trusted local controller must authenticate observed process receipts; no provider authority.')
    raw=J.canonical(result)+b'\n'
    path=Path(sys.argv[1])/'READBACK.json'
    with path.open('xb') as f:f.write(raw);f.flush();__import__('os').fsync(f.fileno())
    J.sync_directory(path.parent)
    if error is not None:raise error


if __name__=='__main__':main()
