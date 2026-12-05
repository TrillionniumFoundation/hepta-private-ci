"""Independent, zero-RPC audit of already completed joint91 owner transactions."""
from pathlib import Path
from fractions import Fraction as Q
import copy
import gzip
import hashlib
import io
import json
import os
import re
import resource
import stat
import struct
import sys
import tarfile
import time
import traceback

OWNER = Path('/home/alex/.local/state/wsp-train64-joint91-ndu-owner-20261205-v1')
PLAN_SHA = '025dff521263aa82aea9cead6bd4b4738b21b348ca659c4ef19b651cc9371c2f'
RESULT_SHA = '87057a141354343f39924591908db462ad3a7f9dd04d446a586835f7a89b5728'
CORE = {'src/mcp/weight_semantic/policy_ndu.rs': '9997311c8bd280ef3b0040ba3d706723e7f5af120d1e1f0bdd9fae2184e44c20',
        'src/mcp/weight_semantic/policy_ndu_graph.rs': '3c7e314a1fefd69dbf6e5f42c4cff3dd0cffe722dfd8c09d97449ebe078c106f'}
checks = 0
observed = {}
archive = {}


def encoded(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(value):
    global checks
    checks += 1
    assert value, checks


def read(path, digest, limit=3*1024**2):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit)
        with os.fdopen(os.dup(fd), 'rb') as stream:
            raw = stream.read(limit+1)
        after = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        check(identity(before) == identity(after) and len(raw) == before.st_size and sha(raw) == digest)
    finally:
        os.close(fd)
    observed[str(path)] = {'bytes': len(raw), 'sha256': digest}
    return raw


def rational(x):
    e = x['binary_exponent']
    return Q(int(x['numerator_hex'], 16), x['denominator_u64']) * (Q(2**e) if e >= 0 else Q(1, 2**(-e)))


def network(raw):
    n = json.loads(raw)['network']
    x = [v for r in n['w1'] for v in r] + n['b1'] + [v for r in n['w2'] for v in r] + n['b2']
    check(len(x) == 4324)
    return struct.pack('<4324d', *x)


def top_raw(raw, wanted):
    text = raw.decode(); decoder = json.JSONDecoder(); position = 1; found = None; seen = set()
    check(text.startswith('{'))
    while True:
        while text[position].isspace(): position += 1
        if text[position] == '}': break
        key, position = decoder.raw_decode(text, position)
        check(isinstance(key, str) and key not in seen); seen.add(key)
        while text[position].isspace(): position += 1
        check(text[position] == ':'); position += 1
        while text[position].isspace(): position += 1
        start = position; _, position = decoder.raw_decode(text, position)
        if key == wanted: found = text[start:position].encode()
        while text[position].isspace(): position += 1
        if text[position] == '}': break
        check(text[position] == ','); position += 1
    check(found is not None)
    return found


