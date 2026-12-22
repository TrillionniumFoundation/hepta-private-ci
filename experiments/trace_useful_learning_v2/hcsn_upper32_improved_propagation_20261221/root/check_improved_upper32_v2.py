from pathlib import Path, PurePosixPath
import gzip, hashlib, json, tarfile, time
import numpy as np

started = time.perf_counter()
base = Path('/workspace/scratch/d01ae8c518bc')
new = base / 'upper32-improved-propagation-v1'
old = base / 'upper32-residual-propagation-v1'
archive = base / 'UPPER32_IMPROVED_PROPAGATION_20261221_V1.tar.gz'
destination = base / 'upper32-improved-root-review-v1'
destination.mkdir(exist_ok=True)

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def pinned(path, size, digest):
    need(path.is_file() and not path.is_symlink(), 'regular file ' + str(path))
    raw = path.read_bytes()
    need(len(raw) == size and sha(raw) == digest, 'identity ' + str(path))
    return raw

def records(root, manifest):
    m = read(root / manifest)
    items = m['files']
    need(len(items) == m['file_count'], 'manifest count')
    mapping = {}
    for item in items:
        name = item['path']
        p = PurePosixPath(name)
        need(not p.is_absolute() and '..' not in p.parts and str(p) == name and name not in mapping, 'member path')
        pinned(root / name, item['bytes'], item['sha256'])
        mapping[name] = item
    return mapping

pinned(archive, 87405854, '848c51fdf94bdd61ea635f8cea361eea71608ab794c6c642608451f488dadabc')
pinned(new / 'PACKAGE_MANIFEST.json', 7990, 'c41240f9c5e37a09f5788fc9900149ca05e203cdc30c3b1c16e1221dc6c645b1')
package = records(new, 'PACKAGE_MANIFEST.json')
need(len(package) == 46, '46 content files')
expected = set(package) | {'PACKAGE_MANIFEST.json'}
need({str(p.relative_to(new)) for p in new.rglob('*') if p.is_file()} == expected, 'no unlisted package files')
with tarfile.open(archive, 'r:gz') as t:
    members = t.getmembers()
    need(len(members) == 50 and len({m.name for m in members}) == 50, '50 unique tar entries')
    directories = {m.name for m in members if m.isdir()}
    need(directories == {'upper32-improved-propagation-v1', 'upper32-improved-propagation-v1/execution-v1', 'upper32-improved-propagation-v1/execution-v1/trajectories'}, 'three structural directories')
    regular = [m for m in members if m.isfile()]
    need(len(regular) == 47 and len(regular) + len(directories) == len(members), '47 regular files, no other types')
    prefix = 'upper32-improved-propagation-v1/'
    seen = set()
    for member in regular:
        need(member.isfile() and member.name.startswith(prefix), 'regular archive member')
        rel = member.name[len(prefix):]
        need(rel in expected, 'listed archive member')
        need(t.extractfile(member).read() == (new / rel).read_bytes(), 'archive bytes equal disk')
        seen.add(rel)
    need(seen == expected, 'archive complete')
outputs = records(new / 'execution-v1', 'OUTPUT_MANIFEST.json')
need(len(outputs) == 32, '32 output files')
freeze = read(new / 'FREEZE.json')
need(sha((new / 'FREEZE.json').read_bytes()) == '964cacec44843577a0748d5cdcaea8846ee04466b7b2c60b9621b83e04fc5c2b', 'freeze')
for item in freeze['files']:
    pinned(new / item['path'], item['bytes'], item['sha256'])
need(sha((old / 'PACKAGE_MANIFEST.json').read_bytes()) == 'c6ba92446cda7670d4255326f0d6d25b2a5208f713f3fbde69c4d9421d344a1e', 'old manifest')
old_manifest = {r['path']: r for r in read(old / 'PACKAGE_MANIFEST.json')['files']}
usage = read(new / 'execution-v1/INPUT_USAGE.json')
for name, item in usage['files'].items():
    need(item['sha256'] == old_manifest[name]['sha256'] and item['bytes'] == old_manifest[name]['bytes'], 'old input binding')
    pinned(old / name, item['bytes'], item['sha256'])
report = read(new / 'execution-v1/REPORT.json')
need(sha((new / 'execution-v1/REPORT.json').read_bytes()) == '1d0a2f46ee4ed08b515c55b8ba7afe4b83a793b92bf8adce113e69df7f36def5', 'report pin')
need(report['complete'] and report['passed_consistency'] and report['error_count'] == 0 and read(new / 'execution-v1/ERRORS.json') == [], 'execution result')
execution = read(new / 'EXECUTION_RECEIPT.json')
log = (new / 'execution-v1.log').read_bytes()
need(execution['exit_code'] == 0 and execution['log_bytes'] == len(log) and execution['log_sha256'] == sha(log), 'preserved execution and log')
last = json.loads(log.decode().splitlines()[-1])
need(last['complete'] and last['passed_consistency'] and last['counts'] == report['counts'], 'stdout report agreement')
for name in ['model_forwards', 'body_vjp', 'body_jvp', 'new_model_finite_differences', 'law_replays', 'training_updates', 'solver_calls', 'cloud_requests', 'new_residual_values_computed', 'ce_rows']:
    need(report['counts'][name] == 0, 'zero declared call counter ' + name)
with gzip.open(new / 'execution-v1/CHECKS.jsonl.gz', 'rt') as stream:
    checks = [json.loads(line) for line in stream]
need(len(checks) == report['check_count'] == 6332 and all(c['passed'] for c in checks), 'all recorded checks')
candidates = read(new / 'execution-v1/PAIRED_CANDIDATES.json')
by_candidate = {(c['round'], c['candidate']): c for c in candidates}
need(len(candidates) == len(by_candidate) == 192 and set(by_candidate) == {(r, c) for r in range(24) for c in range(8)}, 'candidate axis')
with gzip.open(new / 'execution-v1/PAIRED_EXAMPLES.jsonl.gz', 'rt') as stream:
    examples = [json.loads(line) for line in stream]
