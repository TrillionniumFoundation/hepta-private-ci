"""One frozen seven-class certificate and replay of existing PRICE receipts."""
import time
ENTRY_WALL = time.monotonic()
import argparse
import ast
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import struct
import sys
import traceback
import zipfile

COUNTS = {'exact_RNE64_midpoint_checks':0, 'ideal_class_criteria':0,
          'coefficient_threshold_pairs':0, 'float_exclusion_pairs':0,
          'vertex_replays':0, 'existing_training_replays':0,
          'neural_forward':0, 'gradient_calls':0, 'parameter_edits':0,
          'fresh_rows':0, 'parameter_searches':0}

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def unique(pairs):
    value={}
    for k,v in pairs:
        need(k not in value, 'duplicate JSON key')
        value[k]=v
    return value

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',',':'),
                      ensure_ascii=False, allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(path):
    raw=Path(path).read_bytes()
    return {'bytes':len(raw), 'sha256':sha(raw)}

def word(x):
    need(type(x) is float and math.isfinite(x), 'finite F64 word')
    return struct.unpack('<Q', struct.pack('<d',x))[0]

def packed(x):
    x=F(x)
    return {'numerator_hex':hex(x.numerator), 'denominator_hex':hex(x.denominator),
            'display':float(x)}

def rne(x):
    x=F(x); value=float(x)
    need(math.isfinite(value), 'finite proposed RN word')
    lo=F(math.nextafter(value,-math.inf)); hi=F(math.nextafter(value,math.inf))
    lower=(lo+F(value))/2; upper=(hi+F(value))/2
    even=not(word(value)&1)
    need(lower<x<upper or even and x in (lower,upper), 'exact RN-even midpoint check')
    COUNTS['exact_RNE64_midpoint_checks']+=1
    return value

def write(path,value,raw=False):
    value=value if raw else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(value)
    need(Path(path).read_bytes()==value,'complete artifact readback')

def guard():
    need(time.process_time()<=4.5 and time.monotonic()-ENTRY_WALL<=14,'fixed calculation budget')

def profile_validate(candidate, source, adapter):
    need(sha(canonical({k:v for k,v in candidate.items() if k!='candidate_id'}))==candidate['candidate_id'],
         'canonical complete candidate identity')
    need(candidate['objective']['schema']=='heptatrader.laya-resident-objective.v8','actual objectivev8')
    p=candidate['price_calibration']
    need(sha(canonical({k:v for k,v in p.items() if k!='profile_id'}))==p['profile_id'],'canonical calibration identity')
    tree=ast.parse(source)
    specs=[ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id=='SPEC' for t in n.targets)]
    need(len(specs)==1 and p['fit_spec']==specs[0],'complete literal source fit specification')
    need(p['schema']=='heptatrader.laya-price-calibration.v3' and
         p['output_profile']==candidate['price_output_profile']=='FROZEN_SAME_PRICE_TRAIN_ROWS_CENTERED_BRIER_V3',
         'actual bound v3 profile')
    need(p['adapter_sha256']==candidate['adapter_sha256']==sha(adapter) and p['parent_id']==candidate['parent_id'],
         'adapter and parent identity')
    need(p['calibration_is_train_only'] is True and p['future_value_proven'] is False and
         p['additional_independent_training_rows']==0 and p['model_or_trading_authority'] is False and
         p['raw_logits_scope']=='ACTUAL_FINAL_CHILD_PRICE_TRAINING_FORWARD_PASSES','train-only final-child scope')
    n=p['training_rows']; counts=p['real_target_class_counts']
    need(n==32 and len(counts)==7 and all(type(x) is int and x>=0 for x in counts) and sum(counts)==n,'all32 counts')
    need(p['train_prior_probs']==[(c+1)/(n+7) for c in counts],'actual Laplace prior')
    prior=p['train_prior_probs']; mean=p['mean_training_raw_probs']; a=p['model_weight']; cap=p['model_weight_max']
    need(len(mean)==7 and all(type(v) is float and math.isfinite(v) and 0<=v<=1 for v in prior+mean),
         'finite stored parameter arrays')
    need(abs(sum(mean)-1)<=1e-12 and type(a) is float and 0<a<=cap<=1,'actual positive bounded coefficient')
    maximum=min([1.]+[v/m for v,m in zip(prior,mean) if m>v])
    for _ in range(8):
        if all(v-maximum*m>=0 for v,m in zip(prior,mean)):
            break
        maximum=math.nextafter(maximum,0.)
    else:
        raise ValueError('source maximum correction did not terminate')
    need(maximum==cap,'actual source ceiling')
    numerator=p['quadratic_numerator']; denominator=p['quadratic_denominator']
    need(all(type(v) is float and math.isfinite(v) for v in (numerator,denominator)) and denominator>0 and
         a==min(cap,max(0.,numerator/denominator)),'recorded scalar minimizer identity, not a refit')
    receipts=candidate['final_price_raw_forward_receipts']
    need(len(receipts)==32 and len({r['training_row_id'] for r in receipts})==32,'all unique32 stored rows')
    need(sha(canonical(sorted(r['training_row_id'] for r in receipts)))==p['training_row_ids_digest'],'original row ID digest')
    need(sha(canonical([{'row_id':r['training_row_id'],'raw_probs':r['raw_probs']} for r in receipts]))==p['raw_probability_receipt_digest'],
         'complete ordered raw probability receipt identity')
    need([sum(r['target_class']==j for r in receipts) for j in range(7)]==counts,'stored target histogram')
    need(all(type(r['target_class']) is int and 0<=r['target_class']<7 and
             r['anchor_ms']<r['outcome_available_at_ms']<=p['training_cutoff_ms'] and
             r['price_input_profile']=='LEGACY_RAW_CAUSAL_QUOTES_V1' for r in receipts),'recorded causal raw profile scope')
    return p,receipts

