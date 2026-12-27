"""Independent read-only audit of completed v6 bytes; no model execution."""
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import copy, gzip, hashlib, io, json, math, os, resource, signal, struct, tarfile, time, zipfile

ROOT = Path('/workspace/scratch/e04463665915')
ARCHIVE = ROOT / 'neuron_audit/Hepta_WSP_Safe_Action_Margin_V6_20261226.private.zip'
ARTIFACTS = Path('/dev/shm/e044_r26/neuron_v6_complete/artifacts')
OUTPUT = Path(__file__).parent / 'v6_saved_evidence_q1.json'
RADIUS = F(708199901541993, 1125899906842624)
FAMILIES = ('direct', 'adam', 'apg', 'direct_no_safety', 'direct_old_occupancy')
ANCHORS = ('wait', 'read', 'repair', 'terminal')

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def need(value, message):
    if not value:
        raise ValueError(message)

def ordinary(name):
    p = PurePosixPath(name)
    need(not p.is_absolute() and '..' not in p.parts and str(p) == name, 'relative canonical name')

def words(values):
    values = list(values)
    need(all(math.isfinite(float(x)) for x in values), 'finite saved values')
    return struct.pack('<' + 'd' * len(values), *values)

def editable(model):
    n = model['network']
    return [x for i in range(3) for x in [*n['w2'][i], n['b2'][i]]]

def protected(model):
    d = copy.deepcopy(model)
    n = d['network']
    values = [x for row in n['w1'] for x in row] + n['b1'] + n['w2'][3] + n['b2'][3:]
    need(len(values) == 4177, '4177 protected words')
    n['w2'][:3] = ['mutable'] * 3
    n['b2'][:3] = ['mutable'] * 3
    return words(values), json.dumps(d, sort_keys=True, separators=(',', ':'), allow_nan=False)

