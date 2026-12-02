"""Independent exact checker and radius-dependent extension of an OUTER certificate.

Reads original graph/H/model and retained numerical lambda words. Does not import
the producer, rerun optimization, replay RN, create worlds, or solve policy DP.
"""
from __future__ import annotations
import ast
from collections import deque
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile

T = (0, 4, 5)
Q = (1, 2, 3)
INFLATION = (1 + F(1, 2**53))**11
GAMMA = INFLATION - 1
UNDERFLOW = 49 * F(1, 2**1074) * INFLATION
WORK = dict(oracle_states=0, oracle_edges=0, necessary_rows=0,
            affine_coefficient_terms=0, certificate_coefficient_terms=0,
            certificates=0, new_worlds=0, optimizer_calls=0,
            neural_forwards=0, RN_replays=0, new_policy_DP_solves=0,
            model_edits=0)
START = (0.0, 0.0)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result

def parse(b):
    return json.loads(b, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def pinned(spec):
    raw = Path(spec['path']).read_bytes()
    need(len(raw) == spec['bytes'] and sha(raw) == spec['sha256'], 'input pin')
    return raw

def exact(x):
    need(type(x) in (int, float) and math.isfinite(x), 'finite original F64')
    return F.from_float(float(x))

def unpack(x):
    return F(int(x['numerator_hex'], 16), int(x['denominator_hex'], 16))

def pack(x):
    return dict(numerator_hex=format(x.numerator, 'x'), denominator_hex=format(x.denominator, 'x'))

def show(x):
    return dict(exact=pack(x), display=float(x))

def save(path, x):
    raw = (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as f:
        f.write(raw)
    need(Path(path).read_bytes() == raw, 'saved result readback')
    return dict(bytes=len(raw), sha256=sha(raw))

def guard():
    need(time.process_time()-START[0] < 40, '40 CPU second cooperative guard')
    need(time.monotonic()-START[1] < 60, '60 wall second guard')

def npz_lambdas(raw, count):
    # Decode the retained NPY F64 words without NumPy, pickle, or producer code.
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        b = z.read('lambda_vector.npy')
    need(b[:6] == b'\x93NUMPY', 'NPY magic')
    version = tuple(b[6:8])
    need(version in ((1, 0), (2, 0)), 'supported NPY header')
    n = 2 if version == (1, 0) else 4
    hlen = int.from_bytes(b[8:8+n], 'little')
    header = ast.literal_eval(b[8+n:8+n+hlen].decode('latin1').strip())
    need(header == {'descr': '<f8', 'fortran_order': False, 'shape': (count,)}, 'fixed lambda NPY shape')
    data = b[8+n+hlen:]
    need(len(data) == count*8, 'all lambda bytes')
    values = struct.unpack('<'+'d'*count, data)
    need(all(math.isfinite(v) and v >= 0 for v in values), 'all nonnegative finite lambda words')
    return [exact(v) for v in values]

def sqrt_upper(x, bits=128):
    need(x >= 0, 'sqrt domain')
    target = x.numerator << (2*bits)
    m = math.isqrt(target // x.denominator)
    if m*m*x.denominator < target:
        m += 1
    need(m*m*x.denominator >= target and (m == 0 or (m-1)**2*x.denominator < target), 'integer sqrt enclosure')
    return F(m, 1 << bits)

def load_worlds(p, q0):
    export = parse(pinned(p['export']))
    records = {x['member']: x for x in export['files']}
    oracle = parse(pinned(p['oracle']))
    receipt = parse(pinned(p['oracle_result']))
    need(receipt['private_oracle'] == {k:p['oracle'][k] for k in ('bytes','sha256')}, 'oracle receipt')
    worlds = []
    for wi, name in enumerate(p['archive_order']):
        guard()
        record = records['original/'+name]
        raw = pinned(dict(path=str(Path(p['original_directory'])/name), bytes=record['bytes'], sha256=record['sha256']))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            need(len(names) == len(set(names)), 'unique ZIP members')
            members = {n:z.read(n) for n in names}
        index = parse(members['MEMBER_SHA256.json'])
        need(set(members) == set(index)|{'MEMBER_SHA256.json'}, 'complete member map')
        for name, v in index.items():
            need(dict(bytes=len(members[name]), sha256=sha(members[name])) == v, 'all original member hashes')
        binding = parse(members['BINDINGS.json'])
        need(binding['metadata']['ORIGINAL/KEEP']['model_file']['sha256'] == p['model_sha256'], 'graph anchor')
        for name in ('ORIGINAL_H.f64le','ORIGINAL_KEEP_scores.f64le','ORIGINAL_KEEP_actions.i64le'):
            need(binding['arrays'][name]['sha256'] == sha(members[name]), 'array binding')
        graph = parse(members['GRAPH.json'])
        n = len(graph['states'])
        need(sorted(graph['order']) == list(range(n)), 'full DAG order')
        need(type(graph['initial']) is int and 0 <= graph['initial'] < n, 'root')
        need(len(graph['edges']) == len(graph['terminal']) == len(graph['masks']) == n, 'graph arrays')
        rank = {state:i for i,state in enumerate(graph['order'])}
        hraw, sraw = members['ORIGINAL_H.f64le'], members['ORIGINAL_KEEP_scores.f64le']
        need(len(hraw) == n*392 and len(sraw) == n*48, 'H49 score6 shapes')
        h = [tuple(exact(x) for x in struct.unpack_from('<49d',hraw,s*392)) for s in range(n)]
        scores = [tuple(exact(x) for x in struct.unpack_from('<6d',sraw,s*48)) for s in range(n)]
        need(all(v[-1] == 1 and all(abs(x)<=1 for x in v) for v in h), 'hidden enclosure')
        keep = struct.unpack('<'+'q'*n, members['ORIGINAL_KEEP_actions.i64le'])
        world = oracle[wi]
        need(world['world'] == p['archive_order'][wi][3:-4], 'oracle partition')
        u = [F(int(v['numerator']), int(v['denominator'])) for v in world['fixed_B']]
        need(len(u) == len(world['fixed_B_argmax']) == n, 'complete oracle vectors')
        cover, edges, best = [], [], []
        for s in range(n):
            mask = graph['masks'][s]
            need(len(mask)==6 and all(type(v) is bool for v in mask) and all(mask[a] for a in T), 'masks')
            legal = [a for a in range(6) if mask[a]]
            need(max(legal,key=lambda a:(scores[s][a],-a)) == keep[s], 'KEEP first-index score')
            fixed = max(T,key=lambda a:(scores[s][a],-a))
            family = sorted([fixed]+[a for a in Q if mask[a]])
            cover.append(family)
            need(len(graph['edges'][s]) == 3 and len(graph['terminal'][s]) == 6, 'action array dimensions')
            er = [[(exact(pr),child,exact(fee)) for pr,child,fee in ar] for ar in graph['edges'][s]]
            need(all(pr>=0 and fee>=0 and type(c) is int and 0<=c<n and rank[c]>rank[s] for ar in er for pr,c,fee in ar), 'weighted DAG')
            edges.append(er)
            action_values = {}
            for a in family:
                if a in T:
                    action_values[a] = exact(graph['terminal'][s][a])
                else:
                    action_values[a] = sum((pr*(u[c]-fee) for pr,c,fee in er[a-1]),F())
                    WORK['oracle_edges'] += len(er[a-1])
            need(u[s] == max(action_values.values()), 'stored oracle local Bellman max')
            winners = sorted(a for a,v in action_values.items() if v==u[s])
            need(sorted(world['fixed_B_argmax'][s]) == winners, 'complete optimal-action set')
            best.append(winners)
            WORK['oracle_states'] += 1
        worlds.append(dict(id=world['world'],n=n,root=graph['initial'],h=h,hraw=hraw,scores=scores,
                           cover=cover,edges=edges,best=best,forms={}))
    need(len(worlds)==16 and sum(w['n'] for w in worlds)==8688, 'original dev domain')
    return worlds

def closure(w):
    queue, seen, forced, ties = deque([w['root']]),set(),set(),set()
    while queue:
        s=queue.popleft()
        if s in seen:
            continue
        seen.add(s)
        if len(w['best'][s])!=1:
            ties.add(s)
            continue
        forced.add(s)
        a=w['best'][s][0]
        if a in Q:
            queue.extend(c for pr,c,fee in w['edges'][s][a-1] if pr>0)
    return dict(world=w['id'],forced_states=sorted(forced),tie_boundary=sorted(ties),closure_states=sorted(seen))

def form(w,s,a,q0):
    key=(s,a)
    if key not in w['forms']:
        if a in T:
            w['forms'][key]=(w['scores'][s][a],F(),F())
        else:
            h=w['h'][s]; q=q0[49*(a-1):49*a]
            mu=sum((x*y for x,y in zip(h,q)),F())
            e0=GAMMA*sum((abs(x)*abs(y) for x,y in zip(h,q)),F())+UNDERFLOW
            slope=GAMMA*sum(map(abs,h),F())
            WORK['affine_coefficient_terms']+=49
            w['forms'][key]=(mu,e0,slope)
    return w['forms'][key]

def rows_check(scope, retained, worlds, q0):
    need(retained['scope']==scope and retained['no_inner_margin_or_solver_guard'] is True,'outer scope')
    rows=[]; state_sets=[]; matrix=hashlib.sha256()
    for wi,w in enumerate(worlds):
        states=closure(w) if scope=='ROOT_NECESSARY' else dict(world=w['id'],forced_states=[s for s in range(w['n']) if len(w['best'][s])==1],tie_boundary=[],closure_states=[])
        state_sets.append(states)
        for s in states['forced_states']:
            if s%128==0: guard()
            a=w['best'][s][0]; am,ae,ac=form(w,s,a,q0)
            for b in w['cover'][s]:
                if b==a: continue
                bm,be,bc=form(w,s,b,q0)
                b0=bm-am-ae-be; slope=ac+bc; rhs=b0-slope
                expected=dict(world_index=wi,world=w['id'],state=s,preferred=a,competitor=b,
                              h_row_sha256=sha(w['hraw'][392*s:392*(s+1)]),rhs=pack(rhs))
                need(len(rows)<len(retained['rows']) and retained['rows'][len(rows)]==expected,'every reconstructed necessary row')
                v=[0.0]*147
                for action,sign in ((a,1),(b,-1)):
                    if action in Q:
                        for j,h in enumerate(w['h'][s]): v[(action-1)*49+j]+=sign*float(h)
                matrix.update(struct.pack('<147d',*v))
                rows.append((w,s,a,b,rhs,b0,slope))
                WORK['necessary_rows']+=1
    need(state_sets==retained['forced_state_sets'],'all unique optimum and root closure sets')
    need(len(rows)==len(retained['rows']) and retained['matrix_shape']==[len(rows),147], 'complete row count')
    need(matrix.hexdigest()==retained['matrix_f64le_sha256'],'independent whole A byte hash')
    return rows,state_sets

def cert_check(scope,sweep,cert,npz,rows,radius):
    lambdas=npz_lambdas(npz,len(rows))
    support=[dict(row=i,lambda_value=v) for i,v in enumerate(lambdas) if v]
    need(cert['nonzero_lambdas']==[{'row':x['row'],'lambda':pack(x['lambda_value'])} for x in support], 'all retained multiplier words')
    g=[F()]*147; beta=F(); beta0=F(); c=F(); worlds={}
    for x in support:
        i,lam=x['row'],x['lambda_value']
        w,s,a,b,rhs,b0,slope=rows[i]
        beta+=lam*rhs; beta0+=lam*b0; c+=lam*slope
        worlds[w['id']]=worlds.get(w['id'],0)+1
        for action,sign in ((a,1),(b,-1)):
            if action in Q:
                for j,h in enumerate(w['h'][s]):
                    g[(action-1)*49+j]+=sign*lam*h
                    WORK['certificate_coefficient_terms']+=1
    g2=sum((x*x for x in g),F())
    ray=beta*beta/(2*g2) if beta>0 and g2>0 else F()
    strict=beta>0 and beta*beta>radius*g2
    expected=dict(beta=pack(beta),g=[pack(v) for v in g],g_squared=pack(g2),radius_squared=pack(radius),
                  raw_weak_dual=pack(beta-g2/2),ray_optimized_weak_dual=pack(ray),
                  required_radius_squared_lower_bound=pack(2*ray),strict_original_ball_exclusion=strict,
                  linear_system_infeasible_at_any_radius=beta>0 and g2==0,world_support=worlds)
    for key,value in expected.items(): need(cert[key]==value,'exact certificate field '+key)
    need(beta0-c==beta and c>=0, 'radius-one consistency and nonnegative error slope')
    WORK['certificates']+=1
    result=dict(scope=scope,sweep=sweep,nonzero_lambdas=len(support),verified_original_certificate=True,
                original_ball_exclusion=strict,beta=show(beta),g_squared=show(g2),world_support=worlds)
    if scope=='ALL_STATE_UNIQUE':
        need(beta0>0 and g2>0,'positive all-state extension')
        upper=sqrt_upper(g2)
        lower=beta0/(upper+c)
        need(0<lower<4,'bounded no-overflow proof covers every hypothetical smaller edit')
        result['radius_dependent_extension']=dict(
            beta_at_radius_zero=show(beta0),error_radius_slope=show(c),g_norm_dyadic_upper=show(upper),
            necessary_edit_norm_lower_bound=show(lower),squared_lower_bound_over_R0_squared=show(lower*lower/radius),
            excludes_2R0=lower*lower>4*radius,excludes_9R0_over_4=lower*lower>F(81,16)*radius,
            overflow_case_split='If edit norm r<4, |q|<6 and every 49-term intermediate is <300; if r>=4 the asserted bound is already satisfied.',
            derivation='beta0 <= (sqrt(g2)+c)*r <= (g_upper+c)*r; exact necessary norm >= beta0/(g_upper+c).',
            scope='Every finite stored Q147 candidate attaining the fixed-B upper envelope at ALL8688 states with original H/B/source49; not root-only optimality, trunk edits, or new graphs.')
    return result

def main():
    global START
    START=(time.process_time(),time.monotonic())
    plan_raw=Path(sys.argv[1]).read_bytes(); plan=parse(plan_raw)
    need(sha(Path(__file__).read_bytes())==plan['source']['sha256'],'frozen peer source')
    out=Path(plan['output']); out.mkdir(parents=True,exist_ok=False)
    signal.signal(signal.SIGALRM,lambda a,b: (_ for _ in ()).throw(TimeoutError('peer wall budget')))
    signal.setitimer(signal.ITIMER_REAL,60)
    try:
        p=parse(pinned(plan['producer_protocol']))
        original=parse(pinned(plan['producer_result']))
        need(original['protocol_sha256']==sha(pinned(plan['producer_protocol'])),'producer actual protocol')
        need(pinned(p['source'])==pinned(plan['producer_source']),'producer source pin')
        pinned(p['source49']); pinned(p['theorem_note'])
        with zipfile.ZipFile(io.BytesIO(pinned(p['model_archive']))) as z: model_raw=z.read('ORIGINAL_KEEP.MODEL.json')
        need(sha(model_raw)==p['model_sha256'],'original model SHA')
        net=parse(model_raw)['network']
        need(len(net['w2'])==len(net['b2'])==4 and all(len(r)==48 for r in net['w2']),'4x49 head')
        q0=[exact(x) for j in range(3) for x in net['w2'][j]+[net['b2'][j]]]
        radius=sum((x*x for x in q0),F())/4
        need(radius<1 and max(map(abs,q0))<2,'original and extension no-overflow anchors')
        need(sqrt_upper(F(4))==2 and sqrt_upper(F(2))**2>=2,'exact sqrt fixed controls')
        worlds=load_worlds(p,q0); results=[]; summary=[]
        for scope in ('ROOT_NECESSARY','ALL_STATE_UNIQUE'):
            rowraw=pinned(plan['scopes'][scope]['rows'])
            rows,sets=rows_check(scope,parse(gzip.decompress(rowraw)),worlds,q0)
            summary.append(dict(scope=scope,rows=len(rows),forced_states=sum(len(x['forced_states']) for x in sets),tie_boundary=sum(len(x['tie_boundary']) for x in sets)))
            for item in plan['scopes'][scope]['certificates']:
                guard()
                results.append(cert_check(scope,item['sweep'],parse(pinned(item['certificate'])),pinned(item['proposal']),rows,radius))
        result=dict(schema='hepta.necessary_outer.independent_peer_and_radius_extension.v1',status='PASS',
                    source=plan['source'],protocol_sha256=sha(plan_raw),original_anchor=p['model_sha256'],
                    original_R0_squared=pack(radius),scopes=summary,certificates=results,work=WORK,
                    claims=['Independent verification and new symbolic extension are separate outputs.',
                            'No certificate from the five ROOT multipliers does not establish feasibility.',
                            'All-state exclusion does not exclude all16 root optimum.',
                            'New radius-dependent bound does not extrapolate the radius-one fixed OUTER RHS.',
                            'No original16 training, new128 access, optimizer, RN or policy-DP replay.'])
        save(out/'RESULT.json',result)
        print(json.dumps({'status':'PASS','scopes':summary,'extension':results[-1]['radius_dependent_extension']},separators=(',',':')),flush=True)
    except BaseException as error:
        save(out/'FAILURE.json',dict(type=type(error).__name__,message=str(error),work=WORK))
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        save(out/'COMPLETE_COST.json',dict(CPU_seconds=time.process_time()-START[0],wall_seconds=time.monotonic()-START[1],
             maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,work=WORK))

if __name__=='__main__':
    main()
