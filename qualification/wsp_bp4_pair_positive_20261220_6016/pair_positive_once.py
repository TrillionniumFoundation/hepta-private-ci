"""One exact BP4 ordered-pair witness check. No model or transcendental calls."""
import sys
sys.stderr.write('PAIR_POSITIVE_ENTRY\n'); sys.stderr.flush()
import os, resource, signal, time
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
signal.alarm(15)
from pathlib import Path
from fractions import Fraction as F
import hashlib, json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'pair_positive_execution_v1'
OUT.mkdir(mode=0o700)
start_wall = time.monotonic(); start_cpu = time.process_time()
protocol_bytes = (ROOT / 'PAIR_POSITIVE_PROTOCOL.json').read_bytes()
assert len(sys.argv) == 2 and hashlib.sha256(protocol_bytes).hexdigest() == sys.argv[1]
protocol = json.loads(protocol_bytes)
assert protocol['scientific_key'] == 'wsp601614-bp4-global-pair-positive-witness-20261220-v1'
def verify():
    for row in protocol['inputs']:
        b = (ROOT / row['path']).read_bytes()
        assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256']
verify()
def save(name, obj):
    data = (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode()
    assert len(data) <= 4194304
    with (OUT / name).open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
save('CLAIM.json', {'scientific_key':protocol['scientific_key'],
     'protocol_sha256':sys.argv[1], 'pid':os.getpid(), 'automatic_retry':False,
     'actual_model_optimizer_transcendental_native_calls':0})
raw = (ROOT / 'restored/BP4.safetensors').read_bytes()
header_length = int.from_bytes(raw[:8], 'little')
header = json.loads(raw[8:8+header_length])
data = raw[8+header_length:]
assert len(data) == 17296
assert header['network.w2'] == {'data_offsets':[16512,17280],'dtype':'F32','shape':[4,48]}
assert header['network.b2'] == {'data_offsets':[17280,17296],'dtype':'F32','shape':[4]}
def f32(word):
    v = int.from_bytes(word, 'little'); e = (v >> 23) & 255; f = v & 0x7fffff
    assert e != 255
    m, power = (f, -149) if e == 0 else ((1 << 23) + f, e - 150)
    q = F(m * (1 << power), 1) if power >= 0 else F(m, 1 << -power)
    return -q if v >> 31 else q
head_raw = data[16512:17296]
words = [f32(head_raw[i:i+4]) for i in range(0, len(head_raw), 4)]
assert len(words) == 196
weights = [words[i*48:(i+1)*48] for i in range(4)]
bias = words[192:196]
zero = [F(0)]*48
qweights = [zero, *weights[:3], zero, zero]
qbias = [F(0), *bias[:3], F(0), F(0)]
signs = [0, 0, 0, 0, -1, 1]
delta, gamma = weights[3], bias[3]
D = sum(map(abs, delta), F(0))
assert abs(gamma) + D == F(8165863721, 1073741824) < 8 < 700
def sign(x): return 1 if x > 0 else -1 if x < 0 else 0
def dot(a, b): return sum((x*y for x,y in zip(a,b)), F(0))
results = []; kinds = {'linear':0,'terminal':0,'mixed':0}
for a in range(6):
    for b in range(6):
        if a == b: continue
        alpha = qbias[a] - qbias[b]
        beta = [x-y for x,y in zip(qweights[a],qweights[b])]
        c = signs[a] - signs[b]
        S = sum(map(abs, beta), F(0))
        kind = 'linear' if c == 0 else 'terminal' if a in (0,4,5) and b in (0,4,5) else 'mixed'
        kinds[kind] += 1
        M = alpha + S - abs(c)
        epsilon = None; h = None; lower = None; logit_signed = None
        if kind == 'terminal':
            assert alpha == 0
            sigma = sign(c); M = sigma*gamma + D
            if M > 0:
                epsilon = min(F(1,2), M/(2*D)) if D else F(1,2)
                h = [(1-epsilon)*sigma*sign(v) for v in delta]
                logit_signed = sigma*(gamma+dot(delta,h))
                assert logit_signed == M - epsilon*D > 0
                lower = abs(c)*logit_signed/(2+logit_signed)
        elif M > 0:
            epsilon = min(F(1,2), M/(2*S)) if S else F(1,2)
            h = [(1-epsilon)*sign(v) for v in beta]
            lower = alpha + dot(beta,h) - abs(c)
            assert lower == M - epsilon*S > 0
        found = h is not None
        if found:
            assert all(-1 < v < 1 for v in h) and lower > 0
        results.append({'a':a,'b':b,'kind':kind,'positive_witness':found,
            'simple_sufficient_margin_exact':str(M),
            'epsilon_exact':str(epsilon) if epsilon is not None else None,
            'h_exact':[str(v) for v in h] if h is not None else None,
            'score_difference_lower_exact':str(lower) if lower is not None else None,
            'signed_B_logit_exact':str(logit_signed) if logit_signed is not None else None,
            'failure_is_infeasibility':False})
assert len(results) == 30 and kinds == {'linear':12,'terminal':6,'mixed':12}
verify()
completed = all(x['positive_witness'] for x in results)
save('RESULT.json', {'schema':'hepta.bp4-global-pair-positive-witness.v1',
     'completed':True,'all30_pairs_have_strict_positive_interior_witness':completed,
     'zero_threshold_single_pair_global_upper_exclusion_cannot_succeed':completed,
     'positive_count':sum(x['positive_witness'] for x in results), 'kinds':kinds,
     'head_f32_words':196,'head_raw_sha256':hashlib.sha256(head_raw).hexdigest(),
     'Belief_L1_with_bias_exact':str(abs(gamma)+D),'pairs':results,
     'actual_model_head_native_Actor_DP_optimizer_transcendental_calls':0,
     'exact_score_bound_constructions':30,'new_parameter_candidates':0,
     'original_global30_upper_bound_worker_executed':False,
     'all_inputs_unchanged':True,'worker_CPU_seconds':time.process_time()-start_cpu,
     'worker_wall_seconds':time.monotonic()-start_wall,
     'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
     'scope':'Independent ideal per-pair interior witnesses, not common h/shared weights/actual FP/NDU.'})
signal.alarm(0)
print(json.dumps({'completed':True,'positive_pairs':sum(x['positive_witness'] for x in results),
                  'all30':completed,'output':str(OUT/'RESULT.json')}))
