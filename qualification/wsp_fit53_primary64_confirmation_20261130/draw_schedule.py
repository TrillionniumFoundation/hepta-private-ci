"""One study entropy read, after original histories and every method source bind."""
import os
import primary_inputs as I
import fresh_schedule as S
import paired_world as P


def history(raw, p, work, budget):
    old = I.archive(raw['old_cohort_archive'], 'ARTIFACT_MEMBERS.json', work, budget, legacy=True)
    h = I.parsed(I.checked(old['HISTORY_UNION.json'], p['old_history']))
    drawn = I.archive(raw['old_draw_archive'], 'ARTIFACT_MEMBERS.json', work, budget, legacy=True)
    table = I.parsed(I.checked(drawn['WORLDS_FROZEN.json'], p['old_worlds']))
    if (type(h) is not list or len(h) != 4276 or len(set(h)) != 4276 or h != sorted(h)
            or table['history_count'] != 4276 or table['history_sha256'] != p['old_history']['sha256']
            or table['schedule_fields'] != p['schedule_fields'] or len(table['cases']) != 2048):
        raise ValueError('complete original4276 plus original2048 history')
    entropy = drawn['ENTROPY.bin']
    if len(entropy) != 65536 or P.digest(entropy) != table['entropy_sha256']:
        raise ValueError('original2048 entropy identity; no generation')
    seen = set(h)
    for index, row in enumerate(table['cases']):
        expected = P.digest(P.canonical({k:row['public'][k] for k in p['schedule_fields']}))
        if (row['ordinal'] != index or row['seed_offset'] != index*32
                or row['seed_sha256'] != P.digest(entropy[index*32:(index+1)*32])
                or row['fingerprint'] != expected or expected in seen):
            raise ValueError('original seed/whole schedule/fingerprint union')
        seen.add(expected)
        work['old_schedule_fingerprints_checked'] = work.get('old_schedule_fingerprints_checked', 0) + 1
        budget()
    if len(seen) != 6324:
        raise ValueError('all6324 previously seen fingerprints required')
    return sorted(seen)


def prepare(raw, p, work, budget, write, record):
    # This function never retries or samples a replacement after any failure.
    original = I.parsed(raw['original_protocol'])
    if (original['schedule_fields'] != p['schedule_fields']
            or original['semantic_sources'] != p['semantic_sources']):
        raise ValueError('original schedule and semantic source identity')
    I.cohort(raw['cohort_archive'], p, work, budget)
    old = history(raw, p, work, budget)
    history_pin = write('HISTORY_6324.json', P.canonical(old)+b'\n')
    budget()
    record('DRAW_INTENT.json', dict(schema='hepta-fit53-primary64-once-intent-v1',
        method_protocol_sha256=p['method_protocol_sha256'], source_files=p['source_files'],
        history=history_pin, entropy_bytes=262144, entropy_call_attempted=1,
        policy='Any failure or collision stops this identity. No resampling or subset selection.'))
    work['entropy_calls_attempted'] = 1
    entropy = os.urandom(262144)
    work['entropy_calls_completed'] = 1; work['entropy_bytes_returned'] = len(entropy)
    entropy_pin = write('ENTROPY.bin', entropy)
    if len(entropy) != 262144:
        raise ValueError('one complete entropy return')
    seeds_seen = set(); seen = set(old); rows = []; partitions = []
    for index in range(128):
        budget(); seeds = entropy[index*2048:(index+1)*2048]; domain = 'IID' if index < 64 else 'OOD'
        for start in range(0,2048,32):
            seed = seeds[start:start+32]
            if seed in seeds_seen: raise ValueError('whole-study seed collision; no replacement')
            seeds_seen.add(seed)
        part = S.partition_rows(seeds,53,domain,index,p['schedule_fields'],work,budget)
        for row in part:
            if row['fingerprint'] in seen: raise ValueError('whole-study schedule collision; no replacement')
            seen.add(row['fingerprint'])
        rows.extend(part)
        schedule_raw = P.canonical(part)+b'\n'
        partition = dict(schema='hepta-fit53-four-arm-partition-v1', fit=53, domain=domain,
            batch_index=index, n=64, stratum_n=4096, seed_table_bytes=len(seeds),
            seed_table_sha256=P.digest(seeds), schedule_rows_bytes=len(schedule_raw),
            schedule_rows_sha256=P.digest(schedule_raw))
        partitions.append(dict(batch_index=index, domain=domain,
            partition=record(f'PARTITION_{index:03}.json',partition),
            seeds=write(f'SEEDS_{index:03}.bin',seeds)))
    table_pin = record('WORLDS_FROZEN.json',dict(schema='hepta-fit53-primary64-all-schedules-v1',
        namespace=S.NAMESPACE, history=history_pin, entropy=entropy_pin,
        schedule_fields=p['schedule_fields'], cases=rows))
    seal = dict(schema='hepta-fit53-primary64-draw-seal-v1', worlds=8192, batches=128,
        worlds_per_batch=64, stratum_n=4096, history_count=6324, entropy_calls=1,
        method_protocol_sha256=p['method_protocol_sha256'], source_files=p['source_files'],
        cohort_seal=p['cohort_seal'], history=history_pin, entropy=entropy_pin,
        worlds_file=table_pin, partitions=partitions,
        independence_assumption='Trusted OS entropy and declared PCG64 construction; not a theorem that a fixed PRNG is independent.',
        scope='Schedule bytes only; no graph/model/DP or statistical result.', production_adoption=False)
    result = record('DRAW_SEAL.json', seal); budget()
    return dict(draw_seal=result, worlds=8192, history_count=6324, entropy_calls=1)
