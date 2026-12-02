"""Independent stored-certificate GPI2 peer. No producer import/RN/solver/DP."""
import argparse
import copy
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(spec):
    b = Path(spec['path']).read_bytes()
    need(len(b) == spec['bytes'] and sha(b) == spec['sha256'], 'complete input pin: '+spec['path'])
    return b


def pack(v):
    return {'numerator_hex': format(v.numerator, 'x'), 'denominator_hex': format(v.denominator, 'x')}


def frac(x):
    return F(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))


def exact(x):
    need(type(x) in (float, int) and math.isfinite(x), 'finite scalar')
    return F.from_float(float(x))


def word(v):
    return struct.unpack('<Q', struct.pack('<d', float(v)))[0]


def number(w):
    v = struct.unpack('<d', struct.pack('<Q', w))[0]
    need(math.isfinite(v), 'finite word')
    return v


def typed(x):
    if type(x) is float:
        return ['f64', word(x)]
    if type(x) is list:
        return ['list', [typed(v) for v in x]]
    if type(x) is dict:
        return ['dict', [(k, typed(x[k])) for k in sorted(x)]]
    need(x is None or type(x) in (str, int, bool), 'typed JSON')
    return [type(x).__name__, x]


def protected(model):
    m = copy.deepcopy(model)
    for a in range(3):
        m['network']['w2'][a] = m['network']['b2'][a] = None
    return typed(m)


def head(m):
    n = m['network']
    need(len(n['w2']) == len(n['b2']) == 4 and all(len(row) == 48 for row in n['w2']), 'four H49 heads')
    return [float(x) for a in range(4) for x in n['w2'][a]+[n['b2'][a]]]


