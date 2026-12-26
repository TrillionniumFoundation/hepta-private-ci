"""Decode two pinned HCSNQ001 files and summarize words; no model execution."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
import hashlib,json,math,struct,time,sys

ROOT=Path(__file__).resolve().parents[1]
PIN={'trained_raw':'143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299',
     'trained_anchored_folded':'0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26'}
BLOCKS=[('input_drive',0,20),('drive_bias',20,28),('raw_call_risk_gain',28,44),
        ('self_boundary_feedback',44,52),('cross_layer_boundary',52,68),('initial_boundary_logit',68,76),
        ('feature_major_readout',76,156),('readout_bias',156,166)]
CONSTANTS=(-.5,.25,.5,1.,.2,.1,-.45,-.05,1.5,2.,.05)
SHAPES=((2,4,5,20),(1,8,1,8),(2,8,2,16),(1,24,1,24),(1,8,1,8),(2,8,10,80),(1,10,1,10))
def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(o):return json.dumps(o,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
def save(p,o):
    b=encoded(o)
    with p.open('xb') as f:f.write(b)
    return {'path':p.name,'bytes':len(b),'sha256':sha(b)}
def exact(x):return {'fraction':str(x),'display':float(x)}
def norm(row):
    squared=sum((x*x for x in row),F(0))
    with localcontext() as c:
        c.prec=60;display=str((Decimal(squared.numerator)/Decimal(squared.denominator)).sqrt())
    return {'squared_exact':str(squared),'l2_decimal_display':display}
def stats(values,words,begin,end):
    x=values[begin:end];v=list(map(F,x));part=words[begin:end]
    return {'start':begin,'end_exclusive':end,'count':len(x),'minimum':min(x),'maximum':max(x),
            'maximum_absolute':max(map(abs,x)),'nonzero_numeric':sum(t!=0 for t in x),
            'negative_zero_words':sum(w==1<<63 for w in part),**norm(v)}
def decode(name,ledger):
    p=ROOT/'inputs'/(name+'.hcsnq');b=p.read_bytes()
    if len(b)!=1526 or sha(b)!=PIN[name]:raise ValueError('pinned model bytes')
    ledger.append({'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':sha(b),'role':'read-only full166 word decode'})
    header=b'HCSNQ001'+struct.pack('>5I',1,1,7,166,1)+struct.pack('>6H',8,4,5,10,40,8)
    header+=struct.pack('<11d',*CONSTANTS)
    header+=b''.join(struct.pack('>3HI',*row) for row in SHAPES)
    if len(header)!=198 or b[:198]!=header:raise ValueError('fixed mixed-endian header/constants/shapes')
    values=struct.unpack('<166d',b[198:]);words=struct.unpack('<166Q',b[198:])
    if not all(math.isfinite(x) for x in values):raise ValueError('finite full166')
    blocks={n:stats(values,words,a,z) for n,a,z in BLOCKS}
    perclass={str(j):norm([F(values[76+10*i+j]) for i in range(8)]+[F(values[156+j])]) for j in range(10)}
    return b,values,words,{'sha256':sha(b),'bytes':len(b),'header_bytes':198,'header_sha256':sha(header),
        'parameter_word_offset':'198+8*i; i=0..165','parameter_scalar':'little-endian binary64',
        'integer_header_scalar':'big-endian u16/u32','all_finite':True,'blocks':blocks,
        'body76':stats(values,words,0,76),'readout90':stats(values,words,76,166),
        'whole166':stats(values,words,0,166),'output_column9_norms':perclass,
        'gain_nonlinearity_or_native_Model_decode_executed':False}
def main():
    start=time.monotonic();out=ROOT/'word_audit_output';out.mkdir(exist_ok=False);ledger=[]
    protocol_raw=(ROOT/'WORD_AUDIT_PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    if sha(Path(__file__).read_bytes())!=protocol['source_sha256'] or protocol['model_sha256']!=PIN:raise ValueError('audit source/plan identity')
    raw=(ROOT/'inputs/TRAINED_EXPORT.json').read_bytes()
    if sha(raw)!=protocol['manifest_sha256']:raise ValueError('trained export manifest')
    ledger.append({'path':'inputs/TRAINED_EXPORT.json','bytes':len(raw),'sha256':sha(raw),'role':'existing export identity only'})
    manifest=json.loads(raw);models={x['name']:x for x in manifest['models']}
    if set(models)!=set(PIN) or any(models[k]['model_sha256']!=PIN[k] for k in PIN):raise ValueError('model export manifest binding')
    decoded={n:decode(n,ledger) for n in PIN}
    a,b=(decoded[n] for n in PIN);delta=[F(y)-F(x) for x,y in zip(a[1],b[1])]
    comparison={'header_equal':a[0][:198]==b[0][:198],
        'changed_binary64_words':sum(x!=y for x,y in zip(a[2],b[2])),
        'numeric_changed_words':sum(x!=y for x,y in zip(a[1],b[1])),
        'whole166_delta':norm(delta),'body76_delta':norm(delta[:76]),'readout90_delta':norm(delta[76:]),
        'blocks':{n:{'changed_words':sum(x!=y for x,y in zip(a[2][i:j],b[2][i:j])),**norm(delta[i:j])} for n,i,j in BLOCKS},
        'interpretation':'Two separately trained existing models; their difference is not a new edit or a proof of pure fold equivalence.'}
    result={'schema':'hcsnq001-readonly-trained-word-audit-v1','status':'PASS',
        'main_sha':protocol['main_sha'],'protocol_sha256':sha(protocol_raw),'source_sha256':protocol['source_sha256'],
        'models':{n:x[3] for n,x in decoded.items()},'comparison':comparison,
        'existing_export_manifest_metadata':{'source_checkpoint_sha256':{'raw':manifest['raw_checkpoint_sha256'],'anchored':manifest['anchored_checkpoint_sha256']},
          'fold_algebra_max_error_reported_not_recomputed':manifest['fold_algebra_max_error'],'official_test_used':manifest['official_test_used'],
          'training_executed_by_existing_export':manifest['training_executed']},
        'counts':{'checkpoint_files':2,'checkpoint_bytes':3052,'F64_words_decoded':332,'new_forward':0,
          'native_decode':0,'training':0,'solver':0,'quality_evaluation':0,'development_inputs_read':0,'new_candidate':0,'entropy':0},
        'wall_seconds_readonly':time.monotonic()-start,'python':sys.version,
        'limit':'Word layout and exact algebraic statistics only. Does not test native softplus/libm, trajectories, predictions, rank, quality or NDU.'}
    files=[save(out/'RESULT.json',result),save(out/'READ_LEDGER.json',ledger)]
    save(out/'OUTPUT_MANIFEST.json',{'files':files})
    print(json.dumps({'status':'PASS','models':{n:{'body_l2':x[3]['body76']['l2_decimal_display'],'head_l2':x[3]['readout90']['l2_decimal_display'],'max_abs':x[3]['whole166']['maximum_absolute']} for n,x in decoded.items()},'changed_words':comparison['changed_binary64_words'],'body_changed_words':sum(comparison['blocks'][n]['changed_words'] for n,_,j in BLOCKS if j<=76),'head_delta':comparison['readout90_delta']['l2_decimal_display'],'counts':result['counts'],'wall':result['wall_seconds_readonly']},sort_keys=True))
if __name__=='__main__':main()
