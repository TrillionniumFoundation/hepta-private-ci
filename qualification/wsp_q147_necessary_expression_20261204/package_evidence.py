"""Package existing, fixed Q147 evidence; no solves, draws or model forwards."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import struct
import tarfile

OLD = Path('/home/qian-qi/work/wsp-fit53-q147-feasibility-20261204-v1')
REC = Path('/home/qian-qi/work/wsp-fit53-q147-resource-recovery-20261204-v1')
OUT = Path('/home/qian-qi/work/wsp-fit53-q147-proof-package-20261204-v1')
FIXED = Path('/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()+b'\n'


def read_pin(p):
    b = Path(p['path']).read_bytes()
    assert sha(b) == p['sha256'] and len(b) == p['bytes']
    return b


def main():
    OUT.mkdir(exist_ok=False)
    files = {}
    for root, prefix in ((OLD, 'original'), (REC, 'recovery')):
        for name in (('PROTOCOL.json', 'output_v1/RESULT.json', 'output_v1/SUMMARY.json', 'output_v1/STARTED.json')
                     if root == OLD else ('SUPPLEMENT_PROTOCOL.json', 'TERMINAL_Q_ONLY_IMPOSSIBILITY.json.gz')):
            files[prefix+'/'+name] = (root/name).read_bytes()
    original = json.loads(files['original/PROTOCOL.json'])
    supplement = json.loads(files['recovery/SUPPLEMENT_PROTOCOL.json'])
    assert sha(files['original/PROTOCOL.json']) == '1b969f1c65247dc6742ca9182c71d56205809bc7997d169982233163cd5f2089'
    assert sha(files['recovery/SUPPLEMENT_PROTOCOL.json']) == '6c2fc58273e975b936ced2b2740e025a7180d979e0066a862856ded4d352ba0d'
    for rel, expected in original['source_sha256'].items():
        raw = (OLD/rel).read_bytes(); assert sha(raw) == expected
        files['original/source/'+rel] = raw
    for rel, expected in supplement['source_sha256'].items():
        raw = (REC/rel).read_bytes(); assert sha(raw) == expected
        files['recovery/source/'+rel] = raw
    for directory in ('build', 'build_attempt_01', 'build_attempt_02', 'build_attempt_03'):
        for p in sorted((OLD/directory).rglob('*')):
            if p.is_file(): files['original/'+str(p.relative_to(OLD))] = p.read_bytes()
    for p in sorted((OLD/'output_v1').glob('batch_*.call.json')):
        files['original/'+str(p.relative_to(OLD))] = p.read_bytes()
    certificates = {}
    selected = set()
    for case in ('trained_b', 'compiled_b'):
        for p in sorted((REC/(case+'_worker')).iterdir()):
            if p.is_file(): files['recovery/'+str(p.relative_to(REC))] = p.read_bytes()
        certificates[case] = json.loads(files['recovery/'+case+'_worker/EXACT_VERIFICATION.json'])
        selected.update(w['semantic_context']['hidden_id'] for w in certificates[case]['witness_rows'] if w['semantic_context'])
    hidden = json.loads(gzip.decompress(read_pin(supplement['hidden_words'])))
    model = json.loads(read_pin(original['baseline_checkpoint']))
    q_words = [float(x) for a in range(3) for x in model['network']['w2'][a]+[model['network']['b2'][a]]]
    assert len(q_words) == 147
    results = json.loads(read_pin(original['fixed64_results']))
    calls = {(c['batch'], c['model']): c for c in results['native_calls']}
    schedules = json.loads(read_pin(original['fixed64_schedules']))['worlds']
    locations = {(w['domain'], w['ordinal']): (i//2, i%2) for i, w in enumerate(schedules)}
    by_batch = {}
    for hid in sorted(selected):
        row = hidden[hid]
        batch, wi = locations[(row['domain'], row['ordinal'])]
        by_batch.setdefault(batch, []).append((hid, wi, row))
    bindings = {}
    for batch, subset in by_batch.items():
        responses = {c: json.loads(read_pin(calls[(batch, label)]['response']))
                     for c, label in [('trained_b','trained_q_trained_b'),('compiled_b','trained_q_compiled_b')]}
        for hid, wi, metadata in subset:
            copied = dict(metadata)
            copied['native_cases'] = {}
            for c, label in [('trained_b','trained_q_trained_b'),('compiled_b','trained_q_compiled_b')]:
                world = responses[c]['worlds'][wi]
                row = world['rows'][metadata['state']]
                assert row['state_sha256'] == metadata['state_sha256']
                copied['native_cases'][c] = {
                    'response': calls[(batch,label)]['response'],
                    'candidate_sha256': responses[c]['candidate_sha256'],
                    'public_sha256': world['public_sha256'],
                    'state_key_hex': row['state_key_hex'], 'legal': row['legal'],
                    'scores_hex': row['candidate_scores_f64_le_hex']}
            bindings[str(hid)] = copied
    proof_inputs = {
        'schema': 'hepta-q147-portable-proof-inputs-v1',
        'baseline_checkpoint': original['baseline_checkpoint'],
        'compiled_b_checkpoint': original['compiled_b_checkpoint'],
        'environment_reference': original['environment_reference'],
        'q147_anchor_f64_le_hex': struct.pack('<147d', *q_words).hex(),
        'q147_anchor_sha256': sha(struct.pack('<147d', *q_words)),
        'hidden_subset': bindings,
        'original_hidden_matrix': supplement['hidden_words'],
        'private_full_checkpoint_and_matrix_exported': False,
        'new_draws': 0, 'new_model_forwards': 0, 'new_solver_calls': 0,
        'dual_proposals': {c: {'sha256': sha(files['recovery/'+c+'_worker/dual.npy']),
                              'bytes': len(files['recovery/'+c+'_worker/dual.npy'])} for c in certificates},
        'certificate_scope': 'Bounded fixed-encoder fixed-B local epsilon-optimal action conditions; not root improvement impossibility.',
        'independent_probability_reimplementation': False}
    files['PROOF_INPUTS.json'] = encode(proof_inputs)
    owner_files = []
    for root in (OLD/'output_v1', REC):
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.name.startswith('.') or '__pycache__' in p.parts:
                continue
            b = p.read_bytes()
            owner_files.append({'path': str(p), 'bytes': len(b), 'sha256': sha(b)})
    files['OWNER_INPUT_MANIFEST.json'] = encode({'schema': 'hepta-q147-owner-files-v1', 'files': owner_files})
    manifest = {name: {'bytes': len(raw), 'sha256': sha(raw)} for name, raw in sorted(files.items())}
    files['MEMBERS.json'] = encode({'schema':'hepta-q147-evidence-archive-members-v1','files':manifest})
    with io.BytesIO() as memory:
        with tarfile.open(fileobj=memory, mode='w') as tar:
            for name, raw in sorted(files.items()):
                entry = tarfile.TarInfo(name); entry.size=len(raw); entry.mtime=0; entry.mode=0o644
                tar.addfile(entry, io.BytesIO(raw))
        archive = gzip.compress(memory.getvalue(), mtime=0)
    path = OUT/'q147_evidence.tar.gz'
    path.write_bytes(archive)
    record={'path':str(path),'bytes':len(archive),'sha256':sha(archive),'members':len(files),
            'selected_hidden_rows':len(bindings),
            'certificate_sha256':{c:sha(files['recovery/'+c+'_worker/EXACT_VERIFICATION.json']) for c in certificates}}
    (OUT/'PACKAGED.json').write_bytes(encode(record))
    print(json.dumps(record))


if __name__ == '__main__':
    if __import__('sys').flags.optimize: raise SystemExit('run without -O')
    main()
