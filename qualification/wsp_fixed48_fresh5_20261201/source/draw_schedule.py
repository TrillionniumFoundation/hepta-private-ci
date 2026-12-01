"""One whole potential sequence; any collision fails without replacement."""
import os
import primary_inputs as I
import fresh_schedule as S
import paired_world as P


def history(raw,p,work,budget):
    # The complete old8192 draw includes the UNKNOWN scientific suffix too.
    outer=I.archive(raw['previous_draw_bundle'],'COMPLETE_MEMBERS.json',work,budget)
    old_method_raw=I.checked(outer['METHOD_PROTOCOL.json'],p['previous_method'])
    old_method=I.parsed(old_method_raw)
    request=I.parsed(outer['REQUEST.json'])
    final=I.parsed(outer['owner/OWNED_FINAL.json'])
    external=I.parsed(outer['OUTER_EXIT.json'])
    readback=I.parsed(outer['READBACK.json'])
    readback_exit=I.parsed(outer['READBACK_EXIT.json'])
    process=final['process']
    if (final['terminal']!='SUCCEEDED' or not final['scientific_complete']
            or final['request_sha256']!=I.pin(outer['REQUEST.json'])['sha256']
            or final['protocol_sha256']!=request['protocol_sha256']
            or process['child_exit_code']!=0 or not process['child_reaped']
            or not process['cleanup_certain'] or not process['all_children_absent_echild']
            or not process['scientific_cost_complete'] or process['unexpected_descendants']
            or process['timed_out'] or external['exit_code']!=0 or external['signal'] is not None
            or external['request_sha256']!=final['request_sha256']
            or readback['status']!='COMPLETE' or readback['record']['worlds']!=8192
            or readback_exit['exit_code']!=0 or readback_exit['signal'] is not None
            or readback_exit['request_sha256']!=final['request_sha256']):
        raise ValueError('original completed DRAW only; no assertion about unknown science suffix')
    inner=I.checked(outer['owner/RESULTS.zip'],{k:final['archive'][k] for k in ('bytes','sha256')})
    members=I.archive(inner,'ARTIFACT_MEMBERS.json',work,budget)
    seal=I.parsed(members['DRAW_SEAL.json']);table=I.parsed(members['WORLDS_FROZEN.json'])
    h=I.parsed(I.checked(members['HISTORY_6324.json'],seal['history']))
    entropy=I.checked(members['ENTROPY.bin'],seal['entropy'])
    I.checked(members['WORLDS_FROZEN.json'],seal['worlds_file'])
    if (seal['schema']!='hepta-fit53-primary64-draw-seal-v1' or seal['worlds']!=8192
            or seal['batches']!=128 or seal['history_count']!=6324 or seal['entropy_calls']!=1
            or seal['method_protocol_sha256']!=I.pin(old_method_raw)['sha256']
            or seal['source_files']!=old_method['source_files']
            or table['schedule_fields']!=p['schedule_fields'] or len(table['cases'])!=8192
            or type(h) is not list or len(h)!=6324 or h!=sorted(set(h))
            or len(entropy)!=262144 or len(seal['partitions'])!=128):
        raise ValueError('complete original6324 history plus all8192 assigned worlds')
    seen=set(h);seeds=set()
    for index,entry in enumerate(seal['partitions']):
        part=I.parsed(I.checked(members[f'PARTITION_{index:03}.json'],entry['partition']))
        seed=I.checked(members[f'SEEDS_{index:03}.bin'],entry['seeds'])
        rows=table['cases'][index*64:(index+1)*64]
        schedule=P.canonical(rows)+b'\n'
        if (entry['batch_index']!=index or part['batch_index']!=index
                or seed!=entropy[index*2048:(index+1)*2048]
                or I.pin(schedule)!={'bytes':part['schedule_rows_bytes'],'sha256':part['schedule_rows_sha256']}):
            raise ValueError('all128 old partitions including never-read quality suffix')
        for i,row in enumerate(rows):
            ordinal=index*64+i;seed_word=seed[i*32:(i+1)*32]
            expected=P.digest(P.canonical({k:row['public'][k] for k in p['schedule_fields']}))
            if (row['ordinal']!=ordinal or row['seed_offset']!=ordinal*32
                    or row['seed_sha256']!=P.digest(seed_word) or seed_word in seeds
                    or row['fingerprint']!=expected or expected in seen
                    or row['domain']!=('IID' if ordinal<4096 else 'OOD')):
                raise ValueError('complete old seed/schedule/fingerprint union')
            seen.add(expected);seeds.add(seed_word)
            work['old_schedule_fingerprints_checked']=work.get('old_schedule_fingerprints_checked',0)+1
            budget()
    union=sorted(seen)
    if len(union)!=14516:raise ValueError('all14516 assigned fingerprints required')
    I.checked(P.canonical(union)+b'\n',p['history14516'])
    return union


