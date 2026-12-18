"""Exact analysis of retained activations. No torch, model, solver or new weights."""
from pathlib import Path
from fractions import Fraction as F
import argparse, ast, hashlib, io, json, math, os, platform, resource, signal, struct, time, zipfile

COUNTS = dict(model_forwards=0, encoder_calls=0, torch_head_calls=0, optimizer_steps=0,
    backward_calls=0, new_candidates=0, exact_affine_contrasts=0, exact_adapter_contrasts=0,
    exact_representation_decompositions=0, calibrator_vertex_evaluations=0,
    saved_calibrated_output_reconstructions=0)

def need(ok, why):
    if not ok: raise RuntimeError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(v): return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
def ratio(x): return dict(numerator=str(x.numerator), denominator=str(x.denominator), display=float(x))
def dot(a, b):
    need(len(a) == len(b), 'DOT_SHAPE')
    return sum((x*y for x, y in zip(a, b)), F(0))
def norm2(x): return dot(x, x)
def write(path, value):
    with path.open('xb') as f:
        f.write(canonical(value)+b'\n'); f.flush(); os.fsync(f.fileno())
def read(pin):
    p = Path(pin['path']); s = p.stat(); b = p.read_bytes()
    identity = lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns,v.st_mode)
    need(identity(p.stat()) == identity(s) and len(b) == pin['bytes'] and sha(b) == pin['sha256'], 'INPUT_PIN:'+str(p))
    return b

class Arrays:
    def __init__(self, raw):
        self.z = zipfile.ZipFile(io.BytesIO(raw)); infos = self.z.infolist()
        need(len(infos) <= 100 and len(infos) == len(set(self.z.namelist())), 'NPZ_MEMBERS')
        need(sum(x.file_size for x in infos) < 8*1024*1024, 'NPZ_EXPANSION')
    def get(self, name, shape):
        b = self.z.read(name+'.npy'); need(b[:8] == b'\x93NUMPY\x01\x00', 'NPY_V1')
        n = struct.unpack('<H', b[8:10])[0]; h = ast.literal_eval(b[10:10+n].decode('ascii'))
        need(h == dict(descr='<f4', fortran_order=False, shape=shape), 'ARRAY_SCHEMA:'+name)
        raw = b[10+n:]; need(len(raw) == 4*math.prod(shape), 'ARRAY_BYTES')
        values = [v[0] for v in struct.iter_unpack('<f', raw)]
        need(all(math.isfinite(v) for v in values), 'NONFINITE_SAVED_ARRAY')
        return [F(v) for v in values], raw

def price_apply(profile, raw):
    need(len(raw) == 7 and all(0 <= x <= 1 for x in raw) and abs(sum(raw)-1) <= 1e-5, 'RAW_DOMAIN')
    total = sum(raw); p = [float(x)/total for x in raw]; a = profile['model_weight']
    v = [prior-a*mean+a*x for prior, mean, x in zip(profile['train_prior_probs'], profile['mean_training_raw_probs'], p)]
    total = sum(v); need(all(x >= 0 and math.isfinite(x) for x in v) and abs(total-1) <= 1e-5, 'OUTPUT_DOMAIN')
    return [x/total for x in v]

