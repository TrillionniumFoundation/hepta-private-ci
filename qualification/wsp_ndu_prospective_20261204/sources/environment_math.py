"""Frozen-policy NDU evaluation under a distinct, explicitly normalized CTMC law."""
from collections import defaultdict
from decimal import Context, Decimal as D, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from functools import lru_cache
import copy
import gzip
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/764c601b28c4/analysis/ndu-cost-source')
RECOVERY = Path('/workspace/scratch/119312d02645/neuron_audit/fit53_generator_recovery_20261204')
NATIVE = Path('/workspace/scratch/764c601b28c4/analysis/ndu-retention-edit/native/response.json.gz')
LABELS = ('original', 'belief_only', 'q_only', 'joint', 'repair')
LO = Context(prec=80, rounding=ROUND_FLOOR)
HI = Context(prec=80, rounding=ROUND_CEILING)
ZERO = (D(0), D(0)); ONE = (D(1), D(1))


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def enc(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def point(x):
    d = D.from_float(x) if isinstance(x, float) else D(x)
    return d, d


def add(x, y):
    return LO.add(x[0], y[0]), HI.add(x[1], y[1])


def mul(x, y):
    assert x[0] >= 0 and y[0] >= 0
    return LO.multiply(x[0], y[0]), HI.multiply(x[1], y[1])


def div(x, y):
    assert x[0] >= 0 and y[0] > 0
    return LO.divide(x[0], y[1]), HI.divide(x[1], y[0])


def comp(x):
    return LO.subtract(D(1), x[1]), HI.subtract(D(1), x[0])


def total(xs):
    out = ZERO
    for x in xs:
        out = add(out, x)
    return out


def bounded(x):
    out = max(D(0), x[0]), min(D(1), x[1])
    assert 0 <= out[0] <= out[1] <= 1
    return out


def normalized(xs):
    den = total(xs)
    result = tuple(bounded(div(x, den)) for x in xs)
    s = total(result)
    assert s[0] <= 1 <= s[1]
    return result


def dot(a, b):
    return total(mul(x, y) for x, y in zip(a, b))


def forward(p, transition):
    result = tuple(total(mul(p[i], transition[i][j]) for i in range(33)) for j in range(33))
    s = total(result)
    assert s[0] <= 1 <= s[1]
    return result


def band(x):
    lo, hi = bounded(x)
    a, b = float(lo), float(hi)
    if D.from_float(a) > lo:
        a = math.nextafter(a, -math.inf)
    if D.from_float(b) < hi:
        b = math.nextafter(b, math.inf)
    assert D.from_float(a) <= lo <= hi <= D.from_float(b)
    return struct.pack('<dd', a, b).hex()


def legal(public, s):
    assert not s['terminal']
    t = s['tick']; before = t < 6
    read = before and s['budget'] > 0 and not s['broken'] and s['pending'] is None and t+public['read_delay'][t] <= 6
    return [True, before, read, before and s['broken'], True, True]


def due(public, s, action):
    pending = s['pending']
    if action == 2:
        pending = {'source_tick': s['tick'], 'due_tick': s['tick']+public['read_delay'][s['tick']]}
    return pending['due_tick'] if pending and pending['due_tick'] == s['tick']+1 else None


def successor(public, state, action, outcome):
    s = copy.deepcopy(state); t = s['tick']; at = due(public, state, action)
    if action == 2:
        s['budget'] -= 1
        s['charges'] += public['read_price'][t]
        s['pending'] = {'source_tick': t, 'due_tick': t+public['read_delay'][t]}
    elif action == 3:
        s['broken'] = False
        s['charges'] += public['repair_price']
    s['tick'] += 1
    s['elapsed'] += public['duration'][t]
    s['charges'] += public['latency_price']*public['duration'][t]
    if at is not None:
        req = s['pending']; s['pending'] = None
        if outcome == 'failure':
            s['broken'] = True
        else:
            assert outcome in (0, 1)
            rel = public['reliability'][at-1]
            s['history'].append({'source_tick': req['source_tick'], 'observation_tick': at,
                                 'observation': outcome, 'reliability': rel})
            s['last_symbol'] = 2*outcome-1; s['last_reliability'] = rel
    else:
        assert outcome is None
    return s


class Environment:
    def __init__(self, reference, public):
        self.public = public
        self.coordinates = reference['coordinates']
        self.C = tuple(normalized(tuple(point(x) for x in row)) for row in reference['confusion'])
        matrices = {(x['dt'], x['drive']): tuple(normalized(tuple(point(v) for v in row)) for row in x['matrix'])
                    for x in reference['tables']}
        self.T = [matrices[dt, drive] for dt, drive in zip(public['duration'], public['drive'])]
        self.E = []
        for r in public['reliability']:
            rp = point(r); rm = comp(rp)
            noise = ((rp, rm), (rm, rp))
            pair = [[total(mul(noise[z][k], self.C[k][y]) for k in (0,1)) for y in (0,1)] for z in (0,1)]
            self.E.append(tuple(tuple(bounded(x) for x in pair[int(u > 0)]) for u in self.coordinates))
        self.initial = [ZERO for _ in range(33)]
        for d in (-public['prior_distance'], public['prior_distance']):
            j = min(range(31), key=lambda i: (abs(F(self.coordinates[i])-F(d)), i))
            self.initial[j] = add(self.initial[j], point(0.5))
        self.initial = tuple(self.initial)
        self.backward = [None]*7
        self.backward[6] = tuple(point(int(u > 0)) for u in self.coordinates)
        for t in range(5, -1, -1):
            self.backward[t] = tuple(bounded(dot(self.T[t][i], self.backward[t+1])) for i in range(33))

    @lru_cache(None)
    def mass(self, tick, history):
        assert 0 <= tick <= 6
        assert all(1 <= t <= tick and y in (0,1) for t,y in history)
        assert tuple(sorted(history)) == history and len({t for t,_ in history}) == len(history)
        if tick == 0:
            assert not history
            return self.initial
        observed = history[-1][1] if history and history[-1][0] == tick else None
        previous = history[:-1] if observed is not None else history
        p = forward(self.mass(tick-1, previous), self.T[tick-1])
        if observed is not None:
            p = normalized(tuple(mul(p[i], self.E[tick-1][i][observed]) for i in range(33)))
        return p

    @lru_cache(None)
    def posterior(self, tick, history):
        return bounded(dot(self.mass(tick, history), self.backward[tick]))

    @lru_cache(None)
    def predictive(self, tick, history):
        p = forward(self.mass(tick, history), self.T[tick])
        out = tuple(bounded(total(mul(p[i], self.E[tick][i][y]) for i in range(33))) for y in (0,1))
        s = total(out)
        assert s[0] <= 1 <= s[1]
        return out


def main():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (60,60))
    signal.alarm(60)
    start, cpu = time.perf_counter(), time.process_time()
    plan_raw = (HERE/'PLAN.json').read_bytes(); plan = json.loads(plan_raw)
    assert h(Path(__file__).read_bytes()) == plan['script_sha256']
    loaded = {}
    for k,pin in plan['inputs'].items():
        raw = Path(pin['path']).read_bytes()
        assert len(raw) == pin['bytes'] and h(raw) == pin['sha256'], k
        loaded[k] = raw
    ref = json.loads(loaded['environment_reference'])
    assert ref['schema'] == 'hepta-fit53-fixed-hybrid-environment-reference-v1'
    assert len(ref['coordinates']) == 33 and ref['environment_law']['n_grid'] == 31
    assert ref['coordinates'][15] == 0 and ref['coordinates'][-2:] == [-1.0,1.0]
    assert len(set(ref['coordinates'])) == 33 and len(ref['tables']) == 12
    assert {(t['dt'], t['drive']) for t in ref['tables']} == {(dt,drive) for dt in (.25,.5,.75,1.5) for drive in (-1,0,1)}
    table_audit = {x['key']: x for x in ref['table_word_audit']}
    raw_row_defects = []
    for t in ref['tables']:
        matrix=t['matrix']; assert len(matrix)==33 and all(len(row)==33 for row in matrix)
        assert all(math.isfinite(v) and v>0 for row in matrix for v in row)
        raw=struct.pack('<'+'d'*1089,*(v for row in matrix for v in row))
        assert h(raw)==table_audit[f"dt{t['dt']}_drive{t['drive']}"]['raw_f64le_sha256']
        raw_row_defects.extend(abs(sum((F(x) for x in row),F(0))-1) for row in matrix)
    assert len(ref['confusion'])==2 and all(len(x)==2 for x in ref['confusion'])
    assert ref['confusion']==[[float(F(65,66)),float(F(1,66))],[float(F(1,66)),float(F(65,66))]]
    assert h(struct.pack('<dddd',*(v for row in ref['confusion'] for v in row)))==ref['confusion_f64le_sha256']
    source_files=[]
    for pin in ref['source_identity']['source_files']:
        raw=(RECOVERY/pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and h(raw)==pin['sha256']
        source_files.append({'path':pin['path'],'sha256':h(raw),'bytes':len(raw)})
    spec=importlib.util.spec_from_file_location('cost_ndu',SOURCE/'evaluate.py')
    e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
    responses={k:json.loads(gzip.decompress(loaded[k])) for k in e.LABELS}
    repaired=json.loads(gzip.decompress(loaded['repair_native_response']))
    execution=json.loads(loaded['repair_execution'])
    assert h(loaded['frozen_candidate'])==plan['frozen_candidate_sha256']
    assert h(gzip.decompress(loaded['repair_native_response']))==execution['response_sha256']
    assert h(loaded['repair_native_response'])==execution['response_gzip_sha256']
    assert repaired['request_sha256']==execution['request_sha256'] and execution['exit_code']==0
    assert repaired['candidate_sha256']==plan['frozen_candidate_sha256']
    assert repaired['source_identity']==responses['combined']['source_identity']
    assert repaired['original_sha256']==responses['combined']['original_sha256']
    assert repaired['external_hidden_scores_or_graphs_accepted'] is False
    worlds=[e.World(i,responses,20000,200000) for i in (0,1)]
    summaries=[]; law_records=[]; details=[]; negatives=[]
    rowcount=branchcount=duecount=0; max_posterior_shift=F(0)
    for wi,w in enumerate(worlds):
        public=json.loads(loaded['public_'+('0000','0032')[wi]])
        assert h(loaded['public_'+('0000','0032')[wi]])==w.public_sha
        assert public['deadline']==public['target_tick']==6 and public['initial_budget']==3
        env=Environment(ref,public)
        w.actions['joint']=w.actions['combined']
        chosen=[]
        for nr,old in zip(repaired['worlds'][wi]['rows'],responses['combined']['worlds'][wi]['rows']):
            assert set(nr)==set(old)
            for k in old:
                if k not in ('candidate_action','candidate_scores_f64_le_hex'):
                    assert nr[k]==old[k]
            scores=e.unpack(nr['candidate_scores_f64_le_hex'])
            a=max((a for a in range(6) if nr['legal'][a]),key=lambda a:(scores[a],-a))
            assert a==nr['candidate_action'];chosen.append(a)
        assert len(chosen)==w.n
        w.actions['repair']=tuple(chosen)
        old_posterior=list(w.posterior); new_edges=[]; law_rows=[]
        for i,row in enumerate(w.rows):
            state=row['state']; assert row['legal']==legal(public,state)
            hist=tuple((x['observation_tick'],x['observation']) for x in state['history'])
            for item in state['history']:
                assert item['reliability']==public['reliability'][item['observation_tick']-1]
                assert item['source_tick']+public['read_delay'][item['source_tick']]==item['observation_tick']
            interval=env.posterior(state['tick'],hist)
            word=band(interval); w.posterior[i]=e.probability(word)
            max_posterior_shift=max(max_posterior_shift,abs(w.posterior[i][0]-old_posterior[i][0]),abs(w.posterior[i][1]-old_posterior[i][1]))
            record={'state':i,'state_sha256':row['state_sha256'],'endpoint_f64_le_hex':word,
                    'endpoint_decimal_outward':[str(x) for x in interval],'branches':[]}
            grouped={}
            for a,bs in w.edges[i].items():
                if not bs:
                    assert not row['legal'][a]
                    continue
                at=due(public,state,a)
                if at is None:
                    expected=[(None,ONE)]
                else:
                    duecount+=1
                    predictive=env.predictive(state['tick'],hist)
                    fail=point(public['failure_probability'])
                    expected=[('failure',fail),(0,mul(comp(fail),predictive[0])),(1,mul(comp(fail),predictive[1]))]
                assert len(expected)==len(bs),(wi,i,a,at,len(expected),len(bs))
                matched=set();newbs=[]
                for j,fee,oldmass,fee_word in bs:
                    possibilities=[(out,p) for out,p in expected if successor(public,state,a,out)==w.rows[j]['state']]
                    assert len(possibilities)==1,(wi,i,a,j,possibilities)
                    out,p=possibilities[0];assert out not in matched;matched.add(out)
                    p=bounded(p); newword=band(p); newmass=e.probability(newword)
                    assert newmass[0]>0
                    newbs.append((j,fee,newmass,fee_word))
                    record['branches'].append({'action':a,'child':j,'fee_f64_le_hex':fee_word,
                        'fee_raw':fee,'outcome':out,'normalized_probability_f64_le_hex':newword,
                        'probability_decimal_outward':[str(x) for x in p]})
                    branchcount+=1
                e.expectation([b[2] for b in newbs],[e.ZERO]*len(newbs))
                grouped[a]=newbs
            new_edges.append(grouped);law_rows.append(record);rowcount+=1
        w.edges=new_edges
        comparisons=[(new,old) for old in ('original','belief_only','joint') for new in LABELS if new!=old]
        summary={'world':wi,'public_sha256':w.public_sha,'native_states':w.n,'augmented_states':len(w.domain),
            'posterior_cache_entries':env.posterior.cache_info().currsize,
            'mass_cache_entries':env.mass.cache_info().currsize,
            'root_values':{k:e.display(w.value(k,0,0)) for k in LABELS},'comparisons':{}}
        table=[]
        for new,old in comparisons:
            zero=[w.delta(new,old,i,0) for i in range(w.n)]
            aug=[w.delta(new,old,i,c) for i,c in w.domain]
            summary['comparisons'][new+'-'+old]={'root_delta':e.display(w.delta(new,old,0,0)),
                'state_cost_zero':e.signs(zero),'all_augmented_states':e.signs(aug),
                'minimum_lower':str(min(x[0] for x in aug)),'minimum_upper':str(min(x[1] for x in aug))}
            for (i,c),d in zip(w.domain,aug):
                if d[1]<0:
                    negatives.append({'world':wi,'comparison':new+'-'+old,'state':i,'cost_raw':c,
                        'state_sha256':w.rows[i]['state_sha256'],'delta':e.display(d)})
        for i,c in w.domain:
            table.append({'state':i,'cost_raw':c,'values':{k:e.display(w.value(k,i,c)) for k in LABELS},
                'deltas':{a+'-'+b:e.display(w.delta(a,b,i,c)) for a,b in comparisons}})
        summary['intervention_rows']=[{'state':i,'cost_raw':c,
              'repair_minus_joint':e.display(w.delta('repair','joint',i,c)),
              'repair_minus_belief':e.display(w.delta('repair','belief_only',i,c))}
              for i,c in w.domain if wi==1 and i in (46,67)]
        details.append({'world':wi,'actions':{k:list(w.actions[k]) for k in LABELS},'rows':table})
        law_records.append({'world':wi,'public_sha256':w.public_sha,'rows':law_rows})
        summaries.append(summary)
    result={'schema':'hepta.ndu-independent-normalized-CTMC-environment.v1',
        'plan_sha256':h(plan_raw),'frozen_candidate_sha256':plan['frozen_candidate_sha256'],
        'reference_sha256':h(loaded['environment_reference']),'source_files_verified':source_files,
        'law':'exact row normalization of immutable stored independent CTMC T and TRAIN-fitted C; exact complements of stored reliability/failure; then outward 80-digit Decimal arithmetic',
        'same_public_worlds':True,'hidden_holdout':False,'market_truth':False,'decoder_population_truth':False,
        'candidate_refit':False,'new_model_calls':0,'new_native_calls':0,'gradient_steps':0,
        'native_actions_and_policy_encoder_preserved':True,'table_count':12,'table_shape':[33,33],
        'table_scalar_count':13068,'coordinates':33,'decoder_class_counts_from_reference':[[32,0],[0,32]],
        'decoder_counts_recounted_this_run':False,'source_states_checked':rowcount,'source_branches_checked':branchcount,
        'due_action_rows_checked':duecount,'maximum_raw_T_row_defect_exact':str(max(raw_row_defects)),
        'maximum_raw_T_row_defect_display':float(max(raw_row_defects)),
        'largest_stored_law_endpoint_band_shift_display':float(max_posterior_shift),'worlds':summaries}
    for name,obj in [('DERIVED_LAW.json.gz',law_records),('DETAILS.json.gz',details),('NEGATIVE_CONTEXTS.json.gz',negatives)]:
        raw=enc(obj);compressed=gzip.compress(raw,mtime=0);(HERE/name).write_bytes(compressed)
        result[name]={'bytes':len(compressed),'sha256':h(compressed),'raw_sha256':h(raw)}
    result['cpu_seconds']=time.process_time()-cpu;result['wall_seconds']=time.perf_counter()-start
    assert result['cpu_seconds']<60 and result['wall_seconds']<60
    for k,pin in plan['inputs'].items():
        assert h(Path(pin['path']).read_bytes())==pin['sha256']
    result['all_inputs_unchanged']=True
    (HERE/'RESULT.json').write_bytes(enc(result))
    print(json.dumps({'result_sha256':h((HERE/'RESULT.json').read_bytes()),
        'cpu_seconds':result['cpu_seconds'],'wall_seconds':result['wall_seconds'],
        'states':rowcount,'branches':branchcount,'worlds':summaries},indent=2))


if __name__=='__main__':
    main()
