"""Audit stored full logits with scalar math; no new model or feature calls."""
from collections import Counter
from decimal import Decimal,localcontext
import hashlib,json,math,struct,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent

def require(ok,message):
    if not ok: raise ValueError(message)

def pin(path):
    b=Path(path).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def array(out,record,shape):
    p=out/record['file'];require(pin(p)=={k:record[k] for k in ('bytes','sha256')},'stored binary identity')
    values=np.fromfile(p,dtype='<f8').reshape(shape);require(np.isfinite(values).all(),'finite retained array');return values

def run():
    out=ROOT/'run_v1';r=json.loads((out/'RESULT.private.json').read_text());protocol=json.loads((ROOT/'PROTOCOL.private.json').read_text())
    require(r['execution_completed'] and r['protocol_sha256']==pin(ROOT/'PROTOCOL.private.json')['sha256'],'complete frozen actual run')
    for name,identity in protocol['sources'].items(): require(pin(ROOT/name)==identity,'complete source identity')
    for rec in protocol['inputs'].values(): require(pin(rec['path'])=={k:rec[k] for k in ('bytes','sha256')},'all input identities')
    for rec in r['artifacts']: require(pin(out/rec['file'])=={k:rec[k] for k in ('bytes','sha256')},'all artifact identities')
    labels=[int(line.split(',')[-1]) for line in Path(protocol['inputs']['test']['path']).read_text().splitlines() if line.strip()]
    require(len(labels)==3498,'full labels');groups={};restores=0
    for key,row in r['groups'].items():
        q=row['quality'];scores=array(out,row['logits'],(3498,10))
        require(row['logits']['sha256']==q['logits']['sha256'],'full quality/logit identity')
        predictions=[];terminals=[];briers=[];confusion=[[0]*10 for _ in range(10)]
        for s,label in zip(scores.tolist(),labels):
            prediction=max(range(10),key=lambda j:s[j]);predictions.append(prediction);confusion[label][prediction]+=1
            m=max(s);numerators=[math.exp(v-m) for v in s];denominator=math.fsum(numerators)
            terminals.append(s[label]-(m+math.log(denominator)));probabilities=[v/denominator for v in numerators]
            briers.append(math.fsum((p-(j==label))**2 for j,p in enumerate(probabilities)))
        correct=sum(confusion[i][i] for i in range(10));macro=math.fsum(confusion[i][i]/sum(confusion[i]) for i in range(10))/10
        require(predictions==q['predictions'] and correct==q['correct'] and confusion==q['confusion'],'all scalar prediction/classification results')
        require(abs(correct/3498-q['accuracy'])<1e-12 and abs(macro-q['macro_recall'])<1e-12,'classification metrics')
        terminal_error=max(abs(a-b) for a,b in zip(terminals,q['terminal_log_score']));require(terminal_error<1e-10,'all scalar terminal words')
        ce=-math.fsum(terminals)/3498;brier=math.fsum(briers)/3498
        require(abs(ce-q['mean_CE'])<1e-10 and abs(brier-q['mean_Brier'])<1e-12,'independent scalar CE and multiclass Brier')
        with localcontext() as context:
            context.prec=85;words=[Decimal.from_float(v) for v in terminals];n=Decimal(3498);mean=sum(words)/n
            variance=sum((v-mean)**2 for v in words)/n;sigma=(Decimal(1)+variance).sqrt();beta=Decimal.from_float(.1)
            ndu=mean-beta*sigma;coefficients=[Decimal(1)-beta*(v-mean)/sigma for v in words]
        require(abs(float(ndu)-q['terminal_NDU'])<1e-10,'independent full-logit Decimal NDU')
        require(hashlib.sha256(struct.pack('<'+'d'*3498,*q['terminal_log_score'])).hexdigest()==q['terminal_identity']['sha256'],'retained terminal identities')
        groups[key]={'samples':3498,'correct':correct,'accuracy':correct/3498,'mean_CE':ce,'mean_Brier':brier,'NDU_Decimal85':str(ndu),
          'NDU_coefficient_min':float(min(coefficients)),'NDU_coefficient_max':float(max(coefficients)),
          'negative_NDU_coefficients':sum(v<0 for v in coefficients),'maximum_scalar_terminal_difference':terminal_error,
          'mean_Brier_independent_absolute_difference':abs(brier-q['mean_Brier'])}
        if row['variant']!='baseline':
            original=r['groups'][row['head']+'/baseline']['quality'];old=original['predictions']
            fixed=sum(p==y and o!=y for p,o,y in zip(predictions,old,labels));regressed=sum(p!=y and o==y for p,o,y in zip(predictions,old,labels))
            pair=row['versus_same_frozen_head'];require(fixed==pair['fixed'] and regressed==pair['regressed'] and fixed-regressed==pair['correct_delta'],'paired counts')
            require(all(row['restore'][k] for k in ('all13arrays_exact','all_original_source_feature_arrays_exact','all3498logits_exact')),'whole restore receipt');restores+=1
        if row['variant'].startswith('impute_'):
            reference=array(out,row['reference_maxima'],(3498,10));defect=float(np.max(np.abs(scores-reference)))
            require(defect<1e-10 and np.array_equal(scores.argmax(1),reference.argmax(1)),'materialized/partial-reference outcomes')
            require(defect==row['imputation_equivalence']['max_abs_logit_error'],'exact reported parity defect')
    mean=array(out,r['TRAIN_mean'],(160,));bias_errors=[];weight_loads=0
    for head in protocol['heads']:
        baseline_ids=r['head_parameter_identities'][head]
        candidate_path=next(path for path in r['head_file_identities'] if (head=='unchanged' and path==protocol['inputs']['checkpoint']['path']) or (head!='unchanged' and Path(path).name==head+'.candidate.npz'))
        with np.load(candidate_path,allow_pickle=False) as original: W=original['mixed_W'];b=original['mixed_b'];weight_loads+=2
        for variant in ('impute_z','impute_a','impute_b'):
            row=r['groups'][head+'/'+variant];c=row['parameter_columns'];outside=[j for j in range(160) if j not in c]
            editedW=array(out,row['edited_W'],(430,160));editedb=array(out,row['edited_b'],(430,))
            require(np.array_equal(editedW[:,outside],W[:,outside]) and not np.count_nonzero(editedW[:,c]),'actual weight zero mask and untouched columns')
            expected=np.array([float(b[i])+math.fsum(float(W[i,j])*float(mean[j]) for j in c) for i in range(430)])
            error=float(np.max(np.abs(editedb-expected)));require(error<1e-10,'independent scalar bias compensation')
            require(all(v==baseline_ids[k] for k,v in row['all_parameter_identities'].items() if k not in ('mixed_W','mixed_b')),'unselected parameter identities')
            bias_errors.append({'head':head,'variant':variant,'max_abs_scalar_bias_error':error})
    events=[json.loads(line) for line in (out/'OPERATIONS.jsonl').read_text().splitlines()];counts=Counter();partialMAC=0
    require(pin(out/'OPERATIONS.jsonl')=={k:r['operation_log'][k] for k in ('bytes','sha256')},'event identity')
    for i,e in enumerate(events,1):
        counts[e['operation']]+=1;require(e['event']==i and e['count']==counts[e['operation']],'event counter sequence')
        if e['operation']=='partial_reference_completed': partialMAC+=e['data']['MACs']
    require(all(r['counts'][k]==v for k,v in counts.items()),'event counters')
    for name,count in counts.items():
        if name.endswith('_started'): require(counts[name[:-8]+'_completed']==count,'all started operations completed')
    require(len(groups)==32 and restores==28 and counts['actual_detector_batch_completed']==60 and partialMAC==962649600,'complete declared cost')
    return {'status':'PASS_FULL_LOGIT_SCALAR_AND_PARAMETER_AUDIT','source':pin(Path(__file__)),'result':pin(out/'RESULT.private.json'),
       'quality_groups':groups,'exact_restores':restores,'event_count':len(events),'partial_reference_MACs_verified':partialMAC,
       'independent_scalar_bias_checks':bias_errors,'checkpoint_W_b_array_reads':weight_loads,'scalar_bias_product_terms':275200,
       'feature_generation_calls':0,'full_model_forward_calls':0,'partial_model_readout_calls':0,'training_steps':0,'new_selection':False}

if __name__=='__main__':
    start=time.monotonic();cpu=time.process_time();result={'status':'FAILED_OR_PARTIAL','model_forward_calls':0}
    try:result=run()
    except BaseException as e:result['error']={'type':type(e).__name__,'message':str(e)}
    result.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu);path=ROOT/'AUDIT.private.json'
    with path.open('x') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'status':result['status'],**pin(path)}))
    raise SystemExit(0 if result['status'].startswith('PASS_') else 1)
