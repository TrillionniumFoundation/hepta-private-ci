"""Label-free, pinned cached Qwen features to original native Q24 inference."""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import time

Q = 1 << 24
EXTRACT_PIN = '456c657a14a0a58caa04637d3999a35b1c8dc6e22c7f83fb20e8a203e2287a74'
CASES_PIN = 'e4f4b9add4888976aba6a1276e1a35ff075cbe28d59df7ca789f31dac2fbe09d'
COMMON_PIN = '3ea8830813b89ae6c46e453d7871ea7495871b6c798fb15a5b3e0e51abfa5cd5'

def sha(path):
    h = hashlib.sha256()
    with open(path,'rb') as stream:
        for block in iter(lambda:stream.read(1<<20),b''): h.update(block)
    return h.hexdigest()

def save(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,allow_nan=False);stream.write('\n')

def quantize(value):
    numerator, denominator = float(value).as_integer_ratio()
    whole, remainder = divmod(abs(numerator)*Q,denominator)
    rounded = whole + (2*remainder >= denominator)
    return -rounded if numerator < 0 else rounded

def ratio(value): return [str(value.numerator),str(value.denominator)]

def main():
    started=time.perf_counter_ns()
    p=argparse.ArgumentParser()
    for name in ('extract','cases','frozen_source','model','out'):p.add_argument('--'+name,required=True)
    args=p.parse_args();extract,cases,source,model,out=map(Path,[args.extract,args.cases,args.frozen_source,args.model,args.out])
    out.mkdir(parents=True,exist_ok=False)
    assert sha(extract/'MANIFEST.json')==EXTRACT_PIN and sha(cases)==CASES_PIN
    assert sha(source/'lm_common.py')==COMMON_PIN
    selected=json.loads(cases.read_text())['rows']
    assert len(selected)==48 and [sum(r['partition']==s for r in selected) for s in ['train','validation']]==[36,12]
    spec=importlib.util.spec_from_file_location('frozen_common',source/'lm_common.py')
    common=importlib.util.module_from_spec(spec);spec.loader.exec_module(common)
    pins=common.verify_public_model(model)
    import numpy as np
    import torch
    from safetensors import safe_open
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    manifest=json.loads((extract/'MANIFEST.json').read_text())
    def frozen(name):
        path=extract/name;pin=manifest[name]
        assert path.stat().st_size==pin['bytes'] and sha(path)==pin['sha256']
        return path
    runtime=json.loads(frozen('RUNTIME.json').read_text())
    assert runtime['action_ids']==list(range(32,38)) and runtime['tied_input_output']
    config=json.loads((model/'config.json').read_text())
    assert config['hidden_size']==1024 and config['tie_word_embeddings']
    with safe_open(str(model/'model.safetensors'),framework='pt',device='cpu') as handle:
        norm_weight=handle.get_tensor('model.norm.weight').float()
        action_weight=handle.get_slice('model.embed_tokens.weight')[32:38].float().numpy()
    assert action_weight.shape==(6,1024) and np.isfinite(action_weight).all()
    weights_q=[[quantize(v) for v in row] for row in action_weight]
    assert max(abs(v) for row in weights_q for v in row)<=8*Q
    weights_exact=[[Fraction(float(v)) for v in row] for row in action_weight]
    l1_weights=[sum(map(abs,row),Fraction(0)) for row in weights_exact]
    exported={'train':[],'validation':[]};observations=[]
    for split in ['train','validation']:
        trace=json.loads(frozen(split+'_student_trace.json').read_text())
        index={row['id']:i for i,row in enumerate(trace)}
        assert len(index)==len(trace)
        with np.load(frozen(split+'_student.npz'),allow_pickle=False) as cache:
            h=cache['H'];old_logits=cache['logits'][:,runtime['action_ids']]
        assert h.shape==(len(trace),1024) and h.dtype==np.float32 and np.isfinite(h).all()
        hidden=torch.from_numpy(h)
        normalized=hidden*torch.rsqrt(hidden.square().mean(-1,keepdim=True)+config['rms_norm_eps'])*norm_weight
        norms=torch.linalg.vector_norm(normalized.double(),dim=1)
        assert torch.isfinite(norms).all() and (norms>0).all()
        features=(normalized.double()/norms[:,None]).numpy()
        for row in selected:
            if row['partition']!=split:continue
            i=index[row['source_case_id']]
            assert trace[i]['semantic_state_id']==row['semantic_state_id']
            vector=[Fraction(float(v)) for v in features[i]]
            quantized=[quantize(v) for v in features[i]]
            assert max(abs(v) for v in quantized)<=Q
            ideal=[sum((w*x for w,x in zip(weights,vector)),Fraction(0)) for weights in weights_exact]
            integer=[]
            for weights in weights_q:
                dot=sum(w*x for w,x in zip(weights,quantized))
                integer.append(dot//Q if dot>=0 else -((-dot)//Q))
            assert all(abs(v)<=8*Q for v in integer)
            l1=sum(map(abs,vector),Fraction(0))
            errors=[Fraction(1,2*Q)*(w+l1)+Fraction(1024,4*Q*Q)+Fraction(1,Q) for w in l1_weights]
            winner=max(range(6),key=lambda a:ideal[a])
            quantized_winner=max(range(6),key=lambda a:integer[a])
            baseline_winner=int(np.argmax(old_logits[i]))
            certified=all(ideal[winner]-ideal[a]>errors[winner]+errors[a] for a in range(6) if a!=winner)
            actual_errors=[abs(ideal[a]-Fraction(integer[a],Q)) for a in range(6)]
            competitors=[{'action':a,'winner_margin':ratio(ideal[winner]-ideal[a]),
                          'combined_error_bound':ratio(errors[winner]+errors[a]),
                          'strict_margin_certified':ideal[winner]-ideal[a]>errors[winner]+errors[a]}
                         for a in range(6) if a!=winner]
            difference=max(abs(float(ideal[a])*float(norms[i])-float(old_logits[i,a])) for a in range(6))
            exported[split].append({'id':row['source_case_id'],'features_q24':quantized})
            observations.append({'id':row['source_case_id'],'semantic_state_id':row['semantic_state_id'],
                'partition':split,'baseline_action':baseline_winner,'ideal_action':winner,
                'q24_action':quantized_winner,'expected_native_scores_q24':integer,
                'all_competitor_margin_certified':certified,
                'competitor_certificates':competitors,
                'exact_ideal_scores':[ratio(v) for v in ideal],
                'actual_quantization_absolute_errors':[ratio(v) for v in actual_errors],
                'actual_errors_within_analytical_bounds':all(v<=bound for v,bound in zip(actual_errors,errors)),
                'original_mps_logit_absmax_difference':difference,
                'l2_norm':float(norms[i]),'quantization_error_bounds':[ratio(v) for v in errors]})
    descriptor={'model_payload_sha256':pins['model.safetensors']['digest'],
        'profile':'qwen-final-rms-l2-q24-exact-ties-away-v1','script_sha256':sha(Path(__file__))}
    native={'profile':'native-feature-map-only-v1','encoder_context':json.dumps(descriptor,sort_keys=True),
        'source_context':json.dumps({'extract_manifest':EXTRACT_PIN,'case_index':CASES_PIN,
                                    'labels_used':False,'fits':0},sort_keys=True),
        'input_width':1024,'action_width':6,'parent_action_weights_q24':[v for w in weights_q for v in w],
        'parent_action_bias_q24':[0]*6,'ridge':2.0,
        'maximum_solver_payload_bytes':2000000,'maximum_solver_multiply_adds':500000000,
        'train':exported['train'],'validation':exported['validation']}
    save(out/'NATIVE_INPUT.json',native);save(out/'OBSERVATIONS.json',observations)
    passed=all(v['baseline_action']==v['ideal_action']==v['q24_action'] and
               v['original_mps_logit_absmax_difference']<=0.002 and
               v['actual_errors_within_analytical_bounds'] for v in observations)
    result={'status':'passed' if passed else 'refused','rows':len(observations),
        'train_rows':len(exported['train']),'validation_rows':len(exported['validation']),
        'all_actual_argmax_equal':all(v['baseline_action']==v['ideal_action']==v['q24_action'] for v in observations),
        'all_competitor_margin_certified_rows':sum(v['all_competitor_margin_certified'] for v in observations),
        'all_actual_errors_within_analytical_bounds':all(v['actual_errors_within_analytical_bounds'] for v in observations),
        'maximum_original_mps_logit_difference':max(v['original_mps_logit_absmax_difference'] for v in observations),
        'native_execution_performed':False,'new_full_forwards':0,'fits':0,'fresh_used':False,
        'action_or_oracle_labels_exported':False,'input_sha256':sha(out/'NATIVE_INPUT.json'),
        'elapsed_ns':time.perf_counter_ns()-started}
    save(out/'RESULT.json',result);print(json.dumps(result))
    if not passed:raise SystemExit(1)

if __name__=='__main__':main()
