"""Create-only, frozen-head mechanism diagnostics with complete cost/evidence."""
import argparse, hashlib, importlib.util, io, json, os, platform, resource, signal, struct, sys, time
from pathlib import Path
import numpy as np
import scipy
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'pen_experiment'))
import weight_edit_core as core
from run_fit import Meter, checked, encode, pin, put
import feature_ablations as variants

def maxima(detector,labels):
    return np.stack([detector[:,labels==c].max(axis=1) for c in range(10)],axis=1)

def run(protocol,out,result,meter):
    for r in protocol['inputs'].values(): checked(r)
    before={k:pin(r['path']) for k,r in protocol['inputs'].items()}
    fit=json.loads(checked(protocol['inputs']['fit_result']));evaluation=json.loads(checked(protocol['inputs']['evaluation_result']))
    manifest=json.loads(checked(protocol['inputs']['candidates']));qualification=json.loads(checked(protocol['inputs']['qualification']))
    core.require(fit['execution_completed'] and evaluation['execution_completed'],'completed frozen prior runs')
    core.require(qualification['status']=='PASS' and qualification['source_sha256']==pin(Path(variants.__file__))['sha256'],'same qualified interventions')
    core.require(tuple(protocol['variants'])==variants.VARIANTS and protocol['heads']==['unchanged','direct','CE','NDU'],'fixed complete interventions')
    source=Path(protocol['inputs']['feature_source']['path']);spec=importlib.util.spec_from_file_location('frozen_pen_ablation',source)
    pen=importlib.util.module_from_spec(spec);spec.loader.exec_module(pen)
    artifacts=[];result['artifacts']=artifacts
    def save(name,raw):
        record=put(out,name,raw);artifacts.append(record)
        core.require(sum(r['bytes'] for r in artifacts)<=protocol['budgets']['payload_bytes'],'fixed payload-byte budget')
        return record
    def array(name,values): return save(name+'.f64le',np.ascontiguousarray(values,dtype='<f8').tobytes())
    raw=checked(protocol['inputs']['development'])
    core.require(struct.unpack('>8sIII',raw[:20])==(b'HCSNI01\0',1495,8,10),'same development encoding')
    devxy=np.frombuffer(raw,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5)[:,:,:2].astype(np.float64)
    meter.emit('actual_feature_pass_started',{'examples':1495,'purpose':'recover same frozen TRAIN mean'})
    devfeatures=pen.features(devxy)['mixed'];meter.emit('actual_feature_pass_completed',{'examples':1495})
    train=np.array(fit['preparation']['train_rows'],dtype=np.int64)
    core.require(len(train)==1000 and len(set(train))==1000 and ((train>=0)&(train<1495)).all(),'same TRAIN rows')
    mean=devfeatures[train].mean(0)
    core.require(core.identity(mean)==fit['preparation']['normalizer_mean'],'exact original TRAIN mean; no new fitting')
    result['TRAIN_mean']=array('mean_TRAIN',mean)
    values=np.loadtxt(io.BytesIO(checked(protocol['inputs']['test'])),delimiter=',',dtype=np.int64)
    core.require(values.shape==(3498,17) and ((values[:,:16]>=0)&(values[:,:16]<=100)).all(),'same test coordinates')
    labels=values[:,16].copy();core.require(core.identity(labels)==evaluation['datasets']['labels'],'same external labels')
    xy=values[:,:16].reshape(-1,8,2).astype(np.float64)
    meter.emit('actual_feature_pass_started',{'examples':3498,'purpose':'fixed diagnostic test source features'})
    arms=pen.features(xy);meter.emit('actual_feature_pass_completed',{'examples':3498})
    features=arms['mixed'];source_feature_ids={k:core.identity(v) for k,v in arms.items()}
    core.require(core.identity(features)==evaluation['datasets']['features'],'exact original test features')
    result['baseline_features']=array('baseline_features',features)
    result['source_feature_identities']=source_feature_ids
    groups={};result['groups']=groups;banks={};cache={};baseline_logits={};head_ids={};head_files={}
    entries={r['method']:r for r in manifest['candidates']}
    for head in protocol['heads']:
        record=protocol['inputs']['checkpoint'] if head=='unchanged' else {'path':str(Path(protocol['candidate_directory'])/entries[head]['file']),**{k:entries[head][k] for k in ('bytes','sha256')}}
        checked(record);head_files[record['path']]=pin(record['path'])
        meter.emit('actual_checkpoint_load_started',{'head':head})
        with np.load(record['path'],allow_pickle=False) as z: bank={k:z[k].copy() for k in z.files}
        meter.emit('actual_checkpoint_load_completed',{'head':head});banks[head]=bank;head_ids[head]=core.bank_identity(bank)
        expected=fit['checkpoint_parameter_identities'] if head=='unchanged' else entries[head]['all_parameter_identities']
        core.require(head_ids[head]==expected,'complete frozen head identity')
        def baseline_forward():
            d=features@bank['mixed_W'].T+bank['mixed_b'];return d,maxima(d,bank['labels'])
        detector,score=meter.readout(baseline_forward,3498,'baseline '+head)
        core.require(core.identity(score)==evaluation['methods'][head]['logits'],'same frozen baseline logits')
        cache[head]=detector;baseline_logits[head]=score
        row={'head':head,'variant':'baseline','status':'STARTED','parameters':head_ids[head]};groups[head+'/baseline']=row
        row['detectors']=array(head+'.baseline.detectors',detector);row['logits']=array(head+'.baseline.logits',score)
        row['quality']=core.quality(score,labels)
        core.require(row['quality']['predictions_identity']==evaluation['methods'][head]['predictions_identity'] and row['quality']['terminal_identity']==evaluation['methods'][head]['terminal_identity'],'baseline predictions/terminal parity')
        row['status']='COMPLETE';row['record']=save(head+'.baseline.result.json',encode(row));meter.emit('baseline_evidence_frozen',{'head':head})
    result['head_file_identities']=head_files;result['head_parameter_identities']=head_ids
    for name in protocol['variants'][1:]:
        dynamic=not name.startswith('impute_')
        if dynamic:
            meter.emit('source_counterfactual_started',{'variant':name,'examples':3498})
            trial_features=variants.features_for(arms,name,mean)
            meter.emit('source_counterfactual_completed',{'variant':name,'examples':3498})
            feature_record=array(name+'.features',trial_features)
        else: trial_features=features;feature_record=result['baseline_features']
        for head in protocol['heads']:
            bank=banks[head];saved={k:bank[k].copy() for k in ('mixed_W','mixed_b')}
            key=head+'/'+name;row={'head':head,'variant':name,'status':'STARTED','feature_artifact':feature_record,'counterfactual_type':'source_program' if dynamic else 'actual_parameter_edit'}
            groups[key]=row
            try:
                if not dynamic:
                    c=variants.columns(name);row['parameter_columns']=c.tolist()
                    meter.counts['partial_reference_MAC_attempts']=meter.counts.get('partial_reference_MAC_attempts',0)+3498*430*len(c)
                    meter.emit('partial_reference_started',{'head':head,'variant':name,'examples':3498,'columns':len(c),'MACs':3498*430*len(c)})
                    reference=maxima(cache[head]-(features[:,c]-mean[c])@bank['mixed_W'][:,c].T,bank['labels'])
                    meter.counts['partial_reference_MAC_completions']=meter.counts.get('partial_reference_MAC_completions',0)+3498*430*len(c)
                    meter.emit('partial_reference_completed',{'head':head,'variant':name,'examples':3498,'columns':len(c),'MACs':3498*430*len(c)})
                    row['reference_maxima']=array(head+'.'+name+'.reference_maxima',reference)
                    edited=variants.materialize_imputation(bank,name,mean)
                    meter.emit('actual_parameter_install_started',{'head':head,'variant':name})
                    bank['mixed_W'][:]=edited['mixed_W'];bank['mixed_b'][:]=edited['mixed_b']
                    core.require(core.bank_identity(bank)==core.bank_identity(edited),'complete parameter edit installation')
                    meter.emit('actual_parameter_install_completed',{'head':head,'variant':name})
                    row['edited_W']=array(head+'.'+name+'.mixed_W',bank['mixed_W']);row['edited_b']=array(head+'.'+name+'.mixed_b',bank['mixed_b'])
                row['all_parameter_identities']=core.bank_identity(bank)
                score=meter.readout(lambda:pen.logits(bank,'mixed',trial_features),3498,key)
                row['logits']=array(head+'.'+name+'.logits',score)
                if not dynamic:
                    defect=float(np.max(np.abs(score-reference)));changes=int((score.argmax(1)!=reference.argmax(1)).sum())
                    row['imputation_equivalence']={'max_abs_logit_error':defect,'argmax_differences':changes}
                    core.require(defect<1e-10 and changes==0,'fixed actual edit/feature substitution parity gate')
                row['quality']=core.quality(score,labels)
                original=groups[head+'/baseline']['quality'];old=np.array(original['predictions']);pred=np.array(row['quality']['predictions'])
                row['versus_same_frozen_head']={'correct_delta':row['quality']['correct']-original['correct'],
                  'fixed':int(((pred==labels)&(old!=labels)).sum()),'regressed':int(((pred!=labels)&(old==labels)).sum()),
                  'CE_delta':row['quality']['mean_CE']-original['mean_CE'],'NDU_delta':row['quality']['terminal_NDU']-original['terminal_NDU']}
            except BaseException as error:
                row['error']={'type':type(error).__name__,'message':str(error)};raise
            finally:
                meter.emit('trial_restore_started',{'head':head,'variant':name})
                bank['mixed_W'][:]=saved['mixed_W'];bank['mixed_b'][:]=saved['mixed_b']
                core.require(core.bank_identity(bank)==head_ids[head],'all13 head parameter arrays restored')
                core.require({k:core.identity(v) for k,v in arms.items()}==source_feature_ids,'all original source features unchanged')
                restored=meter.readout(lambda:pen.logits(bank,'mixed',features),3498,'restore '+key)
                core.require(np.array_equal(restored,baseline_logits[head]),'whole original head logits bitwise restored')
                row['restore']={'all13arrays_exact':True,'all_original_source_feature_arrays_exact':True,'all3498logits_exact':True,'logits':core.identity(restored)}
                meter.emit('trial_restore_completed',{'head':head,'variant':name})
            row['status']='COMPLETE';row['record']=save(head+'.'+name+'.result.json',encode(row));meter.emit('trial_evidence_frozen',{'head':head,'variant':name})
    c=meter.counts
    core.require(len(groups)==32 and c['actual_checkpoint_load_completed']==4 and c['actual_feature_pass_completed']==2
       and c['actual_detector_batch_completed']==60 and c['actual_detector_example_completions']==209880
       and c['partial_reference_completed']==12 and c['actual_parameter_install_completed']==12 and c['trial_restore_completed']==28,'complete fixed actual counts')
    core.require(c['partial_reference_MAC_completions']==962649600,'all partial reference MACs counted')
    core.require(all(pin(path)==identity for path,identity in head_files.items()) and before=={k:pin(r['path']) for k,r in protocol['inputs'].items()},'all head and original input files unchanged')
    result['all_head_source_input_files_unchanged']=True;result['complete_quality_groups']=32;result['terminal_words']=32*3498
    result['payload_bytes']=sum(r['bytes'] for r in artifacts);result['partial_reference_MACs']=c['partial_reference_MAC_completions']

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();raw=Path(args.protocol).read_bytes();core.require(hashlib.sha256(raw).hexdigest()==args.sha256,'reviewed fixed protocol')
    protocol=json.loads(raw);here=Path(__file__).resolve().parent
    core.require(protocol['schema']=='hepta.wsp.pen-ablation.protocol.v1','fixed ablation schema')
    for name,record in protocol['sources'].items(): core.require(pin(here/name)==record,'reviewed complete source '+name)
    core.require(all(os.environ.get(k)=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')),'bounded singlethread BLAS')
    out=Path(protocol['output']);out.mkdir(exist_ok=False);start=time.monotonic();cpu=time.process_time()
    result={'schema':'hepta.wsp.pen-ablation.result.v1','status':'FAILED_OR_PARTIAL','execution_completed':False,
      'protocol_sha256':args.sha256,'new_fits':0,'new_candidate_selection':False,'production_adoption':False,
      'scope':'actual PenDigits frozen-head dependency study; not speech CURRENT/Pocket4 or absent financial Belief/Q',
      'test_previously_exposed':True,'new_blind_or_pristine_claimed':False,
      'runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__}}
    meter=Meter(out,result)
    def timeout(_a,_b): raise TimeoutError('fixed180second diagnostic budget')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(180)
    try:
        run(protocol,out,result,meter);result['status']='COMPLETE_FIXED_ACTUAL_PARAMETER_AND_SOURCE_ABLATIONS';result['execution_completed']=True
    except BaseException as error: result['error']={'type':type(error).__name__,'message':str(error)}
    finally:
        signal.alarm(0);meter.close();result.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu,
           peak_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        put(out,'RESULT.private.json',encode(result))
    print(json.dumps({'status':result['status'],'output':str(out),'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}))
    return 0 if result['execution_completed'] else 1

if __name__=='__main__': raise SystemExit(main())
