"""One bounded analysis of retained HCSN checkpoints and original saved outputs.
No new body forward/state/label, training, candidate creation or deployment.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
from fractions import Fraction as F

KEY = 'wsp601614-hcsn-saved-checkpoints-analysis-20261220-v1'
ROOT = Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
CPU0, WALL0 = time.process_time(), time.monotonic()
COUNTS = {'original_files_verified': 0, 'checkpoint_parameter_words': 0,
          'saved_trace_steps_read': 0, 'saved_cell_states_read': 0,
          'saved_FIFO_word_comparisons': 0, 'saved_QVI_feature_head_replays': 0,
          'saved_shadow_linear_head_replays': 0, 'exact_shadow_linear_predictions': 0,
          'new_body_steps': 0, 'new_labels': 0, 'training_steps': 0,
          'optimizer_calls': 0, 'candidate_models_created': 0}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def js(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()

def f64(word):
    value=struct.unpack('<d',struct.pack('<Q',word))[0]
    need(math.isfinite(value),'finite original word')
    return value

def rat(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator),
            'approximation':float(value)}

def write_once(name, raw):
    fd=os.open(ROOT/'analysis'/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        left=memoryview(raw)
        while left:
            n=os.write(fd,left);need(n>0,'complete output');left=left[n:]
        os.fsync(fd)
    finally:
        os.close(fd)

def describe(values):
    need(values and all(math.isfinite(x) for x in values),'finite observed range')
    return {'count':len(values),'minimum':min(values),'maximum':max(values)}

def parameters(raw):
    need(len(raw)==1526 and raw[:8]==b'HCSNQ001','actual QVI model format')
    need(struct.unpack_from('>5I',raw,8)==(1,1,7,166,1),'format header')
    need(struct.unpack_from('>6H',raw,28)==(8,4,5,10,40,8),'topology')
    need(struct.unpack_from('<11d',raw,40)==(-.5,.25,.5,1.,.2,.1,-.45,-.05,1.5,2.,.05),
         'original physical and grid constants')
    expected=[(2,4,5,20),(1,8,1,8),(2,8,2,16),(1,24,1,24),(1,8,1,8),(2,8,10,80),(1,10,1,10)]
    need([struct.unpack_from('>3HI',raw,128+10*i) for i in range(7)]==expected,'seven tensor shapes')
    words=struct.unpack_from('<166Q',raw,198)
    values=[f64(w) for w in words]
    COUNTS['checkpoint_parameter_words']+=166
    return words,values

def saved_trace(name, model, raw):
    need(raw[:8]==b'HCSNQT01','actual trace format')
    batch,length=struct.unpack_from('>2I',raw,8)
    need((batch,length)==(1,80),'frozen trace extent')
    need(len(raw)==16+(length*5+length*448+26)*8,'whole original trace')
    input_raw=raw[16:16+length*40]
    need(all(math.isfinite(x) for x in struct.unpack('<400d',input_raw)),'finite saved input')
    words=[struct.unpack_from('<448Q',raw,16+length*40+tick*448*8) for tick in range(length)]
    trace=[[f64(w) for w in row] for row in words]
    tail=struct.unpack_from('<26d',raw,16+length*40+length*448*8)
    need(all(math.isfinite(x) for x in tail),'finite original tail')
    ranges={name:describe([x for row in trace for x in row[lo:hi]]) for name,lo,hi in
            [('boundary',0,8),('observations',8,24),('drive',24,32),('target',32,40),('velocity',40,48)]}
    ages=[];mass_errors=[];step_errors=[];fifo_equal=0
    for tick,row in enumerate(trace):
        for cell in range(8):
            active=row[48+40*cell:48+40*(cell+1)]
            age=row[368+8*cell:368+8*(cell+1)]
            ages.append(sum(age))
            mass_errors.append(abs(sum(active)+sum(age)+row[432+cell]-1.))
            if tick:
                step_errors.append(abs(row[cell]-(trace[tick-1][cell]+(.1/8)*row[40+cell])))
                for j in range(7):
                    fifo_equal+=int(words[tick][368+8*cell+j]==words[tick-1][368+8*cell+j+1])
                    COUNTS['saved_FIFO_word_comparisons']+=1
    features,logits,events=tail[:8],tail[8:18],tail[18:26]
    replay=[]
    for out in range(10):
        value=model[156+out]
        for i,feature in enumerate(features):
            value+=feature*model[76+i*10+out]
        replay.append(value)
    COUNTS['saved_trace_steps_read']+=length
    COUNTS['saved_cell_states_read']+=length*8
    COUNTS['saved_QVI_feature_head_replays']+=1
    drives=[x for row in trace for x in row[24:32]]
    targets=[x for row in trace for x in row[32:40]]
    return {'name':name,'batch':batch,'ticks':length,'input_sha256':sha(input_raw),
            'observed_ranges':ranges,'absolute_drive_ge8':sum(abs(x)>=8 for x in drives),
            'absolute_drive_ge16':sum(abs(x)>=16 for x in drives),
            'targets_within_1e6_fraction_of_boundary':sum(min((x+.45)/.4,(-.05-x)/.4)<=1e-6 for x in targets),
            'age_mass':describe(ages),'saved_mass_maximum_abs_error':max(mass_errors),
            'saved_FIFO_pairs_equal':fifo_equal,'saved_FIFO_pairs':79*8*7,
            'boundary_step_maximum_abs_error':max(step_errors),'saved_features':list(features),
            'saved_logits':list(logits),'saved_event_count':list(events),'replayed_head_logits':replay,
            'head_replay_maximum_abs_error':max(abs(a-b) for a,b in zip(logits,replay)),
            'full_forward_or_label_accuracy_recomputed':False}

def shadow(raws):
    artifact=json.loads(raws['hcsn-readout-artifact.json'])
    contract=json.loads(raws['hcsn-readout-contract.json'])
    rows=json.loads(raws['hcsn-readout-rows.json'])
    need(len(rows)==48 and all(len(row)==10 for row in rows),'complete original48 rows')
    need(artifact['flow']==contract['base']['flow'],'unchanged complete flow')
    row_words=b''.join(struct.pack('<Q',w) for row in rows for w in row)
    need(sha(row_words)=='d18bbe4f83ca66bf26bee56afe2088f290879cd55c76c664b715bf8b1467d928','same original row words')
    def head(h):
        need(h['weight']['shape']==[1,7] and h['bias']['shape']==[1],'same eight-word readout')
        return [f64(w) for w in h['weight']['bits']],f64(h['bias']['bits'][0])
    bw,bb=head(contract['base']['readout']);cw,cb=head(artifact['readout'])
    base_sq=candidate_sq=cross=direction_sq=F(0)
    worsened=[];improved=[];equal=[];details=[]
    max_base=max_candidate=0.;pointwise_upper=F(1)
    for i,words in enumerate(rows):
        v=[f64(w) for w in words];x,y=v[:7],v[7]
        base,candidate=bb,cb
        for j in range(7):
            base+=bw[j]*x[j];candidate+=cw[j]*x[j]
        COUNTS['saved_shadow_linear_head_replays']+=2
        max_base=max(max_base,abs(base-v[8]));max_candidate=max(max_candidate,abs(candidate-v[9]))
        be=F(bb)+sum((F(bw[j])*F(x[j]) for j in range(7)),F(0))-F(y)
        ce=F(cb)+sum((F(cw[j])*F(x[j]) for j in range(7)),F(0))-F(y)
        COUNTS['exact_shadow_linear_predictions']+=2
        d=ce-be;base_sq+=be*be;candidate_sq+=ce*ce;cross+=be*d;direction_sq+=d*d
        difference=ce*ce-be*be
        (worsened if difference>0 else improved if difference<0 else equal).append(i)
        if d:
            pointwise_upper=min(pointwise_upper,max(F(0),-2*be/d))
        details.append({'row':i,'exact_base_error':rat(be),'exact_candidate_error':rat(ce),
                        'exact_squared_error_change':rat(difference),
                        'sequential_F64_base':base,'sequential_F64_candidate':candidate})
    return {'rows':48,'held_episodes_in_original_contract':contract['held_episodes'],
            'training_episodes_in_original_contract':contract['training_episodes'],
            'all_rows_previously_public_and_exposed':True,'new_independent_holdout':False,
            'source_observation_law':'LegacyStepInitialActiveRisk',
            'full_population_feature_generation_reproduced':False,
            'exact_real_base_MSE':rat(base_sq/48),'exact_real_candidate_MSE':rat(candidate_sq/48),
            'exact_real_MSE_change':rat((candidate_sq-base_sq)/48),
            'worsened_rows':worsened,'improved_rows':improved,'equal_rows':equal,
            'maximum_abs_base_vs_retained_prediction':max_base,
            'maximum_abs_candidate_vs_retained_prediction':max_candidate,
            'fixed_direction_MSE_curve':{'constant':rat(base_sq/48),'linear':rat(2*cross/48),
                'quadratic':rat(direction_sq/48),'pointwise_no_worse_alpha_upper_bound':rat(pointwise_upper),
                'definition':'exact real head interpolation of stored binary64 weights; alpha in [0,1]',
                'FP64_interpolation_plateaus_not_excluded':True,
                'new_interpolated_checkpoint_created_or_selected':False},'all_rows':details}

def main():
    for key,value in ((resource.RLIMIT_CPU,(10,12)),(resource.RLIMIT_AS,(256<<20,256<<20)),
                      (resource.RLIMIT_FSIZE,(1<<20,1<<20)),(resource.RLIMIT_NOFILE,(32,32)),
                      (resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(key,value)
    signal.alarm(15)
    need(sys.flags.isolated and len(sys.argv)==1,'isolated one-shot analysis')
    p_raw=(ROOT/'ANALYSIS_PROTOCOL.json').read_bytes();p=json.loads(p_raw)
    need(p['key']==KEY and sha(Path(__file__).read_bytes())==p['worker_sha256'],'frozen worker')
    pins_raw=(ROOT/'SOURCE_PINS.json').read_bytes()
    need(sha(pins_raw)==p['source_pins_sha256'],'complete frozen input inventory')
    pins=json.loads(pins_raw)['files'];raws={}
    for item in pins:
        raw=Path(item['path']).read_bytes()
        need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'complete original file')
        raws[item['name']]=raw;COUNTS['original_files_verified']+=1
    (ROOT/'analysis').mkdir(mode=0o700,exist_ok=False)
    write_once('CLAIM.json',js({'key':KEY,'protocol_sha256':sha(p_raw),'counts':dict(COUNTS)}))
    result={'key':KEY,'completed':False,'protocol_sha256':sha(p_raw)}
    try:
        export=json.loads(raws['TRAINED_EXPORT.json']);models={};traces=[]
        for name in ('trained_raw','trained_anchored_folded'):
            expected=next(x for x in export['models'] if x['name']==name)
            need(sha(raws[name+'.hcsnq'])==expected['model_sha256'],'same actual exported checkpoint')
            models[name]=parameters(raws[name+'.hcsnq'])
            traces.append(saved_trace(name,models[name][1],raws[name+'.golden']))
        groups=[('input',0,20),('drive_bias',20,28),('positive_gain_raw',28,44),('self_boundary',44,52),
                ('cross_boundary',52,68),('initial_boundary',68,76),('readout_weight',76,156),('readout_bias',156,166)]
        aw,av=models['trained_raw'];bw,bv=models['trained_anchored_folded']
        differences=[{'role':name,'begin':lo,'end':hi,'word_differences':sum(aw[i]!=bw[i] for i in range(lo,hi)),
                      'maximum_absolute_parameter_difference':max(abs(av[i]-bv[i]) for i in range(lo,hi))}
                     for name,lo,hi in groups]
        result.update({'QVI_traces':traces,'QVI_parameter_group_comparison':differences,
                       'same_saved_QVI_input':traces[0]['input_sha256']==traces[1]['input_sha256'],
                       'original_development_accuracies_read_not_rerun':[
                           {'name':x['name'],'accuracy':x['torch_accuracy']} for x in export['models']],
                       'shadow':shadow(raws),'completed':True})
        for item in pins:
            raw=Path(item['path']).read_bytes()
            need(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'input unchanged after analysis')
        result['all_original_inputs_unchanged']=True
    except BaseException as exc:
        result['completed']=False
        result['error']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result.update({'counts':dict(COUNTS),'process_CPU_seconds_snapshot':time.process_time(),
                   'analysis_CPU_seconds':time.process_time()-CPU0,'analysis_wall_seconds':time.monotonic()-WALL0,
                   'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    write_once('RESULT.json',js(result));signal.alarm(0)
    print(json.dumps({k:result[k] for k in ('key','completed','counts','analysis_CPU_seconds','analysis_wall_seconds')}))
    return 0 if result['completed'] else 2

if __name__=='__main__':
    raise SystemExit(main())