def source_value(pi, mean, a, r):
    product=rne(F(a)*F(mean))
    intercept=rne(F(pi)-F(product))
    signal_value=rne(F(a)*F(r))
    return rne(F(intercept)+F(signal_value))

def source_apply(p, raw):
    need(type(raw) is list and len(raw)==7 and all(type(v) in (float,int) and math.isfinite(v) and 0<=v<=1 for v in raw)
         and abs(sum(raw)-1)<=1e-5,'original source input probability gate')
    total=sum(raw)
    need(.5<total<1.5,'source admission relaxed denominator bound')
    r=[rne(F(float(v))/F(total)) for v in raw]
    values=[source_value(pi,mu,p['model_weight'],v) for pi,mu,v in zip(p['train_prior_probs'],p['mean_training_raw_probs'],r)]
    normalizer=sum(values)
    need(all(math.isfinite(v) and v>=0 for v in values) and abs(normalizer-1)<=1e-5 and .5<normalizer<1.5,
         'original source output probability gate')
    output=[rne(F(v)/F(normalizer)) for v in values]
    winner=min(range(7),key=lambda j:(-output[j],j))
    return {'normalized_raw':r, 'pre_normalization':values, 'output':output, 'first_index_argmax':winner}

def calculate(p, raw, out):
    candidate=parse(raw['candidate']); profile,receipts=profile_validate(candidate,raw['v3_source'].decode(),raw['adapter'])
    pi=list(map(F,profile['train_prior_probs'])); mu=list(map(F,profile['mean_training_raw_probs']))
    a=F(profile['model_weight']); cap=F(profile['model_weight_max'])
    c=[pi[j]-a*mu[j] for j in range(7)]
    classes=[]
    for j in range(7):
        guard(); others=[k for k in range(7) if k!=j]
        margin=c[j]+a-max(c[k] for k in others)
        COUNTS['ideal_class_criteria']+=1
        thresholds=[]
        for k in others:
            den=1-mu[j]+mu[k]; need(den>0,'positive actual coefficient threshold denominator')
            thresholds.append((pi[k]-pi[j])/den)
            COUNTS['coefficient_threshold_pairs']+=1
        amin=max([F()]+thresholds)
        classes.append({'class':j,'exact_intercept':packed(c[j]),'maximum_minimum_winning_margin':packed(margin),
                        'can_be_a_maximizer_in_ideal_simplex':margin>=0,
                        'unique_winner_at_own_vertex':margin>0,
                        'minimum_alpha_for_ideal_reachability':packed(amin),
                        'reachable_somewhere_under_fixed_mean_prior_stored_cap':amin<=cap})
    endpoints=[]
    for j in range(7):
        lo=source_value(float(pi[j]),float(mu[j]),float(a),0.)
        hi=source_value(float(pi[j]),float(mu[j]),float(a),2.)
        need(0<=lo<=hi<=1,'bounded actual F64 source endpoints')
        endpoints.append((lo,hi))
    exclusions=[]
    for j in range(7):
        witnesses=[]
        for k in range(7):
            if k==j: continue
            COUNTS['float_exclusion_pairs']+=1
            d=F(endpoints[k][0])-F(endpoints[j][1])
            normalized_lower=d/2-F(1,2**50)
            if normalized_lower>0:
                witnesses.append({'dominating_class':k,'pre_normalization_gap_lower':packed(d),
                                  'post_RN_normalization_gap_lower':packed(normalized_lower)})
        exclusions.append({'class':j,'source_excluded_for_all_accepted_raw_vectors':bool(witnesses),
                           'all_dominance_witnesses':witnesses})
    vertices=[]
    for j in range(7):
        vv=source_apply(profile,[float(k==j) for k in range(7)])
        vertices.append({'one_hot_class':j,**vv}); COUNTS['vertex_replays']+=1
    rows=[]
    for i,record in enumerate(receipts):
        guard(); result=source_apply(profile,record['raw_probs'])
        raw_winner=min(range(7),key=lambda j:(-record['raw_probs'][j],j))
        rows.append({'index':i,'training_row_id':record['training_row_id'], 'target_class':record['target_class'],
                     'raw_first_index_argmax':raw_winner, **result})
        COUNTS['existing_training_replays']+=1
    ideal=[x['class'] for x in classes if x['can_be_a_maximizer_in_ideal_simplex']]
    not_excluded=[x['class'] for x in exclusions if not x['source_excluded_for_all_accepted_raw_vectors']]
    cap_classes=[x['class'] for x in classes if x['reachable_somewhere_under_fixed_mean_prior_stored_cap']]
    expected=p['expected_fixed_counts']
    need(all(COUNTS[k]==v for k,v in expected.items()),'complete fixed operation counts')
    need(set(ideal)<=set(not_excluded),'ideal reachability not contradicted by conservative source bound')
    need(all(r['first_index_argmax'] in not_excluded for r in rows+vertices),'all scalar replay winners inside certified source class set')
    observed={'raw_hits':sum(r['raw_first_index_argmax']==r['target_class'] for r in rows),
              'calibrated_hits':sum(r['first_index_argmax']==r['target_class'] for r in rows),
              'calibrated_argmax_counts':[sum(r['first_index_argmax']==j for r in rows) for j in range(7)]}
    historic=candidate['price_calibration_training_measurement']
    need(observed['raw_hits']==historic['models']['raw_child']['hits'] and observed['calibrated_hits']==historic['models']['calibrated_child']['hits'],
         'integer hit replay equals existing manifest observation')
    write(out/'ALL32_REPLAY_PRIVATE.json', rows)
    write(out/'ALL7_VERTEX_REPLAYS.json',vertices)
    write(out/'EXACT_CLASS_CERTIFICATES.json',{'ideal':classes,'source_exclusions':exclusions,
        'source_endpoints':[{'class':j,'lower_word':format(word(lo),'016x'),'upper_word':format(word(hi),'016x'),
                            'lower':packed(F(lo)),'upper':packed(F(hi))} for j,(lo,hi) in enumerate(endpoints)]})
    return {'status':'COMPLETE_FIXED_CALIBRATOR_CLASS_CERTIFICATE','candidate_id':candidate['candidate_id'],
       'adapter_sha256':candidate['adapter_sha256'],'profile_id':profile['profile_id'],
       'model_weight':packed(a),'stored_model_weight_max':packed(cap),
       'ideal_simplex_reachable_classes':ideal,'source_RN_not_excluded_classes':not_excluded,
       'fixed_mean_prior_counterfactual_cap_reachable_classes':cap_classes,
       'existing32_label_counts':profile['real_target_class_counts'],
       'source_classification_hit_upper_bound_on_these32':sum(profile['real_target_class_counts'][j] for j in not_excluded),
       'scalar_replay_on_existing32':observed,'original_manifest_training_measurement':historic,
       'recorded_quadratic_improvement_display':profile['quadratic_numerator']**2/(32*profile['quadratic_denominator']),
       'numeric_profile':{'python':platform.python_version(),'machine':platform.machine(),'rounding_operation_check':'Every scalar mul/sub/add/div converted by verified exact RNE64 midpoints; Python sum explicitly named, not bitwise remote replay.'},
       'counts':dict(COUNTS),'new_network_forward':False,'new_fit':False,'new_data':False,
       'ACT_parent_raw_calibrated_targets_not_conflated':True,'production_eligible':False}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--protocol',required=True); ap.add_argument('--sha256',required=True)
    args=ap.parse_args(); pp=Path(args.protocol); pr=pp.read_bytes()
    need(sha(pr)==args.sha256,'frozen protocol SHA'); p=parse(pr)
    need(p['status']=='APPROVED_FIXED_CALCULATION' and sys.flags.optimize==0,'single approved fixed calculation')
    out=Path(p['output']); out_owned=False
    reserve=out/'EMERGENCY_RECEIPT.reserve'; reserve_owned=False
    result=None; error=None; members=[]; archive=None; archive_pin=None
    resource.setrlimit(resource.RLIMIT_CPU,(6,7))
    def expired(signum,frame): raise TimeoutError('18wall emergency alarm')
    signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,max(.001,18-(time.monotonic()-ENTRY_WALL)))
    try:
        out.mkdir(parents=True,exist_ok=False); out_owned=True
        need(out.resolve().stat().st_dev!=Path('/tmp').stat().st_dev and shutil.disk_usage(out).free>=2*1024**3,'work volume and2GiB free-space admission')
        with reserve.open('xb') as handle:
            reserve_owned=True
            os.posix_fallocate(handle.fileno(),0,1024**2)
            handle.flush(); os.fsync(handle.fileno())
        need(reserve.stat().st_size==1024**2 and reserve.stat().st_blocks*512>=1024**2,'allocated receipt reserve')
        raw={}
        for name,spec in p['inputs'].items():
            b=Path(spec['path']).read_bytes(); need({'bytes':len(b),'sha256':sha(b)}=={k:spec[k] for k in ('bytes','sha256')},'input pin:'+name);raw[name]=b
        for name,spec in p['sources'].items():
            need(pin(pp.parent/name)==spec,'source pin:'+name)
        result=calculate(p,raw,out)
        result.update(protocol_sha256=args.sha256,input_pins=p['inputs'],source_pins=p['sources'])
        write(out/'RESULT.json',result)
        for name,spec in p['inputs'].items():
            need(pin(spec['path'])=={k:spec[k] for k in ('bytes','sha256')},'unchanged input:'+name)
        for name,spec in p['sources'].items():
            need(pin(pp.parent/name)==spec,'unchanged source:'+name)
    except BaseException as e:
        error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'counts':dict(COUNTS)}
        if reserve_owned:
            try:
                reserve.unlink(); reserve_owned=False
            except BaseException as release_error:
                error['reserve_release_error']=str(release_error)
        if out_owned:
            try:
                write(out/'FAILURE.json',error)
            except BaseException as write_error:
                error['failure_artifact_write_error']=str(write_error)
    try:
        if out_owned:
            for f in sorted(out.iterdir()):
                if f.name==reserve.name: continue
                need(f.is_file() and not f.is_symlink(),'regular evidence file')
                members.append({'name':f.name,**pin(f)})
            write(out/'SCIENTIFIC_MANIFEST.json',{'files':members})
            archive=out/'RETAINED_OUTPUTS.zip'
            with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for row in members: z.write(out/row['name'],row['name'])
            archive_pin=pin(archive)
    except BaseException as e:
        error=error or {'type':type(e).__name__,'message':str(e),'phase':'retention','traceback':traceback.format_exc()}
    if reserve_owned:
        try:
            reserve.unlink(); reserve_owned=False
        except BaseException as e:
            error=error or {'type':type(e).__name__,'message':str(e),'phase':'reserve_release'}
    final_result_pin=None
    try:
        if out_owned and (out/'RESULT.json').exists(): final_result_pin=pin(out/'RESULT.json')
    except BaseException as e:
        error=error or {'type':type(e).__name__,'message':str(e),'phase':'final_result_hash'}
    cpu=time.process_time(); wall=time.monotonic()-ENTRY_WALL
    passed=result is not None and error is None and archive_pin is not None and cpu<=5 and wall<=15
    signal.setitimer(signal.ITIMER_REAL,0)
    receipt={'status':'COMPLETE_WITHIN_BUDGET' if passed else 'FAILED_RETAINED','error':error,
             'CPU_seconds':cpu,'wall_seconds':wall,'counts':dict(COUNTS),'protocol_sha256':args.sha256,
             'result':final_result_pin,'retained_archive':archive_pin,
             'cost_scope':'Whole single process through scientific writes, all source/input/output hashes, ZIP and receipt reserve release; final small cost write/readback/print/exit excluded.',
             'children_created':0,'automatic_retries':0,'output_directory_owned':out_owned}
    if out_owned:
        try:
            write(out/'COMPLETE_COST.json',receipt)
        except BaseException as e:
            passed=False
            receipt.update(status='FAILED_FINAL_RECEIPT_WRITE',final_receipt_error=str(e))
    # A failed admission never mutates a pre-existing output directory. stdout
    # retains the observed cost if a filesystem receipt cannot be written.
    print(json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return 0 if passed else 1

if __name__=='__main__':
    sys.exit(main())
