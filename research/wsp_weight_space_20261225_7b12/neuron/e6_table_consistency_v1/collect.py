"""Read the saved boxes; compute a six-step unobserved product bound only."""
from pathlib import Path
from fractions import Fraction
import gzip
import hashlib
import json
import time

HERE=Path(__file__).resolve().parent

def q(record):
    return Fraction(int(record['numerator']),int(record['denominator']))

def n(value):
    return {'numerator':str(value.numerator),'denominator':str(value.denominator),
            'approximation_only':format(float(value),'.17g')}

def main():
    cpu,wall=time.process_time(),time.perf_counter()
    freeze=json.loads((HERE/'SOURCE_FREEZE.json').read_text())
    result_raw=(HERE/'RESULT.json').read_bytes();result=json.loads(result_raw)
    if not result['complete'] or result['original_operator_evaluations_completed']!=12:
        raise ValueError('INCOMPLETE_ORIGINAL_AUDIT')
    packed=Path(freeze['input']['path']).read_bytes()
    if hashlib.sha256(packed).hexdigest()!=freeze['input']['gzip_sha256']:
        raise ValueError('ORIGINAL_INPUT_CHANGED')
    raw=gzip.decompress(packed)
    if hashlib.sha256(raw).hexdigest()!=freeze['input']['raw_sha256']:
        raise ValueError('ORIGINAL_RAW_INPUT_CHANGED')
    model=json.loads(raw)
    maximum=Fraction(1);errors=[];entry_errors=[];widths=[]
    for row,table in zip(result['tables'],model['core']['tables']):
        pin=row['interval'];raw=(HERE/'private_intervals'/pin['file']).read_bytes()
        if len(raw)!=pin['bytes'] or hashlib.sha256(raw).hexdigest()!=pin['sha256']:
            raise ValueError('SAVED_BOX_CHANGED')
        box=json.loads(raw);scale=box['metadata']['output_scale']
        if scale!=1<<128 or len(box['upper_words'])!=33:
            raise ValueError('SAVED_BOX_SHAPE')
        maximum=max(maximum,max(Fraction(sum(r),scale) for r in box['upper_words']))
        maximum=max(maximum,max(sum(abs(Fraction.from_float(float(v))) for v in r) for r in table['matrix']))
        errors.append(q(row['summary']['max_row_L1_error_upper']))
        entry_errors.append(q(row['summary']['max_entry_error_upper']))
        widths.append(q(row['summary']['max_interval_width']))
    error=max(errors)
    summary={'schema':'hepta-e6-box-collection-v1','original_result_sha256':hashlib.sha256(result_raw).hexdigest(),
        'box_files_verified':12,'maximum_matrix_infinity_norm_upper':n(maximum),
        'maximum_row_L1_error_upper':n(error),'maximum_entry_error_upper':n(max(entry_errors)),
        'maximum_interval_width':n(max(widths)),
        'six_transition_product_L1_error_upper':n(6*error*maximum**5),
        'derivation':'Submultiplicativity and telescoping: norm(product(T_i)-product(exp(dt_i Q_i)))_infinity <= 6 D M^5. Initial row mass has L1 norm1; all six contexts belong to the fixed12 table menu.',
        'scope':'Unobserved raw linear propagation only. No Bayesian normalization, reward, discrete action, source raw-to-Q or physical calibration guarantee.',
        'postexecution_derived_bound':True,'new_matrix_exponential_Actor_DP_gradient_calls':[0,0,0,0],
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}
    with (HERE/'COLLECTION_RECEIPT.json').open('x') as f:json.dump(summary,f,indent=2);f.write('\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
