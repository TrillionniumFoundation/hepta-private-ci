"""Exact fixed readout coordinate algebra; not a checkpoint or model execution."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
import hashlib,json,math,struct,time

ROOT=Path(__file__).resolve().parents[1]
PIN='0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26'
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(x):return json.dumps(x,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
def save(p,x):
    b=encoded(x)
    with p.open('xb') as f:f.write(b)
    return {'path':p.name,'bytes':len(b),'sha256':sha(b)}
def norm(row):
    sq=sum((x*x for x in row),F(0))
    with localcontext() as c:
        c.prec=60;value=str((Decimal(sq.numerator)/Decimal(sq.denominator)).sqrt())
    return {'squared_fraction':str(sq),'l2_decimal_display':value}
def item(x):return {'fraction':str(x),'display':float(x)}
def main():
    begin=time.monotonic();out=ROOT/'coordinate_audit_output';out.mkdir(exist_ok=False)
    rawp=(ROOT/'COORDINATE_AUDIT_PROTOCOL.json').read_bytes();p=json.loads(rawp)
    if sha(Path(__file__).read_bytes())!=p['source_sha256']:raise ValueError('fixed source identity')
    ledger=[];inputs={}
    for row in p['inputs']:
        b=(ROOT/row['path']).read_bytes()
        if (len(b),sha(b))!=(row['bytes'],row['sha256']):raise ValueError('exact input identity')
        ledger.append(row);inputs[row['path']]=b
    model=inputs['inputs/trained_anchored_folded.hcsnq'];manifest=json.loads(inputs['inputs/TRAINED_EXPORT.json'])
    if len(model)!=1526 or sha(model)!=PIN or model[:8]!=b'HCSNQ001':raise ValueError('same anchored file')
    values=struct.unpack('<166d',model[198:])
    if not all(math.isfinite(x) for x in values):raise ValueError('finite actual words')
    scale=list(map(F,manifest['scale']));anchor=list(map(F,manifest['phi_anchor_f64']))
    if len(scale)!=8 or len(anchor)!=8 or not all(s>0 for s in scale):raise ValueError('fixed positive scale8')
    W=[[F(values[76+10*i+j]) for j in range(10)] for i in range(8)];b=list(map(F,values[156:166]))
    Wp=[[scale[i]*W[i][j] for j in range(10)] for i in range(8)]
    bp=[b[j]+sum((anchor[i]*W[i][j] for i in range(8)),F(0)) for j in range(10)]
    weights_residuals=[Wp[i][j]/scale[i]-W[i][j] for i in range(8) for j in range(10)]
    bias_residuals=[bp[j]-sum((anchor[i]*Wp[i][j]/scale[i] for i in range(8)),F(0))-b[j] for j in range(10)]
    if any(weights_residuals+bias_residuals):raise ValueError('symbolic affine identity')
    oldhead=norm([x for row in W for x in row]+b);newhead=norm([x for row in Wp for x in row]+bp)
    previous=json.loads(inputs['word_audit_output/RESULT.json'])
    if str(oldhead['squared_fraction'])!=previous['models']['trained_anchored_folded']['readout90']['squared_exact']:raise ValueError('unchanged earlier head norm')
    # Hypothetical storage rounding only. No model/container is written or run.
    errorW=[[F(float(x))-x for x in row] for row in Wp];errorb=[F(float(x))-x for x in bp]
    bounds=[];roundtrip_weights=[];roundtrip_bias=[]
    for j in range(10):
        dw=[errorW[i][j]/scale[i] for i in range(8)]
        db=errorb[j]-sum((anchor[i]*dw[i] for i in range(8)),F(0))
        bound=abs(db)+sum(map(abs,dw),F(0))
        bounds.append(item(bound));roundtrip_weights.extend(dw);roundtrip_bias.append(db)
    ratio=F(newhead['squared_fraction'])/F(oldhead['squared_fraction'])
    result={'schema':'hcsn-fixed-coordinate-algebra-v1','status':'PASS_EXACT_AFFINE_IDENTITY',
        'protocol_sha256':sha(rawp),'source_sha256':p['source_sha256'],'original_checkpoint_sha256':PIN,
        'fixed_scale':[item(s) for s in scale],'fixed_anchor':[item(a) for a in anchor],
        'constant_interpretation':'JSON numbers parsed as original binary64 words, then exact Fraction; no scale search',
        'coordinates':{'feature':'x=(h-a)D^-1','D':'diag(existing scale)','weight':'W_prime=D W_eff',
          'bias':'b_prime=b_eff+a W_eff','arbitrary_feature_identity':'h W_eff+b_eff = x W_prime+b_prime for every h in R^8',
          'is_new_checkpoint':False,'is_original_Torch_parameter_recovery':False},
        'norms':{'effective_weight80':norm([x for row in W for x in row]),'effective_bias10':norm(b),
          'effective_head90':oldhead,'fixed_coordinate_weight80':norm([x for row in Wp for x in row]),
          'fixed_coordinate_bias10':norm(bp),'fixed_coordinate_head90':newhead,
          'squared_norm_ratio_new_over_old':item(ratio)},
        'coefficient_identity':{'weight_terms_checked':80,'bias_terms_checked':10,'nonzero_exact_residuals':0},
        'hypothetical_F64_coordinate_storage':{'checkpoint_written':False,'model_executed':False,
          'maximum_absolute_coefficient_rounding_error':item(max([abs(x) for row in errorW for x in row]+list(map(abs,errorb)))),
          'ideal_feature_domain':'h in [-1,1]^8; exact transform arithmetic',
          'per_output_exact_box_error_suprema':bounds,'maximum_box_error_supremum':item(max(F(x['fraction']) for x in bounds)),
          'formula':'deltaW_eff_i=E_Wprime_i/scale_i; deltab_eff=e_bprime-sum(a_i deltaW_eff_i); sup=abs(deltab_eff)+sum(abs(deltaW_eff_i))',
          'excludes':'Original feature arithmetic, finite division/subtraction, native multiply/add/libm and any quality/NDU consequences'},
        'counts':{'actual_feature_vectors_read':0,'forward':0,'native_decode':0,'training':0,'solver':0,
          'scale_search':0,'new_checkpoint':0,'new_quality_samples':0,'entropy':0},
        'wall_seconds_algebra_only':time.monotonic()-begin}
    files=[save(out/'RESULT.json',result),save(out/'READ_LEDGER.json',ledger)]
    save(out/'OUTPUT_MANIFEST.json',{'files':files})
    print(json.dumps({'status':result['status'],'old_head':oldhead['l2_decimal_display'],'new_head':newhead['l2_decimal_display'],
        'new_weight':result['norms']['fixed_coordinate_weight80']['l2_decimal_display'],
        'new_bias':result['norms']['fixed_coordinate_bias10']['l2_decimal_display'],
        'squared_ratio':float(ratio),'F64_rounding_box_bound':result['hypothetical_F64_coordinate_storage']['maximum_box_error_supremum']['display'],
        'counts':result['counts'],'wall':result['wall_seconds_algebra_only']},sort_keys=True))
if __name__=='__main__':main()