def main():
    os.nice(19)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 21))
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('30 s audit ceiling')))
    signal.alarm(30)
    cpu, wall = time.process_time(), time.monotonic()
    raw = ARCHIVE.read_bytes()
    need(pin(raw) == {'bytes': 5479750, 'sha256': 'c6916ac216f01c4f2f41a3a7b2a0866e8fc3b34ba4f64565dab4222c18aea234'}, 'original archive identity')
    objects = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist() == ['MANIFEST.json', 'objects.tar.xz'], 'closed outer archive')
        manifest_raw = z.read('MANIFEST.json')
        manifest = json.loads(manifest_raw)
        need(manifest['science_job_id'] == '1a2b2bda28a-d253-301c9', 'original job')
        with tarfile.open(fileobj=io.BytesIO(z.read('objects.tar.xz')), mode='r:xz') as t:
            total = 0
            for m in t:
                need(m.isfile() and m.name.startswith('objects/') and m.size <= 8 * 1024**2, 'bounded ordinary object')
                ordinary(m.name)
                sha = m.name.removeprefix('objects/')
                need(sha in manifest['objects'] and sha not in objects, 'unique expected object')
                b = t.extractfile(m).read(8 * 1024**2 + 1)
                total += len(b)
                need(total <= 96 * 1024**2 and pin(b) == manifest['objects'][sha], 'complete object identity')
                objects[sha] = b
    need(set(objects) == set(manifest['objects']) and len(objects) == 407, 'all407 original objects')
    for name, e in manifest['files'].items():
        ordinary(name)
        need(e['sha256'] in objects and len(objects[e['sha256']]) == e['bytes'], 'original path backed by exact bytes')
        need(type(e['mode']) is int and 0 <= e['mode'] <= 0o777, 'recorded file permissions')
    need(len(manifest['files']) == 1735, 'all1735 original paths')
    for name in manifest['directories']:
        ordinary(name)
    pipeline_raw = (ARTIFACTS.parent / 'PIPELINE_RESULT.json').read_bytes()
    need(pin(pipeline_raw) == manifest['pipeline'] and pipeline_raw == objects[manifest['pipeline']['sha256']], 'pipeline from original archive')
    pipeline = json.loads(pipeline_raw)
    need(pipeline['status'] == 'exact_no_difference' and pipeline['stages_completed'] == pipeline['stage_attempts'] == 27, 'original27stage terminal')
    need(pipeline['error'] is None and pipeline['no_retry_performed'] is True and not pipeline['production_adoption'], 'no retries or adoption')
    need(all(s['completed'] is True for s in pipeline['stage_records']), 'all original stages complete')
    child_cpu = sum(s['child_total_CPU_seconds'] for s in pipeline['stage_records'])
    need(abs(child_cpu - pipeline['completed_science_child_CPU_seconds']) <= 1e-10, 'scientific CPU reconciled')
    index_raw = (ARTIFACTS.parent / 'ARTIFACT_INDEX.json').read_bytes()
    need(pin(index_raw) == pipeline['artifacts'], 'index identity')
    index = json.loads(index_raw)
    need(len(index) == 111 and not any(name.startswith('TEST') or 'ENTROPY' in name for name in index), '111 artifacts, no TEST entropy')
    for name, e in index.items():
        ordinary(name)
        b = (ARTIFACTS / name).read_bytes()
        need(pin(b) == e['identity'] and b == objects[e['identity']['sha256']], 'artifact matches archive: ' + name)
    baseline = json.loads(gzip.decompress((ARTIFACTS / 'MODEL.private.json.gz').read_bytes()))
    need(baseline['head_dimensions'] == [85, 48, 4], 'actual E6 dimensions')
    old_head, guard, fits = editable(baseline), protected(baseline), {}
    for family in FAMILIES:
        for anchor in ANCHORS:
            label = family + '_' + anchor
            fit = json.loads((ARTIFACTS / ('FIT_' + label + '.json')).read_bytes())
            need(fit['label'] == label and fit['error'] is None and fit['test_worlds_generated'] == fit['selection_worlds_generated'] == 0, 'fit identity/scope')
            c = fit['candidate']
            candidate_raw = (ARTIFACTS / c['file']).read_bytes()
            need(pin(candidate_raw) == c['identity'], 'candidate hash')
            candidate = json.loads(gzip.decompress(candidate_raw))
            need(protected(candidate) == guard, '4177 words and all other semantics protected')
            saved = editable(candidate)
            request_raw = (ARTIFACTS / fit['requested_delta']['file']).read_bytes()
            need(pin(request_raw) == fit['requested_delta']['identity'] and len(request_raw) == 1176, 'requested147delta')
            delta = struct.unpack('<147d', request_raw)
            reconstructed = [a + d if d != 0 else a for a, d in zip(old_head, delta)]
            need(words(reconstructed) == words(saved), 'saved addition matches request')
            actual_squared = sum(((F(b) - F(a))**2 for a, b in zip(old_head, saved)), F())
            changed = sum(words([a]) != words([b]) for a, b in zip(old_head, saved))
            edit = c['edit']
            need(actual_squared == F(edit['actual_norm_squared']) <= RADIUS**2 == F(edit['radius_squared']), 'exact saved radius')
            need(changed == edit['changed_saved_coordinates'], 'word change count')
            fits[label] = {'changed_words': changed, 'actual_norm_squared': str(actual_squared), 'candidate_sha256': c['identity']['sha256']}
    need(sum(x['changed_words'] > 0 for x in fits.values()) == 15, '15 nonzero proposals')
    need(all(fits[f + '_repair']['changed_words'] == 0 for f in FAMILIES), 'five zero REPAIR proposals')
    seal = json.loads((ARTIFACTS / 'CANDIDATES_SEALED.json').read_bytes())
    need(len(seal['gates']) == 20 and not seal['unavailable'], 'all20 available and retained')
    rejected = {}
    for label, g in seal['gates'].items():
        need(g['available'] is True, 'candidate available')
        failures = [k for k, value in g.items() if value is False]
        need(failures, 'every proposal rejected by frozen gate')
        rejected[label] = failures
    need(len(seal['selected']) == 5 and set(seal['selected'].values()) == {'e6'}, 'five selectors retain E6')
    original = (ARTIFACTS / 'ORIGINAL_CHECKPOINT.private.json.gz').read_bytes()
    for selected in seal['selected']:
        need((ARTIFACTS / 'full' / (selected + '.private.json.gz')).read_bytes() == original, 'complete selected byte identity')
    terminal = json.loads((ARTIFACTS / 'NO_DIFFERENCE_TERMINAL.json').read_bytes())
    need(terminal['completed'] and not terminal['test_entropy_generated'] and terminal['test_worlds_generated'] == 0, 'no TEST entropy/world')
    need(not terminal['population_quality_gain_claimed'] and not terminal['production_adoption'], 'original conclusion scope')
    result = {'schema': 'hepta-v6-independent-saved-evidence-audit.v1', 'passed': True,
              'archive': pin(raw), 'manifest': pin(manifest_raw), 'pipeline': pin(pipeline_raw),
              'archive_objects_verified': len(objects), 'original_file_paths_verified': len(manifest['files']),
              'logical_scientific_artifacts_verified': len(index), 'complete_checkpoints_byte_equal': 5,
              'raw_saved_candidates_independently_verified': fits, 'original_rejection_reasons': rejected,
              'scientific_child_CPU_reconciled': child_cpu, 'original_science_retried': False,
              'new_Actor_calls': 0, 'new_worlds': 0, 'new_fits': 0, 'new_native_calls': 0,
              'audit_CPU_seconds': time.process_time() - cpu, 'audit_wall_seconds': time.monotonic() - wall,
              'max_RSS_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              'scope': 'read-only byte/support/saved-radius/gate/cost audit; does not re-evaluate Actor or original quality PMFs'}
    with OUTPUT.open('x') as f:
        f.write(json.dumps(result, sort_keys=True, indent=2) + '\n')
    signal.alarm(0)
    print(json.dumps({'passed': True, 'receipt': str(OUTPUT), 'identity': pin(OUTPUT.read_bytes()),
                      'audit_CPU_seconds': result['audit_CPU_seconds'], 'audit_wall_seconds': result['audit_wall_seconds']}))

if __name__ == '__main__':
    main()