def calibration_bounds(profile):
    need(profile['profile_id'] == sha(canonical({k:v for k,v in profile.items() if k!='profile_id'})), 'PROFILE_DIGEST')
    pi = list(map(F, profile['train_prior_probs'])); mu = list(map(F, profile['mean_training_raw_probs'])); a = F(profile['model_weight'])
    need(len(pi) == len(mu) == 7 and 0 <= a <= 1, 'PROFILE_DOMAIN')
    c = [x-a*y for x,y in zip(pi,mu)]; need(all(x >= 0 for x in c), 'NONNEGATIVE_INTERCEPTS')
    u, eta, tau = F(1,2**53), F(1,2**1022), F(1,2**16)
    need(F(1e-5) < tau, 'TAU_COVERS_DEPLOYED_GATES')
    raw_upper = (1+u)/(1-tau)+eta; gamma4 = 4*u/(1-4*u)
    errors = [gamma4*(abs(x)+a*abs(y)+a*raw_upper)+4*eta/(1-4*u) for x,y in zip(pi,mu)]
    lows = [max(F(0),max(F(0),x-e)*(1-u)/(1+tau)-eta) for x,e in zip(c,errors)]
    highs = [(x+a*raw_upper+e)*(1+u)/(1-tau)+eta for x,e in zip(c,errors)]
    excluded = {str(i):[j for j in range(7) if j != i and lows[j] > highs[i]] for i in range(7)}
    possible = [i for i in range(7) if not excluded[str(i)]]
    ideal = [i for i in range(7) if all(c[i]+a > c[j] if j<i else c[i]+a >= c[j] for j in range(7) if j!=i)]
    vertices = []
    for i in range(7):
        values = price_apply(profile,[float(i==j) for j in range(7)])
        winner = max(range(7),key=lambda j:values[j]); need(winner in possible,'VERTEX_OUTSIDE_BOUND')
        vertices.append(dict(vertex=i,winner=winner,output=values)); COUNTS['calibrator_vertex_evaluations'] += 1
    counts = profile['real_target_class_counts']; n = profile['training_rows']; need(sum(counts)==n==32,'TRAIN_COUNTS')
    hits = sum(counts[i] for i in possible)
    brier = [max(F(0),1-highs[y])**2+sum((lows[j]**2 for j in range(7) if j!=y),F(0)) for y in range(7)]
    return dict(profile_id=profile['profile_id'],adapter_sha256=profile['adapter_sha256'],alpha=ratio(a),
        intercepts=list(map(ratio,c)),ideal_simplex_argmax_support=ideal,binary64_argmax_possible_outer_set=possible,
        binary64_output_intervals=[dict(lower=ratio(lo),upper=ratio(hi)) for lo,hi in zip(lows,highs)],
        excluded_class_dominators=excluded,exact_machine_vertices=vertices,original_32_label_counts=counts,
        original_training_hit_upper_bound=hits,original_training_accuracy_upper_bound=ratio(F(hits,n)),
        mathematical_Brier_of_represented_outputs_lower_bound=ratio(sum((counts[y]*brier[y] for y in range(7)),F(0))/n),
        bound_constants=dict(unit_roundoff=ratio(u),underflow_allowance=ratio(eta),sum_envelope=ratio(tau),gamma4=ratio(gamma4)),
        scope='Frozen valid profile, any accepted raw probabilities. An outer bound for network outputs; refitting changes the profile. No independent quality result.')

def log5_interval():
    x = F(2,3); term = x; lower = F(0); n = 128
    for k in range(n): lower += 2*term/(2*k+1); term *= x*x
    return lower,lower+2*term/((2*n+1)*(1-x*x))

def minimum_edit_interval(d,h2,lower,upper,top):
    if h2 == 0: return dict(editable_hidden_zero=True,
        margin_proven_in_ACT_band=upper<=d<=top,
        threshold_interval_overlap=lower<=d<upper,
        margin_proven_outside_ACT_band=d<lower or d>top)
    if d < lower: lo,hi = lower-d,upper-d
    elif d > top: lo=hi=d-top
    else: lo,hi = F(0),max(F(0),upper-d)
    return dict(editable_hidden_zero=False,
        minimum_effective_Frobenius_squared_lower=ratio(lo*lo/(2*h2)),
        minimum_effective_Frobenius_squared_upper=ratio(hi*hi/(2*h2)))

