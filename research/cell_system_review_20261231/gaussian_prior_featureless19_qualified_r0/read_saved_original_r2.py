"""Read one original archive; never execute its code or compiled products."""
import difflib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import time
import xml.etree.ElementTree as ET
import zipfile

START = time.monotonic()
ROOT = Path('/tmp/hepta-a77714-r28/combined19-original')
OUT = ROOT / 'independent_read_r2'
OUT.mkdir(mode=0o700)
resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024**2, 1536 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 1024**2, 32 * 1024**2))
for sig in (signal.SIGALRM, signal.SIGXCPU):
    signal.signal(sig, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
signal.alarm(120)
CHECKS = 0

def need(value, label):
    global CHECKS
    if not value:
        raise ValueError(label)
    CHECKS += 1

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def strict(raw):
    def pairs(rows):
        d = {}
        for k, v in rows:
            need(k not in d, 'duplicate JSON key')
            d[k] = v
        return d
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def save(name, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def pin(raw, row):
    need(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'complete byte identity')
    if 'git_blob' in row:
        need(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob'], 'Git blob identity')

def rowmap(rows):
    need(isinstance(rows, list), 'row list')
    paths = [r['path'] for r in rows]
    need(paths == sorted(set(paths)), 'sorted unique paths')
    for p in paths:
        q = PurePosixPath(p)
        need(not q.is_absolute() and '..' not in q.parts and '.git' not in q.parts, 'confined path')
    return {r['path']: r for r in rows}

def zip_payload(raw, cap):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        need(len(names) == len(set(names)) <= 10000, 'unique bounded ZIP namespace')
        need(sum(i.file_size for i in z.infolist()) <= cap, 'bounded uncompressed bytes')
        files = {}
        for i in z.infolist():
            q = PurePosixPath(i.filename)
            need(not q.is_absolute() and '..' not in q.parts and not i.is_dir(), 'regular archive member')
            need(((i.external_attr >> 16) & 0o170000) != 0o120000, 'no ZIP symlink')
            files[i.filename] = z.read(i)
        return files

archive = (ROOT / 'gaussian-prior-featureless19-53294976242-original.zip').read_bytes()
pin(archive, {'bytes': 28093654, 'sha256': 'bfe9b1bdf32730a0cd30efb9a466b1f88b93946f9513a0ce7234f2b642e8284e'})
files = zip_payload(archive, 512 * 1024**2)
need(len(files) == 125, 'complete original namespace')
base = 'gaussian-prior-featureless19-53294976242-1/evidence/'
def raw(name):
    return files[base + name]
def obj(name):
    return strict(raw(name))

run = strict((ROOT / 'RUN.original.json').read_bytes())
jobs = strict((ROOT / 'JOBS.original.json').read_bytes())['jobs']
arts = strict((ROOT / 'ARTIFACTS.original.json').read_bytes())['artifacts']
need(run['id'] == 53294976242 and run['run_attempt'] == 1 and run['head_sha'] == 'd3f17b4a03eb79c8ffc941de5a966a2646ec14ac', 'original run identity')
need(run['status'] == 'completed' and run['conclusion'] == 'success', 'original terminal')
need(len(jobs) == 1 and jobs[0]['id'] == 165047610310 and jobs[0]['conclusion'] == 'success', 'original job')
need(len(jobs[0]['steps']) == 17 and all(s['status'] == 'completed' and s['conclusion'] == 'success' for s in jobs[0]['steps']), 'all actual job steps')
need(len(arts) == 1 and arts[0]['id'] == 18465621615 and arts[0]['size_in_bytes'] == len(archive) and arts[0]['digest'] == 'sha256:' + sha(archive), 'actual uploaded artifact')
need(not any('FAILURE' in PurePosixPath(n).name.upper() for n in files), 'no failure member hidden')
protocol = obj('PROTOCOL.json')
need(sha(raw('PROTOCOL.json')) == '18e61b83139020241da91cbfa74da1946866ebfb0957ede4779010ab694c3fda', 'reviewed protocol')
need(sha(raw('INPUT_SOURCE_CAPSULE.json')) == '9df9309ac5c5a4ce6c18b9b1400ba7f6bdfe38658441207fcf60b538ae4766ed', 'reviewed input capsule')
need(sha(raw('DELIVERY_MANIFEST.json')) == '506e47c9d744b51bb550ac8bc331e5fdc714ef9a60c70dc1d7434200aff4df5b', 'reviewed control manifest')
intent = obj('gate/INTENT.json')
need(intent['run_id'] == str(run['id']) and intent['attempt'] == '1' and intent['commit'] == run['head_sha'] and intent['source'] == protocol['fixed_source_commit'], 'actual command binding')
need(intent['protocol_sha256'] == sha(raw('PROTOCOL.json')), 'same protocol used')
outer = obj('OUTER_RESULT.json')
need(outer['accepted'] is True and outer['returncode'] == 0 and outer['failure'] is None and outer['cgroup_closed'] is True and outer['cgroup_observed_empty'] is True, 'actual outer closure')
calls = obj('gate/CALLS.json')
need(len(calls) == len(protocol['commands']) == 13 and {c['label'] for c in calls} == set(protocol['commands']), 'thirteen original commands')
for c in calls:
    need(c['returncode'] == 0 and c['failure'] is None and c['automatic_retries'] == 0, 'one successful original command')
    planned = protocol['commands'][c['label']]['argv']
    actual_evidence = '/home/runner/work/_temp/gaussian-prior-featureless19-53294976242-1/evidence/gate'
    expected_argv = [a.replace('@EVIDENCE@', actual_evidence) for a in planned]
    need(c['argv'] == expected_argv, 'fixed argv with exact original evidence substitution')
    need(c['held_original_leader'] is True and c['reaped'] is True and c['complete_original_group_closed'] is True, 'original command group closure')
    need(c == obj('gate/' + c['label'] + '.receipt.private.json'), 'full original command receipt')
    need(c['child'] == obj('gate/' + c['label'] + '.child.private.json'), 'same original child')
    for stream in ('stdout', 'stderr'):
        pin(raw('gate/' + c['label'] + '.' + stream), c[stream])

capsule = obj('INPUT_SOURCE_CAPSULE.json')
initial = rowmap(capsule['files'])
parents = rowmap(capsule['before_files'])
baseline = rowmap(obj('SOURCE_BASELINE.json'))
expected = rowmap(obj('SOURCE_EXPECTED.json'))
need(len(initial) == 19 and len(parents) == 7 and len(baseline) == 58207 and len(expected) == 58219, 'source counts')
need(set(initial) == set(protocol['allowed_overlay_paths']), 'nineteen allowed paths')
for p, r in initial.items():
    pin(r['content'].encode(), r)
    need(r['mode'] == '100644', 'source mode')
    if p in parents:
        pin(parents[p]['content'].encode(), parents[p])
        need(all(baseline[p][k] == parents[p][k] for k in ('bytes', 'sha256', 'git_blob')), 'original parent')
    else:
        need(p not in baseline, 'new original source absence')
for p, r in baseline.items():
    if p not in initial:
        need(expected[p] == r, 'all unchanged original paths')
for p, r in initial.items():
    need(expected[p] == {k: r[k] for k in ('path', 'bytes', 'git_blob', 'sha256', 'mode')}, 'complete applied overlay')
pre = obj('gate/PRE.source.json')
need(pre == {'files': 58219, 'sha256': sha(json.dumps(list(expected.values()), sort_keys=True).encode()), 'all_source_bytes_checked': True}, 'full initial source guard')
current_text = initial
mutations = []
for stage in ('fmt_initial', 'scoped_fix', 'fmt_final'):
    saved = obj('gate/' + stage + '.source-capsule.json')
    current = rowmap(saved['files'])
    need(set(current) == set(initial) and saved['original_seven_before_files'] == capsule['before_files'], 'same complete source and parents')
    inventory = rowmap(obj('gate/' + stage + '.complete-source.json'))
    need(set(inventory) == set(expected), 'unchanged full source namespace')
    diff = []
    changed = []
    for p, r in inventory.items():
        if p not in initial:
            need(r == expected[p], 'no unlisted source mutation')
        else:
            pin(current[p]['content'].encode(), current[p])
            need(r == {k: current[p][k] for k in ('path', 'bytes', 'git_blob', 'sha256', 'mode')}, 'actual full candidate bytes')
            if current[p]['content'] != current_text[p]['content']:
                changed.append(p)
                diff.extend(difflib.unified_diff(current_text[p]['content'].splitlines(True), current[p]['content'].splitlines(True), fromfile='a/' + p, tofile='b/' + p))
    need(''.join(diff).encode() == raw('gate/' + stage + '.source.patch'), 'complete independently regenerated patch')
    report = obj('gate/' + stage + '.mutation.json')
    need(report['capsule_sha256'] == sha(raw('gate/' + stage + '.source-capsule.json')) and report['capsule_bytes'] == len(raw('gate/' + stage + '.source-capsule.json')), 'source phase full identity')
    need([r['path'] for r in report['changed_paths']] == changed, 'actual changed paths')
    mutations.append({'stage': stage, 'changed_paths': changed})
    expected, current_text = inventory, current
final_guard = {'files': 58219, 'sha256': sha(json.dumps(list(expected.values()), sort_keys=True).encode()), 'all_source_bytes_checked': True}
metadata_rows = obj('gate/fmt_initial.complete-source.json')
metadata_guard = {'files': 58219, 'sha256': sha(json.dumps(metadata_rows, sort_keys=True).encode()), 'all_source_bytes_checked': True}
need(obj('gate/METADATA.source.json') == metadata_guard, 'metadata source guard binds its original initial-format phase')
need([c['label'] for c in calls] == ['rustc_version', 'cargo_version', 'just_version', 'nextest_version', 'fmt_initial', 'metadata', 'scoped_fix', 'fmt_final', 'fmt_check', 'scoped_clippy', 'build_library', 'list_selected', 'selected_tests'], 'actual command order')
for label in ('FORMATTED', 'LIBRARY_BUILD', 'CLIPPY', 'LISTING', 'BEFORE_TEST_CUSTODY', 'CUSTODY', 'FINAL'):
    need(obj('gate/' + label + '.source.json') == final_guard, 'final full source guard ' + label)
need(not raw('gate/fmt_final.source.patch'), 'final formatting stable')

listing = obj('gate/list_selected.stdout')
need(set(listing['rust-suites']) == {'codex-hepta-neuron'} and listing['test-count'] == 584, 'complete actual listing')
suite = listing['rust-suites']['codex-hepta-neuron']
selected, filtered, ignored = [], [], []
for name, r in suite['testcases'].items():
    identity = ('codex-hepta-neuron', name)
    need(type(r['ignored']) is bool and r['filter-match']['status'] in ('matches', 'mismatch'), 'explicit listing status')
    (ignored if r['ignored'] else selected if r['filter-match']['status'] == 'matches' else filtered).append(identity)
required = {(r['binary_id'], r['name']) for r in protocol['required_tests']}
need(set(selected) == required and len(selected) == 25 and len(filtered) == 558 and len(ignored) == 1, 'all selected and unselected tests accounted')
xml = ET.fromstring(raw('gate/selected_tests.junit.xml'))
need(xml.attrib['tests'] == '25' and all(xml.attrib[k] == '0' for k in ('failures', 'errors', 'skipped')), 'JUnit exact counts')
cases = xml.findall('.//testcase')
need(len(cases) == 25 and {(c.attrib['classname'], c.attrib['name']) for c in cases} == required and all(not list(c) for c in cases), 'exact original JUnit cases')
stderr = raw('gate/selected_tests.stderr').decode()
need(len(re.findall(r'\bPASS \[', stderr)) == 25 and '25 tests run: 25 passed, 559 skipped' in stderr, 'independent original test stream')
product_bytes = raw('gate/CLOSED_TEST_PRODUCT.zip')
custody = obj('gate/CLOSED_TEST_PRODUCT.json')
pin(product_bytes, custody['archive'])
products = zip_payload(product_bytes, 256 * 1024**2)
need(set(products) == {'test/neuron-lib', 'MANIFEST.json'}, 'complete compiled test custody')
manifest = strict(products['MANIFEST.json'])
product = manifest['members']['test/neuron-lib']
pin(products['test/neuron-lib'], product)
need(product['path'] == suite['binary-path'] and obj('gate/PRODUCTS_BEFORE_TESTS.json') == [product], 'same actual test executable')
need(products['test/neuron-lib'][:4] == b'\x7fELF' and product['bytes'] == 23161400, 'full original ELF')
result = obj('gate/RESULT.json')
need(result['status'] == 'passed' and result['actual_selected_passes'] == 25 and result['actual_complete_library_inventory'] == 584, 'original result agrees with raw records')
for k in ('new_HIA_VM_calls', 'new_HIA_compile_calls', 'new_HIA_native_calls', 'worker_dispatches', 'gaussian_migration_installs'):
    need(result[k] == 0, 'no extra execution claims')
need(result['main_modified'] is False and result['old_result_reused'] is False, 'isolated original qualification')
save('FINAL_SOURCE_CAPSULE.original.json', raw('gate/fmt_final.source-capsule.json'))
save('FMT_INITIAL.original.patch', raw('gate/fmt_initial.source.patch'))
save('SCOPED_FIX.original.patch', raw('gate/scoped_fix.source.patch'))
save('FMT_FINAL.original.patch', raw('gate/fmt_final.source.patch'))
report = {'schema': 'hepta.gaussian.combined19.saved-review.r2', 'accepted_saved_execution': True,
          'actual_read_checks': CHECKS, 'run_id': run['id'], 'job_id': jobs[0]['id'], 'attempt': 1,
          'head_sha': run['head_sha'], 'artifact_id': arts[0]['id'], 'archive_sha256': sha(archive),
          'archive_bytes': len(archive), 'members_full_crc_sha_read': len(files), 'commands': 13,
          'inventory': 584, 'passed': 25, 'filtered': 558, 'ignored': 1,
          'source_before_files': 58207, 'source_after_files': 58219, 'unchanged_nonoverlay_files': 58200,
          'final_source_bytes': len(raw('gate/fmt_final.source-capsule.json')),
          'final_source_sha256': sha(raw('gate/fmt_final.source-capsule.json')),
          'test_elf': {k: product[k] for k in ('bytes', 'sha256')}, 'mutations': mutations,
          'outer_original_elapsed_seconds': outer['elapsed_before_publication_seconds'],
          'outer_original_memory_peak': None, 'outer_original_cpu_ns': None,
          'no_reexecution_of_candidate': True, 'reader_elapsed_seconds': time.monotonic() - START,
          'semantic_source_review_and_promotion_separate': True}
save('RESULT.json', report)
need(time.monotonic() - START < 120, 'complete publication inside reader wall limit')
save('COMPLETE.json', {'status': 'completed', 'elapsed_seconds': time.monotonic() - START, 'checks': CHECKS})
print(json.dumps({'status': 'completed', 'checks': CHECKS, 'passed': 25, 'candidate_reexecution': 0}))