def prepare(raw,p,work,budget,write,record):
    original=I.parsed(raw['original_protocol'])
    if (original['schedule_fields']!=p['schedule_fields']
            or original['semantic_sources']!=p['semantic_sources']):
        raise ValueError('original schedule and semantic source identity')
    I.cohort(raw['cohort_archive'],p,work,budget)
    old=history(raw,p,work,budget)
    history_pin=write('HISTORY_14516.json',P.canonical(old)+b'\n')
    budget()
    record('DRAW_INTENT.json',dict(schema='hepta-fit53-fixed48-five-arm-once-intent-v1',
        method_protocol_sha256=p['method_protocol_sha256'],source_files=p['source_files'],
        history=history_pin,entropy_bytes=65536,entropy_call_attempted=1,
        policy='Whole sequence once. Collision or any failure stops; no new seed, replacement or suffix reuse.',
        statistical_scope='Unconditional error bound only; not a bound conditional on collision-free admission.'))
    work['entropy_calls_attempted']=1
    entropy=os.urandom(65536)
    work['entropy_calls_completed']=1;work['entropy_bytes_returned']=len(entropy)
    entropy_pin=write('ENTROPY.bin',entropy)
    if len(entropy)!=65536:raise ValueError('one complete entropy return')
    seeds_seen=set();seen=set(old);rows=[];partitions=[]
    for index in range(64):
        budget();seeds=entropy[index*1024:(index+1)*1024]
        domain='IID' if index%2==0 else 'OOD'
        for start in range(0,1024,32):
            seed=seeds[start:start+32]
            if seed in seeds_seen:raise ValueError('whole sequence seed collision; no replacement')
            seeds_seen.add(seed)
        part=S.partition_rows(seeds,53,domain,index,p['schedule_fields'],work,budget)
        for row in part:
            if row['fingerprint'] in seen:raise ValueError('whole sequence schedule collision; no replacement')
            seen.add(row['fingerprint'])
        rows.extend(part);schedule_raw=P.canonical(part)+b'\n'
        partition=dict(schema='hepta-fit53-fixed48-five-arm-partition-v1',fit=53,domain=domain,
            batch_index=index,n=32,stratum_n=1024,seed_table_bytes=len(seeds),
            seed_table_sha256=P.digest(seeds),schedule_rows_bytes=len(schedule_raw),
            schedule_rows_sha256=P.digest(schedule_raw))
        partitions.append(dict(batch_index=index,domain=domain,
            partition=record(f'PARTITION_{index:03}.json',partition),
            seeds=write(f'SEEDS_{index:03}.bin',seeds)))
    table_pin=record('WORLDS_FROZEN.json',dict(schema='hepta-fit53-fixed48-five-arm-all-schedules-v1',
        namespace=S.NAMESPACE,history=history_pin,entropy=entropy_pin,
        schedule_fields=p['schedule_fields'],cases=rows))
    seal=dict(schema='hepta-fit53-fixed48-five-arm-draw-seal-v1',worlds=2048,batches=64,
        worlds_per_batch=32,stratum_n=1024,history_count=14516,entropy_calls=1,
        method_protocol_sha256=p['method_protocol_sha256'],source_files=p['source_files'],
        cohort_seal=p['cohort_seal'],history=history_pin,entropy=entropy_pin,
        worlds_file=table_pin,partitions=partitions,first_stage_batches=8,
        sequence_rule='IID32,OOD32 repeated; first128+128 complete before empirical harm check.',
        independence_assumption='Trusted OS entropy and declared PCG64; fixed PRNG independence is an assumption.',
        collision_error_scope='Final acceptance is a subset of the latent with-replacement anytime rejection event. No conditional-on-no-collision alpha claim.',
        scope='Schedule bytes only, no graph/model/DP or statistical result.',production_adoption=False)
    result=record('DRAW_SEAL.json',seal);budget()
    return dict(draw_seal=result,worlds=2048,history_count=14516,entropy_calls=1)