def analyze(p):
    raw = {k:read(v) for k,v in p['inputs'].items()}
    r = json.loads(raw['forward_result']); meta = json.loads(raw['calibration_projection'])
    need(r['passed'] is True and r['status']=='PASSED_HISTORICAL_RECONSTRUCTION','FORWARD_QUALIFICATION')
    need(r['counts']['full_forward_completed']==r['counts']['encoder_calls']==6,'FROZEN_COUNTS')
    need(r['activation_file']['sha256']==p['inputs']['activations']['sha256'],'CAPTURE_BINDING')
    need(meta['sha256']==p['current_manifest_sha256'] and meta['bytes']==219353,'PROFILE_MANIFEST_BINDING')
    matches = {x['key']:x['value'] for x in meta['matches']}
    current = matches['/price_calibration']; parent = matches['/parent_calibration_comparator/calibration']
    need(current['adapter_sha256']==p['current_adapter_sha256'] and parent['adapter_sha256']==p['parent_adapter_sha256'],'PROFILE_ENDPOINTS')
    calibration = dict(current=calibration_bounds(current),same_rows_parent=calibration_bounds(parent))
    reconstructed=[]
    for row in r['endpoint_results']:
        if row['endpoint']=='current':
            computed=price_apply(current,row['raw_price_probs']); saved=row['price_probs']
            error=max(abs(x-y) for x,y in zip(computed,saved))
            need(error<=2**-40,'SAVED_CALIBRATION_FIXED_TOLERANCE')
            reconstructed.append(dict(input_key=row['input_key'],exact_match=computed==saved,
                max_absolute_error=error,tolerance_absolute=2**-40,
                max_binary64_word_distance=max(abs(struct.unpack('<Q',struct.pack('<d',x))[0]-struct.unpack('<Q',struct.pack('<d',y))[0]) for x,y in zip(computed,saved)),
                note='Cross-Python-version diagnostic; bitwise equivalence is not assumed.'))
            COUNTS['saved_calibrated_output_reconstructions'] += 1
    act,basis = Arrays(raw['activations']),Arrays(raw['head_basis'])
    w,_ = basis.get('ACT_final__base_weight',(2,256)); b,_ = basis.get('ACT_final__base_bias',(2,))
    contrast = [w[i]-w[256+i] for i in range(256)]; bias=b[0]-b[1]; base_norm2=norm2(w)
    need(base_norm2>0,'NONZERO_BASE_NORM'); layer_limit=F(0.005); cap2=layer_limit**2*base_norm2
    lnlo,lnhi=log5_interval(); temperature=F(2688.9150390625)
    lower,upper,top=temperature*lnlo,temperature*lnhi,10*temperature
    rows=[]; internals={}; factor_bytes={}
    for row in r['endpoint_results']:
        key,ep=row['input_key'],row['endpoint']; prefix=key+'__'+ep+'__'
        if ep!='parent':
            need(F(row['action_inference']['training_only_temperature'])==temperature,'SAVED_ACT_TEMPERATURE')
        h,hr=act.get(prefix+'act_hidden256',(1,256)); z,_=act.get(prefix+'act_logits',(1,2))
        a,ar=basis.get(ep+'__model.act_head.2.A',(1,64)); bb,br=basis.get(ep+'__model.act_head.2.B',(2,1))
        factor_bytes[ep]=ar+br; u=[(bb[0]-bb[1])*x for x in a]; h2=norm2(h[:64])
        base=dot(contrast,h)+bias; adapter=dot(u,h[:64]); ideal=base+adapter; observed=z[0]-z[1]
        COUNTS['exact_affine_contrasts']+=1; COUNTS['exact_adapter_contrasts']+=1
        absolute=minimum_edit_interval(base,h2,lower,upper,top); relative=minimum_edit_interval(ideal,h2,lower,upper,top)
        relative['interval_scope']='Unconstrained effective-matrix change; a lower bound for a rank-one final adapter.'
        relative['rank_one_upper_attainable_in_exact_real_algebra']=sum(bb)==0 and (h2>0 or relative['margin_proven_in_ACT_band'])
        absolute['rank_one_upper_attainable_in_exact_real_algebra']=h2>0 or absolute['margin_proven_in_ACT_band']
        if not absolute['editable_hidden_zero']:
            v=absolute['minimum_effective_Frobenius_squared_lower']; minimum2=F(int(v['numerator']),int(v['denominator']))
            absolute['nominal_real_layer_budget_excluded']=minimum2>cap2
            absolute['minimum_relative_Frobenius_lower_display']=math.sqrt(float(minimum2/base_norm2))
        rows.append(dict(input_key=key,endpoint=ep,hidden_raw_sha256=sha(hr),actual_ACT_margin=ratio(observed),
            exact_real_base_margin=ratio(base),exact_real_adapter_margin=ratio(adapter),exact_real_total_margin=ratio(ideal),
            actual_minus_exact_real_rounding_residual=ratio(observed-ideal),hidden64_squared_norm=ratio(h2),
            effective_contrast_squared_norm=ratio(norm2(u)),B_zero_common_mode_exact=sum(bb)==0,
            minimum_final_adapter_for_ACT_ideal_real=absolute,minimum_change_from_current_for_ACT_ideal_real=relative,
            actual_research_recommendation=(row.get('action_inference') or {}).get('recommendations'),
            ACT_crossing_is_not_a_quality_objective=True))
        internals[(key,ep)]=(h,u,ideal,observed)
    decompositions=[]
    for key in sorted({row['input_key'] for row in rows}):
        hp,up,ip,op=internals[(key,'parent')]; hc,uc,ic,oc=internals[(key,'current')]
        reference=contrast[:]; reference[:64]=[reference[i]+up[i] for i in range(64)]
        representation=dot(reference,[x-y for x,y in zip(hc,hp)])
        adapter=dot([x-y for x,y in zip(uc,up)],hc[:64]); need(representation+adapter==ic-ip,'IDEAL_DECOMPOSITION')
        rounding=(oc-ic)-(op-ip); need(representation+adapter+rounding==oc-op,'OBSERVED_DECOMPOSITION')
        decompositions.append(dict(input_key=key,PRICE_mediated_hidden_effect_ideal=ratio(representation),
            ACT_adapter_effect_at_current_hidden_ideal=ratio(adapter),difference_of_numerical_residuals=ratio(rounding),
            actual_total_margin_change=ratio(oc-op)))
        COUNTS['exact_representation_decompositions']+=1
    return dict(schema='hepta.saved-pocket4-output-geometry.v1',passed=True,
        scope='Post-exposure mathematical analysis of retained six full forwards. No new model, candidate or quality evaluation.',
        calibration=calibration,ACT_rows=rows,ACT_current_parent_decomposition=decompositions,
        saved_current_calibration_reconstruction=reconstructed,
        all_three_child_ACT_factor_bytes_equal=len({v for k,v in factor_bytes.items() if k!='parent'})==1,
        ACT_base_weight_squared_norm=ratio(base_norm2),nominal_real_effective_layer_budget_squared=ratio(cap2),
        nominal_layer_limit_binary64_value_as_rational=ratio(layer_limit),
        ACT_ideal_threshold=dict(temperature=ratio(temperature),lower_ln5_bound=ratio(lower),upper_ln5_bound=ratio(upper),upper_OOD_margin=ratio(top),positive_series_terms=128),
        ACT_budget_scope='Exact real BA and fixed actual hidden, nominal base-centered layer norm. Not a proof for rounded merged-F32 norm_report, unmerged F32 execution, global norm or independent quality.',
        counts=COUNTS,input_pins=p['inputs'])

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--protocol',required=True)
    parser.add_argument('--protocol-sha256',required=True); parser.add_argument('--output',required=True); args=parser.parse_args()
    start=time.monotonic(); cpu=time.process_time(); out=Path(args.output); out.mkdir(mode=0o700,parents=False,exist_ok=False)
    raw=Path(args.protocol).read_bytes(); need(sha(raw)==args.protocol_sha256,'PROTOCOL_PIN'); p=json.loads(raw)
    need(sha(Path(__file__).read_bytes())==p['worker_sha256'],'WORKER_PIN'); code=1
    try: result=analyze(p); code=0
    except BaseException as exc:
        import traceback
        result=dict(passed=False,error=str(exc),traceback=traceback.format_exc(),counts=COUNTS)
    result.update(protocol_sha256=sha(raw),cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,python=platform.python_version(),
        cpu_affinity=sorted(os.sched_getaffinity(0)),rlimit_cpu=resource.getrlimit(resource.RLIMIT_CPU),rlimit_as=resource.getrlimit(resource.RLIMIT_AS))
    write(out/'RESULT.json',result)
    print(json.dumps({k:result[k] for k in ('passed','counts','cpu_seconds','wall_seconds')}),flush=True)
    return code

if __name__=='__main__':
    def alarm(_signal,_frame): raise TimeoutError('saved arithmetic wall30')
    signal.signal(signal.SIGALRM,alarm); signal.alarm(30)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(15,15)); resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    raise SystemExit(main())
