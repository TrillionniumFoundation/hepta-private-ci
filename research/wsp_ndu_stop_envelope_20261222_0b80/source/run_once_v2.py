"""One bounded analysis of already saved intervals. No model or PMF evaluation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
EVENT = 'wsp0b80-ndu-stop-finite-envelope-once-v2-saved-schema'
OUT = ROOT/'output_once'
MAX_OUTPUT = 2*1024*1024
START_CPU, START_WALL = time.process_time(), time.monotonic()


def bound(kind, soft, hard):
    _, inherited = resource.getrlimit(kind)
    if inherited != resource.RLIM_INFINITY and inherited < hard:
        raise RuntimeError('INHERITED_LIMIT_INCOMPATIBLE')
    resource.setrlimit(kind, (soft, hard))


def read_pin(path, pin):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size != pin['bytes'] or st.st_size > 128*1024:
            raise ValueError('INPUT_SIZE_OR_TYPE')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            value = stream.read(128*1024+1)
        if len(value) != pin['bytes'] or hashlib.sha256(value).hexdigest() != pin['sha256']:
            raise ValueError('INPUT_IDENTITY')
        return value
    finally:
        os.close(fd)


def write(name, value):
    data = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2)+'\n').encode()
    used = sum(p.stat().st_size for p in OUT.iterdir())
    if used+len(data) > MAX_OUTPUT-65536:
        raise ValueError('OUTPUT_BUDGET')
    with (OUT/name).open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def main():
    bound(resource.RLIMIT_CPU, 10, 11)
    bound(resource.RLIMIT_AS, 256*1024*1024, 256*1024*1024)
    bound(resource.RLIMIT_FSIZE, MAX_OUTPUT, MAX_OUTPUT)
    bound(resource.RLIMIT_NOFILE, 128, 128)
    bound(resource.RLIMIT_CORE, 0, 0)
    signal.alarm(12)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)
    frozen = ROOT/'PROTOCOL_FROZEN.json'
    raw = frozen.read_bytes()
    if len(raw) > 65536:
        raise ValueError('PROTOCOL_SIZE')
    protocol = json.loads(raw)
    assert protocol['event'] == EVENT and protocol['status'] == 'frozen'
    OUT.mkdir(mode=0o700, exist_ok=False)
    write('ONCE.lock', {'event': EVENT, 'protocol_sha256': hashlib.sha256(raw).hexdigest()})
    sources = protocol['source_pins']
    assert set(sources) == {'MATHEMATICS_ZH.md', 'envelope.py', 'qualification.py', 'run_once.py'}
    for name, pin in sources.items():
        read_pin(ROOT/name, pin)
    read_pin(Path(protocol['STOP_source_proof']['path']), protocol['STOP_source_proof'])
    read_pin(Path(protocol['peer_review']['path']), protocol['peer_review'])
    from envelope import Line, rational, region, c_stop_witness, stop_crossing, positive_pair_crossing
    qualified = protocol['completed_qualification']
    qualification_raw = read_pin(Path(qualified['path']), qualified)
    qualification = json.loads(qualification_raw)
    assert qualification['all_passed'] is True and qualification['exact_families'] == 625
    assert qualification['corner_families'] == 64 and qualification['bad_inputs_rejected'] == 10
    qualification_pin = write('QUALIFICATION_REUSE.json', {'source': qualified, 'saved_result': qualification, 'new_qualification_executions': 0})
    inputs = protocol['input_pins']
    assert set(inputs) == {'bounds', 'end'}
    data = {key: json.loads(read_pin(Path(pin['path']), pin)) for key, pin in inputs.items()}
    end, bounds = data['end'], data['bounds']
    assert end['complete'] is True and end['event'] == 'wsp0b80-fixedc305-pooled-directed-risk-once-v1'
    assert end['bounds']['compressed'] is False
    for mode in ('raw', 'stored'):
        assert end['bounds'][mode] == {k: inputs['bounds'][k] for k in ('bytes', 'sha256')}
    assert bounds['number_of_loss_envelopes'] == 48 and len(bounds['records']) == 24
    assert F(bounds['tail_mass']) == F(1, 20)
    groups = {}
    for record in bounds['records']:
        key = record['selection'], record['law']
        assert key[0] in ('all', 'iid', 'ood') and key[1] in ('learned', 'independent')
        assert record['worlds'] == (305 if key[0] == 'all' else 136)
        assert record['world_axis_sha256'] == protocol['world_axis'][key[0]]
        assert record['model'] in ('candidate', 'e6', 'r3', 'C')
        values = record['reward_mean_interval']+record['cvar95_interval']
        assert len(values) == 4
        line = Line(record['model'], *map(rational, values))
        group = groups.setdefault(key, {})
        assert line.name not in group
        group[line.name] = line
    assert len(groups) == 6
    results = []
    for (selection, law), group in sorted(groups.items()):
        assert set(group) == {'candidate', 'e6', 'r3', 'C'}
        lines = [group[x] for x in ('candidate', 'e6', 'r3', 'C')]
        lines.append(Line('STOP', F(0), F(0), F(0), F(0)))
        models = []
        for i, line in enumerate(lines):
            models.append({'model': line.name, 'intervals': list(map(str, line.values())),
                           'possible_optimal': region(lines, i, True),
                           'guaranteed_optimal': region(lines, i, False),
                           'stop_crossing_interval': stop_crossing(line)})
        comparisons = []
        for name in ('candidate', 'e6', 'r3'):
            comparisons.append({'model': name, 'C_STOP_witness': c_stop_witness(group[name], group['C']),
                                'pairwise_C_crossing_interval': positive_pair_crossing(group[name], group['C'])})
        results.append({'selection': selection, 'law': law, 'worlds': 305 if selection == 'all' else 136,
                        'world_axis_sha256': protocol['world_axis'][selection],
                        'models': models, 'comparisons': comparisons})
    for name, pin in sources.items():
        read_pin(ROOT/name, pin)
    for pin in inputs.values():
        read_pin(Path(pin['path']), pin)
    read_pin(Path(protocol['STOP_source_proof']['path']), protocol['STOP_source_proof'])
    read_pin(Path(protocol['peer_review']['path']), protocol['peer_review'])
    read_pin(Path(qualified['path']), qualified)
    assert frozen.read_bytes() == raw
    result = {'complete': True, 'event': EVENT, 'protocol_sha256': hashlib.sha256(raw).hexdigest(),
              'source_intervals': 24, 'families': results, 'qualification': qualification_pin,
              'mean_CVaR_recomputed': 0, 'new_model_forwards': 0, 'new_worlds': 0,
              'DP': 0, 'LP': 0, 'RNG': 0, 'neural_gradient_steps': 0, 'production_changes': 0,
              'scope': 'finite fixed model family; already exposed research mixture; posthoc scalarization',
              'empty_possible_optimal_regions': sum(m['possible_optimal']['empty'] for g in results for m in g['models']),
              'strict_C_STOP_dominance_proved': sum(c['C_STOP_witness']['strict_everywhere'] for g in results for c in g['comparisons']),
              'CPU_before_RESULT': time.process_time()-START_CPU,
              'wall_before_RESULT': time.monotonic()-START_WALL,
              'peak_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'python': sys.version, 'affinity': sorted(os.sched_getaffinity(0)),
              'output_bytes_before_RESULT': sum(p.stat().st_size for p in OUT.iterdir())}
    pin = write('RESULT.json', result)
    print(json.dumps({'event': EVENT, 'complete': True, 'result': pin,
                      'CPU_after_fsync': time.process_time()-START_CPU,
                      'wall_after_fsync': time.monotonic()-START_WALL,
                      'output_bytes_including_lock': sum(p.stat().st_size for p in OUT.iterdir())}), flush=True)


if __name__ == '__main__':
    main()
