"""Single immutable prospective epoch; graph barrier, no retry or reselection."""
import os
os.umask(0o077)
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import argparse
from collections import defaultdict
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import prospective_common as c


def process_CPU():
    own = time.process_time()
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    return own+children.ru_utime+children.ru_stime


def sample(p, root, I, wrapper, np, budget):
    if p['mode'] == 'development_fixture':
        fixture = c.load(p['fixture']['file'], p['fixture'])
        return fixture['rows'], dict(entropy_calls=0,new_worlds=0,development_fixture=True)
    assert p['mode'] == 'confirmation'
    history_path = Path(p['materials'])/'KNOWN4496.private.jsonl'
    known = frozenset(__import__('json').loads(line) for line in c.read(history_path).decode().splitlines())
    assert len(known) == 4496
    c.create(root, 'BEFORE_ENTROPY.json', dict(entropy_calls=0,graphs=0,Actor_predict_calls=0))
    tape = os.urandom(131072)
    c.create(root, 'ENTROPY_TAPE.bin', tape, binary=True)
    counts = defaultdict(int, entropy_calls=1, entropy_bytes=len(tape))
    rows = []
    log_path = root/'PROPOSALS.jsonl'
    log = log_path.open('xb')
    definition = dict(namespace=p['namespace'],prior_distances=I.ctx.protocol['prior_distances'])
    for domain_index, split in enumerate(('iid','ood')):
        domain = I.ctx.protocol['train_domain' if split == 'iid' else 'ood_domain']
        accepted = 0
        for slot in range(4096):
            budget(0)
            offset = 16*(domain_index*4096+slot)
            rng = np.random.default_rng(int.from_bytes(tape[offset:offset+16],'big'))
            assert type(rng.bit_generator) is np.random.PCG64
            counts['default_rng_calls'] += 1
            before = counts['rng_choice_calls']
            public = I.draw(definition,I.ctx,domain,wrapper._CountedRng(rng,counts),split,slot)
            assert counts['rng_choice_calls']-before == 6
            signature = I.signature(public)
            historical = signature in known
            entry = c.encoded(dict(split=split,slot=slot,historical_match=historical,signature=signature,public=public))
            assert log.tell()+len(entry) <= 4*1024**2, 'proposal-log hard cap'
            log.write(entry)
            log.flush()
            os.fsync(log.fileno())
            counts['proposals'] += 1
            if historical:
                counts['historical_rejections'] += 1
                continue
            rows.append(dict(name='confirmation_'+str(len(rows)).zfill(4),split=split,
                index=accepted,slot=slot,signature=signature,public=public))
            accepted += 1
            if accepted == 512:
                break
        assert accepted == 512, 'fixed tape exhausted; no redraw'
    log.close()
    c.create(root, 'PROPOSALS_IDENTITY.json', c.pin(c.read(log_path)))
    assert len(rows) == 1024
    counts['new_worlds'] = len(rows)
    counts['retained_peer_duplicates'] = len(rows)-len({x['signature'] for x in rows})
    return rows, dict(counts)


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    protocol_raw = c.read(args.protocol.resolve())
    identity = c.pin(protocol_raw)
    assert identity['sha256'] == args.sha256
    p = c.load(args.protocol.resolve(), identity)
    assert p['schema'] == 'hepta-neuron-confirmation1024-v1'
    assert p['batch_size'] == 16 and p['caps'] == dict(CPU_seconds=3600,wall_seconds=7200,storage_bytes=64*1024**2)
    assert len(os.sched_getaffinity(0)) == 1
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(3600,3601))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    def expired(*unused):
        raise TimeoutError('whole-epoch wall budget')
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(p['caps']['wall_seconds'])
    code = Path(__file__).resolve().parent
    for name, expected in p['code_files'].items():
        c.read(code/name,expected)
    if p['mode'] == 'confirmation':
        review = c.load(Path(p['review_receipt']))
        assert review['protocol_sha256'] == identity['sha256'] and review['independent_review_completed'] is True
        assert p['sample'] == dict(worlds=1024,iid=512,ood=512)
    else:
        assert p['mode'] == 'development_fixture' and p['sample']['worlds'] <= 16
    import numpy as np
    assert np.__version__ == p['runtime']['numpy'] and sys.version == p['runtime']['python']
    I, wrapper, models = c.interfaces(p['materials'],p['materials_manifest'],np)
    root = Path(p['output_root']).resolve()
    root.mkdir(exist_ok=False,mode=0o700)
    result = dict(schema='hepta-neuron-confirmation-epoch-result-v1',completed=False,
        protocol=identity,mode=p['mode'],parameter_updates=0,candidate_reselection=False,
        production_adoption=False,model_family_unchanged=True)
    ledger = []
    def budget(reserve):
        assert process_CPU()+reserve < p['caps']['CPU_seconds'], 'whole-epoch CPU cap'
        assert time.monotonic()-started+reserve < p['caps']['wall_seconds'], 'whole-epoch wall cap'

    def batch(phase, number, items, barrier):
        budget(60)
        tag = phase+'_'+str(number).zfill(3)
        job = dict(phase=phase,request_id=p['namespace']+'/'+tag,
            protocol=dict(file=str(args.protocol.resolve()),**identity),items=items,
            result='batches/'+tag+'.json')
        job['all_publics' if phase == 'generation' else 'graph_barrier'] = barrier
        input_bytes = len(c.encoded(job))+p['materials_wire_bytes']
        if phase == 'evaluation':
            input_bytes += sum(item['world']['bytes'] for item in items)
        assert input_bytes <= 8*1024**2, 'logical private input extent'
        job_record = c.create(root,'jobs/'+tag+'.json',job)
        wall_before, cpu_before = time.monotonic(),process_CPU()
        record = dict(tag=tag,job=job_record,logical_input_bytes=input_bytes,
                      stdout_file='logs/'+tag+'.stdout',stderr_file='logs/'+tag+'.stderr')
        with (root/record['stdout_file']).open('xb') as stdout, (root/record['stderr_file']).open('xb') as stderr:
            try:
                process = subprocess.run([sys.executable,str(code/'prospective_worker.py'),
                    str(root/job_record['file'])],stdout=stdout,stderr=stderr,timeout=60,check=False)
                record['exit_code'] = process.returncode
            except subprocess.TimeoutExpired:
                record['timed_out'] = True
                record['exit_code'] = None
        record.update(wall_seconds=time.monotonic()-wall_before,
                      CPU_including_control=process_CPU()-cpu_before)
        ledger.append(record)
        c.create(root,'ledger/'+tag+'.json',record)
        assert record['exit_code'] == 0, 'batch failed; no retry or replacement'
        output = c.load(root/job['result'])
        assert output['completed'] and output['phase'] == phase
        assert output['protocol'] == identity
        assert output['CPU_seconds'] <= 45 and output['wall_seconds'] <= 60
        assert output['peak_rss_kib']*1024 <= 1024**3
        assert len(output['affinity']) == 1
        print(c.encoded(dict(batch=tag,completed=True,CPU_seconds=output['CPU_seconds'],
            aggregate_CPU=process_CPU(),elapsed_wall=time.monotonic()-started)).decode(),end='',flush=True)
        return output

    try:
        (root/'logs').mkdir()
        rows, sampling = sample(p,root,I,wrapper,np,budget)
        result['sampling'] = sampling
        assert len(rows) == p['sample']['worlds']
        public_record = c.create(root,'ALL_PUBLICS_BEFORE_GRAPHS.json',rows)
        c.create(root,'SAMPLING_RECEIPT.json',sampling)
        cases = []
        for start in range(0,len(rows),16):
            response = batch('generation',start//16,rows[start:start+16],public_record)
            cases.extend(response['cases'])
        assert len(cases) == len(rows)
        for case in cases:
            c.read(root/case['world']['file'],case['world'])
        barrier = c.create(root,'ALL_GRAPHS_BEFORE_ACTOR.json',dict(complete=True,cases=cases,
            Actor_predict_calls_before_barrier=0,graphs=len(cases)*2,source=p['code_files'],
            all_publics=public_record,protocol=identity))
        records = []
        for start in range(0,len(cases),16):
            response = batch('evaluation',start//16,cases[start:start+16],barrier)
            records.extend(response['records'])
        c.create(root,'ALL_EVALUATIONS.json',dict(complete=True,records=records,
            graph_barrier=barrier,protocol=identity))
        budget(60)
        analysis_wall,analysis_CPU = time.monotonic(),process_CPU()
        with (root/'logs/statistics.stdout').open('xb') as stdout, (root/'logs/statistics.stderr').open('xb') as stderr:
            process = subprocess.run([sys.executable,str(code/'prospective_statistics.py'),
                str(args.protocol.resolve()),identity['sha256']],stdout=stdout,stderr=stderr,
                timeout=60,check=False)
        analysis_record = dict(tag='statistics',exit_code=process.returncode,
            wall_seconds=time.monotonic()-analysis_wall,CPU_including_control=process_CPU()-analysis_CPU)
        ledger.append(analysis_record)
        c.create(root,'ledger/statistics.json',analysis_record)
        assert process.returncode == 0, 'fixed statistics child failed; no result-dependent replacement'
        statistics = c.load(root/'STATISTICS_RESULT.json')
        assert statistics['completed']
        result['statistics'] = dict(file='STATISTICS_RESULT.json',**c.pin(c.read(root/'STATISTICS_RESULT.json')))
        result['completed'] = True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(ledger=ledger,CPU_seconds=process_CPU(),wall_seconds=time.monotonic()-started,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            code_files=p['code_files'],runtime=p['runtime'])
        c.create(root,'EPOCH_RESULT.json',result)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    sys.exit(main())