by_example = {(r['round'], r['candidate'], r['position']): r for r in examples}
need(len(examples) == len(by_example) == 6144 and set(by_example) == {(r, c, n) for r in range(24) for c in range(8) for n in range(32)}, 'example axis')
variants = ['linear_sum', 'column_max', 'column_max_state_cap']
below_two = 0
boundary_by_cell = np.zeros(4, dtype=np.int64)
population_final = 0
for round_index in range(24):
    name = f'execution-v1/trajectories/round_{round_index:02d}.npz'
    with np.load(new / name, allow_pickle=False) as data:
        arrays = {k: data[k] for k in data.files}
    shapes = {'candidate_ids': (8,), 'new_bounds': (8,3,32,81,4,2), 'new_feature_bounds': (8,3,32,8), 'new_capped_flags': (8,32,80,4,2), 'original_npz_sha256': ()}
    need(set(arrays) == set(shapes) and all(arrays[k].shape == shape for k, shape in shapes.items()), 'new NPZ schema')
    need(str(arrays['original_npz_sha256']) == usage['files'][name]['sha256'], 'original NPZ identity')
    need(np.array_equal(arrays['candidate_ids'], np.arange(8)), 'candidate NPZ order')
    b = arrays['new_bounds']
    f = arrays['new_feature_bounds']
    need(np.all(np.isfinite(b)) and np.all(np.isfinite(f)) and np.all(b >= 0) and np.all(f >= 0), 'finite nonnegative stored bounds')
    need(np.count_nonzero(b[:,:,:,0]) == 0, 'exact zero initial bound')
    expected_features = np.concatenate([5 * b[:,:,:,1:,:,0].mean(axis=3), 5 * b[:,:,:,-1,:,0]], axis=3)
    need(np.allclose(f, expected_features, atol=1e-11, rtol=2e-12), 'features from saved trace, no recurrence')
    need(np.all(b[:,2,:,:,:,0] <= .4) and np.all(b[:,2,:,:,:,1] <= 2), 'state caps')
    boundary_by_cell += np.count_nonzero(b[:,2,:,-1,:,0] >= .4, axis=(0,1))
    population_final += int(np.count_nonzero(b[:,2,:,-1,:,1] >= 2))
    below_two += int(np.count_nonzero(f[:,2].max(axis=2) < 2))
    for c in range(8):
        for n in range(32):
            row = by_example[(round_index,c,n)]
            for v, variant in enumerate(variants):
                item = row['variants'][variant]
                need(np.array_equal(f[c,v,n], item['new_feature_bound']), 'JSON bound equals NPZ')
                need(item['new_gap'] == row['target_budget'] - item['new_U'], 'saved gap')
                need(item['new_bound_inf'] == float(f[c,v,n].max()), 'saved infinity bound')
                need(np.all(np.abs(row['actual_feature_error']) <= f[c,v,n] + 1e-10 + 2e-12*f[c,v,n]), 'saved actual error coverage')
for name in variants:
    pairs = [r['variants'][name] for r in examples]
    summary = report['summary'][name]
    need(sum(c['variants'][name]['new']['CE_sufficient'] for c in candidates) == summary['new_candidate_batch_CE_sufficient'] == 0, 'no batch sufficient result')
    need(sum(r['new_gap'] > 1e-10 for r in pairs) == summary['new_individual_CE_sufficient'] == 0, 'no individual sufficient result')
    for key in ['new_bound_inf', 'new_over_old_inf', 'new_U', 'new_gap']:
        values = np.asarray([r[key] for r in pairs])
        need(float(np.median(values)) == summary[key]['median'] and float(values.max()) == summary[key]['max'] and float(values.min()) == summary[key]['min'], 'summary ' + name + ' ' + key)
need(below_two == 192 and boundary_by_cell.tolist() == [0,5952,1994,0] and population_final == 24576, 'cap aggregations')
matrices = read(new / 'execution-v1/MATRICES.json')
need(len(matrices) == 768 and len({(m['round'],m['candidate'],m['upper_cell']) for m in matrices}) == 768, 'matrix axis')
need(sum(m['new_M'][0][0] >= 1 for m in matrices) == 576, 'alpha aggregate')
result = {'schema':'hepta.root.upper32-improved-independent-review.v1', 'passed':True,
          'package_regular_files':47,'archive_entries':50,'structural_directories':3,'archive_sha256':sha(archive.read_bytes()),'package_manifest_sha256':sha((new/'PACKAGE_MANIFEST.json').read_bytes()),
          'output_content_files':32,'recorded_checks_read':6332,'candidates':192,'candidate_examples':6144,'new_npz_files':24,'matrix_records':768,
          'state_cap_feature_inf_below_two':below_two,'boundary_final_saturated_by_cell':boundary_by_cell.tolist(),'population_final_saturated':population_final,
          'preserved_execution_exit':execution['exit_code'],'preserved_execution_log_sha256':sha(log),
          'root_model_calls':0,'root_law_calls':0,'root_solver_calls':0,'root_recurrence_replays':0,'root_fixed_head_calls':0,
          'scope':'Independent byte/manifest/archive/input/output-axis/recorded-check and saved-array aggregation verification. No science relaunch, interval proof, or independent development evaluation.',
          'wall_seconds':time.perf_counter()-started, 'checker_sha256':sha(Path(__file__).read_bytes())}
out = destination/'ROOT_UPPER32_IMPROVED_CHECK.json'
need(not out.exists(), 'preserve prior root check')
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