def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
    os.umask(0o077)
    root = Path(sys.argv[1]); root.mkdir(mode=0o700, exist_ok=False)
    audit_plan = read(Path(sys.argv[2]),sys.argv[3],65536)
    check(sha(audit_plan) == sys.argv[3])
    audit = json.loads(audit_plan)
    for name, pin in audit['sources'].items():
        read(Path(sys.argv[2]).parent/name, pin['sha256'])
    plan_raw = read(OWNER/'PLAN.json', PLAN_SHA); plan = json.loads(plan_raw)
    result_raw = read(OWNER/'output/RESULT.json', RESULT_SHA); result = json.loads(result_raw)
    archive['original_owner_PLAN.json'] = plan_raw; archive['original_owner_RESULT.json'] = result_raw
    check(result['status'] == 'COMPARISON_COMPLETED' and result['ndu_owner_qualified'] is False)
    failures = [x for x in result['checks'] if not x['passed']]
    check([x['name'] for x in failures] == ['half_00_31_world_quality_exact_prior_reader', 'half_32_63_world_quality_exact_prior_reader'])
    check(all(x.get('quality_gate') is True for x in failures))
    check(result['complete_64_worlds'] and result['whole_artifact_inverse_both_halves']
          and result['final_source_input_binary_readback'] and result['rpc_count'] == 4)
    check(result['cleanup']['reaped'] and result['cleanup']['returncode'] == 0 and not result['cleanup']['errors'])
    for name, pin in plan['execution_sources'].items(): read(OWNER/name, pin['sha256'])
    inputs = {n: read(OWNER/'inputs'/n, p['sha256']) for n, p in plan['inputs'].items()}
    read(OWNER/'inputs/INPUT_MANIFEST.json', plan['input_manifest_sha256'])
    manifest_raw = read(Path(plan['source_manifest_path']), plan['source_manifest_sha256'])
    manifest = json.loads(manifest_raw)
    for name, pin in manifest.items(): read(Path(plan['source_root'])/name, pin['sha256'])
    for name, digest in CORE.items():
        check(manifest[name]['sha256'] == digest)
        archive['source/'+Path(name).name] = read(Path(plan['source_root'])/name, digest)
    owner_source = read(Path(plan['source_root'])/'src/mcp/weight_policy.rs',manifest['src/mcp/weight_policy.rs']['sha256']).decode()
    block = owner_source.split('const SOURCES:',1)[1].split('\n];',1)[0]
    names = re.findall(r'"((?:src/|qualification/)[^"]+|Cargo\.lock)"',block)
    check(len(names) == len(set(names)) == 27)
    identity = hashlib.sha256(b'hepta.policy-delta-guard-source.v1\0')
    for name in names:
        data = read(Path(plan['source_root'])/name,manifest[name]['sha256']); label = name.encode()
        identity.update(struct.pack('<Q',len(label))+label+struct.pack('<Q',len(data))+data)
    check(identity.hexdigest() == plan['implementation_sha256'])
    read(Path(plan['binary_path']), plan['binary_sha256'], 128*1024**2)
    build = json.loads(read(Path(plan['build_result_path']), plan['build_result_sha256']))
    check(build['status'] == 'PASS' and build['source_unchanged'] and build['binary']['sha256'] == plan['binary_sha256'])
    prior = json.loads(inputs['prior_native_RESULT.json'])
    check(prior['native_quality_qualified'] and prior['joint_finite_TRAIN_reference_qualified'])
    before_words, after_words = network(inputs['trained.json']), network(inputs['candidate.json'])
    changes = [i for i in range(4324) if before_words[8*i:8*i+8] != after_words[8*i:8*i+8]]
    check(len(changes) == 91 and set(changes) <= (set(range(4128,4272)) | {4320,4321,4322}))
    before_model, after_model = json.loads(inputs['trained.json']), json.loads(inputs['candidate.json'])
    before_model.pop('network'); after_model.pop('network'); check(before_model == after_model)
    delta = [Q(b)-Q(a) for a,b in zip(struct.unpack('<4324d',before_words),struct.unpack('<4324d',after_words))]
    check(sum(map(abs,delta)) <= 128 and max(map(abs,delta)) <= 16 and sum(x*x for x in delta) <= 128**2)
    pairs = [x for x in prior['calls'] if x['kind'] == 'ndu']
    check(len(pairs) == 32 and [x['ordinals'] for x in pairs] == [[2*i, 2*i+1] for i in range(32)])
    for pair in pairs:
        spent = 0
        for ordinal in pair['ordinals']:
            row = prior['worlds'][ordinal]['ndu_native_quality']; cap = min(65536, 131072-spent)
            check(row['maximum_augmented_states'] == cap and row['augmented_states'] <= cap)
            spent += row['augmented_states']
    check(len(result['roundtrips']) == len(plan['halves']) == 2)
    all_worlds = []; metadata_differences = []; identities = []
    for half_index, (h, receipt) in enumerate(zip(plan['halves'], result['roundtrips'])):
        label = h['label']; check(receipt['label'] == label and receipt['ordinals'] == h['ordinals'])
        check(h['ordinals'] == list(range(32*half_index,32*(half_index+1))))
        request_raw = read(OWNER/'output'/(label+'.request.json'), h['typed_request_sha256'])
        check(len(request_raw) == h['typed_request_bytes'] <= 3*1024**2)
        request = json.loads(request_raw)
        check(request['candidate_checkpoint_json'].encode() == inputs['candidate.json']
              and request['checkpoint_json'].encode() == inputs['trained.json']
              and request['environment_reference']['packet_json'].encode() == inputs['environment.json'])
        check(request['expected_implementation_sha256'] == plan['implementation_sha256']
              and request['profile'] == 'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1')
        check(request['declared_edit_cost'] == request['minimum_net_gain'] == 0 and request['maximum_update_l2_norm'] == 128)
        check([w['public_json'].encode() for w in request['worlds']] == [inputs['world_%02d.json'%i] for i in h['ordinals']])
        response_raw = read(OWNER/'output'/(label+'.response.json'), receipt['response_sha256'])
        response = json.loads(response_raw); quality = response['quality']
        check(quality == receipt['quality'] and response['accepted'] is True and receipt['accepted'] is True)
        check(response['profile'] == request['profile'] and response['implementation_sha256'] == plan['implementation_sha256'])
        check(response['quality_error'] is None and response['restoration_error'] is None
              and response['current_durable_completion'] and response['restored_original_bytes'])
        check(not response['incumbent_adoption'] and not response['production_eligible'])
        check(quality['complete_requested_cohort_evaluated'] and quality['worlds_requested'] == quality['worlds_checked'] == 32)
        check(len(quality['worlds']) == 32)
        check(quality['accepted'] and quality['full_requested_cohort_qualified']
              and quality['all_augmented_state_cost_only_ndu_noninferiority'])
        spent = 0; native_count = 0
        for ordinal, actual in zip(h['ordinals'], quality['worlds']):
            expected = copy.deepcopy(prior['worlds'][ordinal]['ndu_native_quality'])
            cap = min(65536, 131072-spent)
            check(actual['maximum_augmented_states'] == cap and actual['augmented_states'] <= cap)
            if cap != expected['maximum_augmented_states']:
                metadata_differences.append({'ordinal': ordinal, 'old_pair_limit': expected['maximum_augmented_states'], 'half_limit': cap})
            expected['maximum_augmented_states'] = cap
            check(actual == expected)
            check(actual['all_augmented_states']['strict_negative'] == actual['all_augmented_states']['unresolved'] == 0)
            check(actual['zero_cost_states']['strict_negative'] == actual['zero_cost_states']['unresolved'] == 0)
            spent += actual['augmented_states']; native_count += actual['native_states']; all_worlds.append(actual)
        check(spent == h['augmented_states'] == quality['augmented_states_checked'] <= 131072)
        check(native_count == h['native_states'] == quality['states_enumerated'])
        mean = [sum(rational(w['root_cost_only_ndu_gain'][side]) for w in quality['worlds'])/32 for side in ['lo','hi']]
        check(mean == [rational(quality['uniform_cohort_mean_cost_only_ndu_gain'][side]) for side in ['lo','hi']] and mean[0] > 0)
        check(mean == [rational(quality['uniform_cohort_mean_net_gain'][side]) for side in ['lo','hi']])
        source = read(Path(request['path']), response['source_sha256'])
        header_length = struct.unpack('<Q', source[:8])[0]; header = json.loads(source[8:8+header_length])
        check(header['__metadata__']['original_checkpoint_json'].encode() == inputs['trained.json'])
        check(source[8+header_length:] == network(inputs['trained.json']))
        for kind, expected in [('candidate', source[:8+header_length]+network(inputs['candidate.json'])), ('restoration', source)]:
            path = Path(response[kind]['artifact_path'])
            check(path.resolve(strict=True).is_relative_to((OWNER/'output/state').resolve()))
            check(read(path, sha(expected)) == expected)
        journal_id = response['journal_id']; check(journal_id == 'wgj1_'+response['intent_sha256'])
        journal = OWNER/'output/state/weight-guard-journal-v1'/journal_id
        intent = read(journal/'intent.json', response['intent_sha256'])
        completion_raw = read(journal/'completion.json', response['completion_sha256'])
        completion = json.loads(completion_raw)
        check(completion['journal_id'] == journal_id and completion['intent_sha256'] == response['intent_sha256'])
        check(completion['semantic_sha256'] == response['semantic_sha256'] == sha(top_raw(completion_raw,'semantic_result')))
        check(completion['semantic_result']['quality'] == quality and completion['semantic_result']['accepted'] is True)
        for suffix, raw in [('request.json',request_raw),('response.json',response_raw),('intent.json',intent),('completion.json',completion_raw)]:
            archive[label+'.'+suffix] = raw
        identities.append({'label':label,'journal_id':journal_id,'intent_sha256':sha(intent),'completion_sha256':sha(completion_raw),
                           'accepted':True,'complete_inverse_verified':True,'native_states':native_count,'augmented_states':spent})
    check(len(metadata_differences) == 21 and len(all_worlds) == 64)
    check(sum(w['native_states'] for w in all_worlds) == 29215 and sum(w['augmented_states'] for w in all_worlds) == 199931)
    mean64 = [sum(rational(w['root_cost_only_ndu_gain'][side]) for w in all_worlds)/64 for side in ['lo','hi']]
    check(mean64 == list(map(Q,prior['ndu_mean_gain'])) == list(map(Q,result['exact_uniform_64_world_mean'])))
    # Re-read every observed file after all checks; this never reruns a transaction.
    first = dict(observed)
    for name, pin in first.items(): read(Path(name),pin['sha256'],max(pin['bytes'],3*1024**2))
    check(Path(sys.argv[2]).read_bytes() == audit_plan)
    manifest_bytes = encoded(first)
    (root/'READBACK_MANIFEST.json').write_bytes(manifest_bytes)
    archive['prior_native_RESULT.json'] = inputs['prior_native_RESULT.json']
    archive['JOINT91_PATCH.json'] = inputs['JOINT91_PATCH.json']
    bundle = io.BytesIO()
    with tarfile.open(fileobj=bundle,mode='w') as tar:
        for name, raw in sorted(archive.items()):
            item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600;item.mtime=0;tar.addfile(item,io.BytesIO(raw))
    compressed=gzip.compress(bundle.getvalue(),mtime=0);(root/'RETAINED_EVIDENCE.tar.gz').write_bytes(compressed)
    report={'status':'PASS','scope':'Read-only source-derived metadata correction; original harness false is preserved',
            'original_owner_plan_sha256':PLAN_SHA,'original_owner_result_sha256':RESULT_SHA,
            'audit_plan_sha256':sha(audit_plan),'checks':checks,'metadata_differences':metadata_differences,
            'two_fixed_native_transactions_qualified':True,'transactions':identities,
            'complete_native_states':29215,'complete_augmented_states':199931,
            'mean_exact':[str(x) for x in mean64],'mean_display':[float(x) for x in mean64],
            'new_rpc_calls':0,'new_forward_calls':0,'new_optimizer_calls':0,'new_draws':0,'live_adoption':False,
            'readback_manifest_sha256':sha(manifest_bytes),'evidence_archive_bytes':len(compressed),
            'evidence_archive_sha256':sha(compressed),'wall_seconds':time.monotonic()-started}
    (root/'RESULT.json').write_bytes(encoded(report));print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    try:
        main()
    except BaseException as error:
        failure={'status':'FAIL','checks_before_failure':checks,'error':repr(error),'traceback':traceback.format_exc(),
                 'new_rpc_calls':0,'new_forward_calls':0,'original_owner_result_sha256':RESULT_SHA}
        root=Path(sys.argv[1])
        if root.exists() and not (root/'RESULT.json').exists():
            (root/'RESULT.json').write_bytes(encoded(failure))
        print(json.dumps(failure,sort_keys=True))
        raise
