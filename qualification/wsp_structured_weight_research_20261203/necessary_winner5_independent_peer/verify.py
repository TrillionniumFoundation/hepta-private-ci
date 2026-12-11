"""Independent original-data check of one necessary-WINNER5 exclusion.

No producer imports, new multiplier search, neural forward, RN replay or policy
DP solve. Stored exact Bellman identities are checked, not solved anew.
"""
from collections import Counter, deque
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import signal
import struct
import sys
import time
import zipfile

TERMINAL = (0, 4, 5)
LEARNED = (1, 2, 3)
INFLATION = (1 + F(1, 2**53))**11
UNDERFLOW = 49 * F(1, 2**1074) * INFLATION


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, 'duplicate JSON key')
        out[key] = value
    return out


def parse(raw):
    def bad(value):
        raise ValueError('nonfinite JSON constant ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def read(spec):
    raw = Path(spec['path']).read_bytes()
    require(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'input identity: ' + spec['path'])
    return raw


def exact(value):
    require(type(value) in (float, int) and math.isfinite(value), 'finite stored F64')
    return F.from_float(float(value))


def unpack(value):
    require(set(value) == {'numerator_hex', 'denominator_hex'}, 'exact dyadic/rational schema')
    denominator = int(value['denominator_hex'], 16)
    require(denominator > 0, 'positive exact denominator')
    return F(int(value['numerator_hex'], 16), denominator)


def pack(value):
    return {'numerator_hex': format(value.numerator, 'x'), 'denominator_hex': format(value.denominator, 'x')}


def same_words(a, b):
    if type(a) is float or type(b) is float:
        return type(a) is type(b) and struct.pack('<d', a) == struct.pack('<d', b)
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(same_words(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same_words(x, y) for x, y in zip(a, b))
    return a == b


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with path.open('xb') as handle:
        handle.write(raw)
    require(path.read_bytes() == raw, 'output readback')


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    raw = Path(sys.argv[1]).read_bytes()
    require(sha(raw) == sys.argv[2], 'frozen independent protocol')
    plan = parse(raw)
    require(plan['status'] == 'FROZEN_AFTER_STATIC_PEER', 'peer review freeze')
    require(read(plan['source']) == Path(__file__).read_bytes(), 'independent executed source')
    out = Path(plan['output'])
    out.mkdir(parents=True, exist_ok=False)
    work = Counter(new_optimizer_calls=0, new_RN_replays=0, new_neural_forwards=0,
                   new_policy_DP_solves=0, candidate_edits=0, new_worlds=0,
                   exact_stored_oracle_equations=0, exact_stored_current_equations=0,
                   original_stored_argmax_checks=0, current_stored_argmax_checks=0,
                   necessary_action_sets=0, rebuilt_rows=0, certificate_scalar_products=0)

    def guard():
        require(time.process_time() - started_cpu < 19 and time.monotonic() - started_wall < 28,
                'predeclared independent checker budget')

    def alarm(signum, frame):
        raise TimeoutError('independent checker 28-wall deadline')

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(28)
    try:
        p = parse(read(plan['original_input_protocol']))
        read(p['source49'])
        current_result = parse(read(p['current_owner_result']))
        read(p['current_peer']); read(p['current_peer_protocol']); read(p['current_peer_source'])
        require(current_result['values'] == p['current_values'], 'current exact values receipt')
        require(current_result['old_candidate_sha256'] == p['current_model']['sha256'], 'restored parent identity')
        with zipfile.ZipFile(io.BytesIO(read(p['model_archive']))) as archive:
            base_raw = archive.read('ORIGINAL_KEEP.MODEL.json')
        require(sha(base_raw) == p['model_sha256'] == plan['anchor_sha256'], 'original complete model')
        base = parse(base_raw)
        current = parse(read(p['current_model']))
        recovered = parse(read(current_result['candidate']))
        require(same_words(current, recovered), 'restored original and recovered current complete word identity')
        require(set(base) == set(current), 'complete protected model tree')
        for key in base:
            if key != 'network':
                require(same_words(base[key], current[key]), 'protected metadata: ' + key)
        net, cnet = base['network'], current['network']
        require(set(net) == set(cnet) == {'w1','b1','w2','b2'}, 'network shape')
        require(same_words(net['w1'], cnet['w1']) and same_words(net['b1'], cnet['b1']), 'fixed hidden model')
        require(len(net['w2']) == len(cnet['w2']) == len(net['b2']) == len(cnet['b2']) == 4, 'four output heads')
        require(all(len(row) == 48 for row in net['w2'] + cnet['w2']), 'original head widths')
        require(same_words(net['w2'][3], cnet['w2'][3]) and same_words(net['b2'][3], cnet['b2'][3]), 'protected B49 words')
        q0 = [exact(x) for a in range(3) for x in net['w2'][a] + [net['b2'][a]]]
        radius = sum((x*x for x in q0), F()) / 4
        require(len(q0) == 147 and 0 < radius < 1 and max(map(abs,q0)) < 2, 'original source49 numerical domain')
        export = parse(read(p['export']))
        archive_pins = {item['member']:item for item in export['files']}
        oracle = parse(read(p['oracle']))
        oracle_receipt = parse(read(p['oracle_result']))
        require(oracle_receipt['private_oracle'] == {k:p['oracle'][k] for k in ('bytes','sha256')}, 'oracle producer binding')
        currents = parse(read(p['current_values']))['worlds']
        require(len(oracle) == len(currents) == len(p['archive_order']) == 16, 'complete 16 worlds')
        worlds = []
        for wi, name in enumerate(p['archive_order']):
            guard()
            item = archive_pins['original/' + name]
            spec = dict(path=str(Path(p['original_directory']) / name), bytes=item['bytes'], sha256=item['sha256'])
            with zipfile.ZipFile(io.BytesIO(read(spec))) as archive:
                names = archive.namelist()
                require(len(names) == len(set(names)), 'unique original ZIP entries')
                members = {n:archive.read(n) for n in names}
            index = parse(members['MEMBER_SHA256.json'])
            require(set(members) == set(index) | {'MEMBER_SHA256.json'}, 'complete source member index')
            for key, identity in index.items():
                require({'bytes':len(members[key]),'sha256':sha(members[key])} == identity, 'all original member hashes')
            bindings = parse(members['BINDINGS.json'])
            require(bindings['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == p['model_sha256'], 'graph model anchor')
            for key in ('ORIGINAL_H.f64le','ORIGINAL_KEEP_scores.f64le','ORIGINAL_KEEP_actions.i64le'):
                require(bindings['arrays'][key]['sha256'] == sha(members[key]), 'bound original arrays')
            graph = parse(members['GRAPH.json'])
            count = len(graph['states']); root = graph['initial']
            require(type(root) is int and 0 <= root < count and sorted(graph['order']) == list(range(count)), 'complete DAG/root')
            require(len(graph['edges']) == len(graph['masks']) == len(graph['terminal']) == count, 'graph shapes')
            order = {s:i for i,s in enumerate(graph['order'])}
            hraw = members['ORIGINAL_H.f64le']; sraw = members['ORIGINAL_KEEP_scores.f64le']
            require(len(hraw) == count*392 and len(sraw) == count*48 and len(members['ORIGINAL_KEEP_actions.i64le']) == count*8, 'complete H49/Q6 bytes')
            h = [tuple(exact(x) for x in struct.unpack_from('<49d',hraw,s*392)) for s in range(count)]
            require(all(row[-1] == 1 and all(abs(x) <= 1 for x in row) for row in h), 'full hidden numerical domain')
            scores = [tuple(exact(x) for x in struct.unpack_from('<6d',sraw,s*48)) for s in range(count)]
            keep = struct.unpack('<' + 'q'*count, members['ORIGINAL_KEEP_actions.i64le'])
            o, c = oracle[wi], currents[wi]
            world_id = name[3:-4]
            require(o['world'] == c['id'] == world_id and c['archive'] == {k:spec[k] for k in ('bytes','sha256')}, 'partition/archival current binding')
            u = [F(int(x['numerator']),int(x['denominator'])) for x in o['fixed_B']]
            cv = list(map(unpack,c['candidate_values']))
            require(all(len(v) == count for v in (u,cv,o['fixed_B_argmax'],c['candidate_q_words'],c['candidate_actions'],c['fixed_b_covers'])), 'full saved vector dimensions')
            covers, edges, optimal, values_u = [], [], [], []
            for s in range(count):
                if s % 128 == 0:
                    guard()
                mask = graph['masks'][s]
                require(len(mask) == 6 and all(type(x) is bool for x in mask) and all(mask[a] for a in TERMINAL), 'actual masks')
                legal = [a for a in range(6) if mask[a]]
                require(max(legal,key=lambda a:(scores[s][a],-a)) == keep[s], 'original first-index actions')
                work['original_stored_argmax_checks'] += 1
                fixed = max(TERMINAL,key=lambda a:(scores[s][a],-a))
                cover = sorted([fixed] + [a for a in LEARNED if mask[a]])
                require(cover == c['fixed_b_covers'][s], 'complete protected fixed-B cover')
                covers.append(cover)
                er = graph['edges'][s]
                require(len(er) == 3 and len(graph['terminal'][s]) == 6, 'original edge/terminal shape')
                weighted = [[(exact(pr),child,exact(fee)) for pr,child,fee in ar] for ar in er]
                require(all(pr >= 0 and fee >= 0 and type(child) is int and 0 <= child < count and order[child] > order[s]
                            for ar in weighted for pr,child,fee in ar), 'nonnegative finite DAG edges')
                edges.append(weighted)
                action_u = {a:exact(graph['terminal'][s][a]) if a in TERMINAL else
                    sum((pr*(u[child]-fee) for pr,child,fee in weighted[a-1]),F()) for a in cover}
                require(u[s] == max(action_u.values()), 'exact stored oracle equation')
                choices = sorted(a for a in cover if action_u[a] == u[s])
                require(choices == o['fixed_B_argmax'][s], 'all exact oracle maximizers')
                optimal.append(choices); values_u.append(action_u)
                work['exact_stored_oracle_equations'] += 1
                cw = c['candidate_q_words'][s]
                require(len(cw) == 3 and all(isinstance(word,str) and len(word) == 16 for word in cw), 'retained RN3 words')
                current_scores = list(scores[s])
                for a, word in zip(LEARNED,cw):
                    current_scores[a] = exact(struct.unpack('>d',bytes.fromhex(word))[0])
                action = max(legal,key=lambda a:(current_scores[a],-a))
                require(action == c['candidate_actions'][s] and action in cover, 'current stored first-index action')
                work['current_stored_argmax_checks'] += 1
                expect_c = exact(graph['terminal'][s][action]) if action in TERMINAL else sum((pr*(cv[child]-fee) for pr,child,fee in weighted[action-1]),F())
                require(cv[s] == expect_c and cv[s] <= u[s], 'exact current Bellman equation/upper bound')
                work['exact_stored_current_equations'] += 1
            mandatory = set(); queue = deque([root])
            while queue:
                s = queue.popleft()
                if s in mandatory:
                    continue
                require(len(optimal[s]) == 1, 'original root closure has no tie boundary')
                mandatory.add(s); action = optimal[s][0]
                if action in LEARNED:
                    queue.extend(child for pr,child,fee in edges[s][action-1] if pr > 0)
            floor = [u[s] if s in mandatory else cv[s] for s in range(count)]
            necessary = [sorted(a for a in covers[s] if values_u[s][a] >= floor[s]) for s in range(count)]
            require(all(necessary), 'necessary family nonempty')
            work['necessary_action_sets'] += count
            worlds.append(dict(id=world_id,h=h,hraw=hraw,scores=scores,cover=covers,
                               mandatory=mandatory,necessary=necessary,count=count,forms={}))
        require(sum(w['count'] for w in worlds) == 8688 and sum(len(w['mandatory']) for w in worlds) == 134, 'full original domain and M134')
        stored_rows = parse(gzip.decompress(read(plan['rows'])))
        condition = {'actual_winner':5,'complete_N_alternatives':[1,5],
            'relaxed_OUTER_regions_may_overlap_but_cover_all_actual_winners':True,'state':7,'world':'IID_006'}
        require(stored_rows['condition'] == condition and stored_rows['necessary_OUTER_no_INNER_margin_or_guard'] is True,
                'exact necessary branch scope')
        chosen = worlds[6]
        require(chosen['id'] == 'IID_006' and chosen['necessary'][7] == [1,5] and 7 not in chosen['mandatory'], 'complete selected leaf alternatives')
        require(currents[6]['candidate_actions'][7] == 1, 'original 0cc action already WAIT')
        rows = []; matrix = hashlib.sha256()

        def affine(w,s,a):
            key = (s,a)
            if key not in w['forms']:
                if a in TERMINAL:
                    w['forms'][key] = (w['scores'][s][a],F())
                else:
                    hs = w['h'][s]; qs = q0[(a-1)*49:a*49]
                    mu = sum((x*y for x,y in zip(hs,qs)),F())
                    error = (INFLATION-1)*sum((abs(x)*(abs(y)+1) for x,y in zip(hs,qs)),F()) + UNDERFLOW
                    w['forms'][key] = (mu,error)
                    work['exact_affine_products'] += 49
            return w['forms'][key]

        def append(wi,s,a,b):
            w = worlds[wi]
            am,ae = affine(w,s,a); bm,be = affine(w,s,b)
            rhs = bm-am-ae-be
            expected = {'world_index':wi,'world':w['id'],'state':s,'preferred':a,'competitor':b,
                        'h_row_sha256':sha(w['hraw'][s*392:(s+1)*392]),'rhs':pack(rhs)}
            idx = len(rows)
            require(idx < len(stored_rows['rows']) and stored_rows['rows'][idx] == expected, 'independently rebuilt complete necessary row')
            coeff = [0.0]*147
            for action,sign in ((a,1),(b,-1)):
                if action in LEARNED:
                    for j,value in enumerate(w['h'][s]):
                        coeff[(action-1)*49+j] += sign*float(value)
            matrix.update(struct.pack('<147d',*coeff))
            rows.append((wi,s,a,b,rhs)); work['rebuilt_rows'] += 1

        mandatory_rows = 0
        for wi,w in enumerate(worlds):
            for s, choices in enumerate(w['necessary']):
                if s % 128 == 0:
                    guard()
                if len(choices) != 1:
                    continue
                a = choices[0]
                for b in w['cover'][s]:
                    if b != a:
                        append(wi,s,a,b)
                        mandatory_rows += int(s in w['mandatory'])
        require(len(rows) == 2729 and mandatory_rows == 190, 'complete parent singleton system/M190')
        for b in chosen['cover'][7]:
            if b != 5:
                append(6,7,5,b)
        require(len(rows) == 2730 == len(stored_rows['rows']) and stored_rows['matrix_shape'] == [2730,147], 'full winner5 system')
        require(matrix.hexdigest() == stored_rows['matrix_f64le_sha256'], 'complete independent coefficient-byte identity')
        cert = parse(read(plan['certificate']))
        lraw = read(plan['lambda'])
        require(cert['lambda_file'] == plan['lambda'] and len(lraw) == 2730*8 and cert['condition'] == condition, 'original full multiplier words')
        lambdas = [exact(x[0]) for x in struct.iter_unpack('<d',lraw)]
        require(all(x >= 0 for x in lambdas), 'all finite nonnegative multipliers')
        support = [{'row':i,'lambda':pack(x)} for i,x in enumerate(lambdas) if x]
        require(support == cert['nonzero_lambdas'] and len(support) == 110, 'complete 110-row support')
        beta = F(); g = [F()]*147; world_support = Counter()
        for i,lam in enumerate(lambdas):
            if not lam:
                continue
            wi,s,a,b,rhs = rows[i]; w = worlds[wi]
            beta += lam*rhs; world_support[w['id']] += 1
            for action,sign in ((a,1),(b,-1)):
                if action in LEARNED:
                    for j,value in enumerate(w['h'][s]):
                        g[(action-1)*49+j] += sign*lam*value
                        work['certificate_scalar_products'] += 1
        g2 = sum((x*x for x in g),F())
        require(unpack(cert['beta']) == beta and list(map(unpack,cert['g'])) == g and
                unpack(cert['g_squared']) == g2 and unpack(cert['radius_squared']) == radius,
                'all 150 exact dual quantities')
        require(cert['world_support'] == dict(world_support), 'exact support provenance')
        excluded = beta > 0 and beta*beta > radius*g2
        require(excluded == cert['strict_original_ball_exclusion'] is True and g2 > 0 and
                cert['linear_system_infeasible_at_any_radius'] is False, 'strict finite-ball predicate')
        required = beta*beta/g2
        require(unpack(cert['required_radius_squared_lower_bound']) == required and
                unpack(cert['raw_weak_dual']) == beta-g2/2 and
                unpack(cert['ray_optimized_weak_dual']) == required/2, 'ray quantities')
        require(cert['no_larger_neural_ball_extrapolation'] is True, 'retain original scope limit')
        guard()
        save(out/'RESULT.json', {'status':'PASS_INDEPENDENT_ORIGINAL_DATA_WINNER5',
             'source':plan['source'],'protocol_sha256':sha(raw),'work':dict(work),
             'condition':condition,'radius_squared':pack(radius),'beta':pack(beta),'g_squared':pack(g2),
             'required_norm_squared_for_this_system':pack(required),
             'required_norm_squared_ratio_display':float(required/radius),
             'independent_coefficient_sha256':matrix.hexdigest(),'necessary_singleton_rows':2729,'conditional_rows':1,
             'strict_original_ball_exclusion':True,'necessary_actual_action_at_selected_state':1,
             'whole_all_floor_goal_excluded':False,'remaining_WAIT_leaf':'INCONCLUSIVE',
             'claims':'Only original16 known dev graphs, cce6/H49/B49, exact root-U/current-C floor, original Q147 ball and qualified source49. No actual edit or fresh safety claim.',
             'stored_current_RN_scope':'Reuses earlier independently qualified current RN words; independently checks their first-index actions and all exact Bellman equations. Does not rerun RN.',
             'no_larger_neural_ball_extrapolation':True})
    except BaseException as exc:
        save(out/'FAILURE.json', {'type':type(exc).__name__,'message':str(exc),'work':dict(work)})
        raise
    finally:
        signal.alarm(0)
        save(out/'COMPLETE_COST.json', {'CPU_seconds_inside_main':time.process_time()-started_cpu,
             'wall_seconds_inside_main':time.monotonic()-started_wall,'work':dict(work),
             'full_import_exit_owner_cost':'external wait4 receipt'})


if __name__ == '__main__':
    main()