def save(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()+b'\n'
    with path.open('xb') as f:
        f.write(raw)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def verify(p, work, guard):
    protocol = json.loads(read(p['producer_protocol']))
    result = json.loads(read(p['producer_result']))
    need(result['source'] == protocol['source'] == p['producer_source'], 'same actual producer source')
    read(p['producer_source'])
    need(result['protocol_sha256'] == p['producer_protocol']['sha256'] and result['status'] == 'PASS', 'actual producer pass identity')
    need(result['work']['new_candidate_RN']['full_rows_completed'] == 26064, 'complete reused RN receipt')
    for spec in protocol['inputs'].values():
        read(spec)
    inputs = protocol['inputs']
    with zipfile.ZipFile(io.BytesIO(read(inputs['anchor_archive']))) as z:
        anchor_raw = z.read('ORIGINAL_KEEP.MODEL.json')
    current_raw = read(inputs['current_model'])
    need(sha(anchor_raw) == result['anchor_sha256'] == 'cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b', 'anchor bytes')
    need(sha(current_raw) == result['parent_sha256'] == '0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e', 'current bytes')
    need(current_raw == read(inputs['recovery_candidate'])+b'\n', 'exact restored original current')
    actual = Path(p['producer_result']['path']).parent
    def output(name, spec):
        return read({'path': str(actual/name), 'bytes': spec['bytes'], 'sha256': spec['sha256']})
    candidate_raw = output('CANDIDATE.private.MODEL.json', result['candidate'])
    anchor, current, candidate = [json.loads(b) for b in (anchor_raw, current_raw, candidate_raw)]
    need(protected(anchor) == protected(current) == protected(candidate), 'all non-Q typed model fields identical')
    ah, ch, nh = [head(m) for m in (anchor, current, candidate)]
    need([word(v) for v in ah[147:]] == [word(v) for v in ch[147:]] == [word(v) for v in nh[147:]], 'B49 words identical')
    aq, cq, nq = [[exact(v) for v in h[:147]] for h in (ah, ch, nh)]
    delta = [a-b for a, b in zip(nq, cq)]
    d0 = [a-b for a, b in zip(nq, aq)]
    R2, D2, P = sum((x*x for x in aq), F())/4, sum((x*x for x in d0), F()), sum((x*x for x in delta), F())/2
    gates = result['stored_exact_gates']
    need(0 < R2 < 1 and D2 <= R2 and R2 == frac(gates['anchor_radius_squared']) and D2 == frac(gates['anchor_distance_squared']['exact']), 'exact anchor ball')
    need(2*P == frac(gates['step_squared']['exact']), 'current step objective')
    constraints = json.loads(output('CONSTRAINTS.private.json', result['constraints']))
    rows = [(tuple(frac(v) for v in r['a']), frac(r['inner'])) for r in constraints['rows']]
    need(len(rows) == 3216 and len(constraints['memberships']) == 3694, 'complete prior fixed dimensions')
    slacks = []
    for row, rhs in rows:
        guard(); need(len(row) == 147, 'row dimension')
        slacks.append(sum((a*x for a, x in zip(row, delta) if a and x), F())-rhs)
    need(min(slacks) >= 0 and min(slacks) == frac(gates['minimum_inner_slack']['exact']), 'every exact stored INNER')
    work['exact_INNER_rows'] = len(rows)
    old = json.loads(read(inputs['values']))['worlds']
    fpins = result['values_files']
    summary_by_world = {v['world']: v for v in result['worlds']}
    factor, eta, margin = (1+F(1, 2**53))**11, F(1, 2**1074), F(1, 2**30)
    re_rows, re_members, dedup, world_summaries, trace = [], [], {}, [], bytearray()
    total_positive, total_negative, total_flip = 0, 0, 0
    for spec, previous, vp in zip(protocol['worlds'], old, fpins):
        guard()
        need(spec['world'] == previous['id'] == vp['world'], 'world sequence')
        b = read(spec)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            need(len(z.namelist()) == len(set(z.namelist())), 'unique ZIP members')
            files = {name: z.read(name) for name in z.namelist()}
        member_map = json.loads(files['MEMBER_SHA256.json'])
        need(set(files) == set(member_map)|{'MEMBER_SHA256.json'}, 'complete original member inventory')
        for name, pin in member_map.items():
            need(pin == {'bytes': len(files[name]), 'sha256': sha(files[name])}, 'member pin')
        g = json.loads(files['GRAPH.json'])
        v = json.loads(output(spec['world']+'.VALUES.private.json', vp))
        n, root = len(g['states']), g['initial']
        need(n == spec['states'] and sorted(g['order']) == list(range(n)), 'DAG full state set')
        need(v['world'] == spec['world'] and v['graph_sha256'] == sha(files['GRAPH.json']) and v['H_sha256'] == sha(files['ORIGINAL_H.f64le']), 'stored values bind graph and H')
        rank = {s: i for i, s in enumerate(g['order'])}
        edges = [[[(exact(pr), child, exact(fee)) for pr, child, fee in row] for row in state] for state in g['edges']]
        need(len(edges) == n and all(len(er) == 3 for er in edges), 'three-action edges')
        need(all(pr >= 0 and fee >= 0 and 0 <= child < n and rank[child] > rank[s] for s, ers in enumerate(edges) for es in ers for pr, child, fee in es), 'positive DAG order')
        h = [tuple(exact(x) for x in struct.unpack_from('<49d', files['ORIGINAL_H.f64le'], 392*s)) for s in range(n)]
        scores = [list(struct.unpack_from('<6Q', files['ORIGINAL_KEEP_scores.f64le'], 48*s)) for s in range(n)]
        need(all(row[-1] == 1 and max(map(abs, row)) <= 1 for row in h), 'H49 rounding domain')
        cv, cg, cf = [[frac(x) for x in previous[k]] for k in ('candidate_values', 'candidate_gross', 'candidate_fees')]
        nv, ng, nf = [[frac(x) for x in v[k]] for k in ('candidate_values', 'candidate_gross', 'candidate_fees')]
        need([frac(x) for x in v['floor']] == cv and v['current_actions'] == previous['candidate_actions'], 'fixed all-state current floor')
        need(all(len(x) == n for x in (cv,cg,cf,nv,ng,nf,v['candidate_actions'],v['candidate_q_words'],v['safe_actions'],v['witness'],v['fixed_B_covers'])), 'full vectors')
        def action_value(s, a, values):
            if a in (0,4,5):
                return exact(g['terminal'][s][a])
            return sum((pr*(values[c]-fee) for pr,c,fee in edges[s][a-1]), F())
        for s in range(n):
            if s % 128 == 0: guard()
            mask = g['masks'][s]
            need(len(mask) == 6 and all(type(x) is bool for x in mask), 'boolean mask')
            legal = [a for a in range(6) if mask[a]]
            fixed = min((a for a in (0,4,5) if mask[a]), key=lambda a:(-number(scores[s][a]),a))
            cover = sorted([fixed]+[a for a in (1,2,3) if mask[a]])
            safe = [a for a in legal if action_value(s,a,cv) >= cv[s]]
            target = spec['world'] == 'OOD_007' and s == 532
            witness = 2 if target else previous['candidate_actions'][s]
            need(v['fixed_B_covers'][s] == cover and v['safe_actions'][s] == safe and v['witness'][s] == witness and witness in safe and witness in cover, 'all witnesses/safe sets and fixed-B cover')
            compared = [a for a in legal if a != witness] if target else [a for a in cover if a not in safe]
            cache = {}
            def form(a):
                if a in cache: return cache[a]
                coefficients = [F()]*147
                if a in (1,2,3):
                    off = (a-1)*49
                    coefficients[off:off+49] = h[s]
                    mean = sum((u*t for u,t in zip(h[s], cq[off:off+49])), F())
                    error = (factor-1)*sum((abs(u)*(abs(t)+1) for u,t in zip(h[s],aq[off:off+49])), F())+49*eta*factor
                else: mean,error = exact(number(scores[s][a])),F()
                cache[a] = (coefficients,mean,error)
                return cache[a]
            if compared:
                wa, wm, we = form(witness)
                for other in compared:
                    ba, bm, be = form(other)
                    co = tuple(a-b for a,b in zip(wa,ba)); rhs = bm-wm+we+be+margin
                    key = (co,rhs)
                    if key not in dedup:
                        dedup[key] = len(re_rows); re_rows.append(key)
                    re_members.append({'world':spec['world'],'state':s,'witness':witness,'other':other,'row':dedup[key],'reason':'TARGET_READ_BEATS_ALL_LEGAL' if target else 'UNSAFE_BELOW_CURRENT_WITNESS'})
            old_words = scores[s].copy(); old_words[1:4] = [int(x,16) for x in previous['candidate_q_words'][s]]
            qwords = [int(x,16) for x in v['candidate_q_words'][s]]
            need(len(qwords) == 3, 'three stored candidate RN scores')
            new_words = scores[s].copy(); new_words[1:4] = qwords
            oa, na = previous['candidate_actions'][s], v['candidate_actions'][s]
            need(min(legal,key=lambda a:(-number(old_words[a]),a)) == oa and min(legal,key=lambda a:(-number(new_words[a]),a)) == na and na in safe, 'stored RN first-index argmax and safe selection')
            if target: need(na == 2, 'actual READ target')
            trace.extend(struct.pack('<4Q',*qwords,na))
            for a, vals, gross, fee in ((oa,cv,cg,cf),(na,nv,ng,nf)):
                need(vals[s] == action_value(s,a,vals) and vals[s] == gross[s]-fee[s], 'stored net Bellman and G-C')
                if a in (0,4,5):
                    need(gross[s] == exact(g['terminal'][s][a]) and fee[s] == 0, 'terminal gross/fee')
                else:
                    need(gross[s] == sum((pr*gross[c] for pr,c,f in edges[s][a-1]),F()), 'stored gross Bellman')
                    need(fee[s] == sum((pr*(fee[c]+f) for pr,c,f in edges[s][a-1]),F()), 'stored fee Bellman')
                work['stored_policy_state_equations'] += 1
                work['stored_gross_fee_equations'] += 2
            need(nv[s] >= cv[s], 'all current-state floors preserved')
            work['states'] += 1
        gains = [a-b for a,b in zip(nv,cv)]
        positives, negatives = sum(x>0 for x in gains), sum(x<0 for x in gains)
        flips = sum(a!=b for a,b in zip(v['candidate_actions'],previous['candidate_actions']))
        item = {'world':spec['world'],'positive_states':positives,'negative_states':negatives,'action_changes':flips,
                'root_gain':pack(gains[root]),'root_gross_gain':pack(ng[root]-cg[root]),'root_fee_gain':pack(nf[root]-cf[root])}
        expected = summary_by_world[spec['world']]['relative_to_current']
        need(frac(expected['root_gain']['exact']) == gains[root] and frac(expected['root_gross_gain']['exact']) == ng[root]-cg[root] and frac(expected['root_fee_gain']['exact']) == nf[root]-cf[root], 'exact reported root decomposition')
        need((expected['positive_states'],expected['negative_states'],expected['action_changes']) == (positives,negatives,flips), 'reported all-state counts')
        total_positive+=positives; total_negative+=negatives; total_flip+=flips
        world_summaries.append(item)
    need(re_rows == rows and re_members == constraints['memberships'], 'all3216 original input-bound INNER rows and3694 memberships reconstructed')
    need(len(world_summaries) == 16 and work['states'] == 8688, 'complete 16 dev graph set')
    need(bytes(trace) == read(p['RN_trace']), 'stored independent value files match all26064 producer RN trace words')
    work['stored_RN_trace_words_matched'] = 26064
    work['constraint_memberships_bound'] = len(re_members)
    rawA = b''.join(struct.pack('<147d',*[float(x) for x in co]) for co,rhs in rows)
    rawb = bytearray()
    for co,rhs in rows:
        v = rhs+F(1,2**36); x=float(v)
        if exact(x)<v:x=math.nextafter(x,math.inf)
        rawb.extend(struct.pack('<d',x))
    need(rawA == output('A.f64le',result['A']) and bytes(rawb) == output('B_SOLVER.f64le',result['b_solver']), 'entire original solver A/b bytes')
    raw_lambda = read(p['multipliers'])
    need(len(raw_lambda) == 8*len(rows), 'full multipliers')
    lam = [exact(x[0]) for x in struct.iter_unpack('<d',raw_lambda)]
    need(all(x>=0 for x in lam), 'nonnegative exact lambda')
    beta,g = F(),[F()]*147
    for l,(co,rhs) in zip(lam,rows):
        if not l:continue
        beta+=l*rhs
        for j,a in enumerate(co):
            if a:g[j]+=l*a
    D = beta-sum((x*x for x in g),F())/2
    diag=result['diagnostics']['step_inner_weak_duality']
    need(P>=D and P==frac(diag['primal']['exact']) and D==frac(diag['dual']['exact']) and P-D==frac(diag['gap']['exact']), 'exact current-step weak duality')
    need(total_negative == result['negative_states_vs_current'] == 0 and total_positive == result['positive_states_vs_current'] == 33, 'global exact counts')
    need(sum(frac(w['root_gain'])>0 for w in world_summaries)==1 and frac(world_summaries[-1]['root_gain'])>0, 'fixed OOD007 only strict root')
    return {'status':'PASS_INDEPENDENT_STORED_CERTIFICATE_PEER','candidate':result['candidate'],
            'anchor_radius_squared':pack(R2),'anchor_distance_squared':pack(D2),'anchor_squared_ratio':float(D2/R2),
            'current_step_P':pack(P),'INNER_D':pack(D),'INNER_gap':pack(P-D),'gap_f64':float(P-D),
            'positive_states':total_positive,'negative_states':total_negative,'action_changes':total_flip,
            'worlds':world_summaries,'scope':'Independent original input-bound exact rows/floors, model and stored Bellman/G-C validation; producer RN execution receipt reused, not independently recomputed. No solver/NN/RN/new DP or new worlds.',
            'work':work}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
    raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,'protocol pin');p=json.loads(raw)
    need(read(p['source'])==Path(__file__).read_bytes(),'exact source identity')
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    cpu,wall=time.process_time(),time.monotonic()
    def guard():need(time.process_time()-cpu<20 and time.monotonic()-wall<30,'fixed peer budget')
    def timeout(signum,frame):raise TimeoutError('fixed peer cap')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(30);resource.setrlimit(resource.RLIMIT_CPU,(19,20))
    work={'states':0,'stored_policy_state_equations':0,'stored_gross_fee_equations':0,'exact_INNER_rows':0,'stored_RN_trace_words_matched':0,'constraint_memberships_bound':0,'new_RN':0,'new_policy_DP':0,'neural_forwards':0,'solver_calls':0}
    try:
        result=verify(p,work,guard);guard();result['source']=p['source'];result['protocol_sha256']=a.protocol_sha256
        save(out/'RESULT.json',result);print(json.dumps({'status':result['status'],'candidate':result['candidate'],'work':work}),flush=True)
    except BaseException as error:
        save(out/'FAILURE.json',{'error_type':type(error).__name__,'error':str(error),'work':work});raise
    finally:
        signal.alarm(0);save(out/'COMPLETE_COST.json',{'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})


if __name__=='__main__':main()
