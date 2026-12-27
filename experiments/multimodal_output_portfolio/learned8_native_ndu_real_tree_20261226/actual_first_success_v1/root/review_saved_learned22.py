"""Independent original-word arithmetic and normal-process review only.
No candidate import, forward, native call, finite-difference experiment or
derivative computation is performed; all numerical arguments are saved words.
"""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,struct
P=Path(__file__).resolve().parent
checks=[]
def ck(n,ok):
    checks.append({'name':n,'passed':bool(ok)})
    if not ok:raise AssertionError(n)
def read(n):return json.loads((P/n).read_text())
def tool(n):
    x=read(n)
    if x.get('isError'):raise ValueError('Tool error '+n)
    return json.loads('\n'.join(y['text'] for y in x['content'] if y['type']=='text'))
def pin(n):
    b=(P/n).read_bytes();return {'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def q(x):return F(int(x['numerator']),int(x['denominator']))
def word(s):return F.from_float(struct.unpack('>d',bytes.fromhex(s))[0])
def refs(r):
    primal={};maximum=F(0);comparisons=0
    for i,row in enumerate(r['primal']):
        a,b,x,y,u,v=map(word,row['input_words']);total=a+b;p=a/total;t=b/total
        ck(f'primal/{i}/positive_two_atom_domain',a>0 and b>0 and x!=y)
        mu=p*x+t*y;nu=p*u+t*v;cov=p*(x-mu)**2+t*(y-mu)**2;cross=p*(u-nu)*(x-mu)+t*(v-nu)*(y-mu)
        expected={'mean_increment':mu,'mean_utility':nu,'covariance':cov,'cross_moment':cross,'z':(v-u)/(y-x),'normalized_weight_minus':p,'normalized_weight_plus':t}
        ck(f'primal/{i}/interpolation_identity',cross/cov==expected['z'])
        primal[row['law_digest']]=(a,b,x,y,u,v)
        for name,value in expected.items():
            c=row['checks'][name];err=abs(F.from_float(c['actual'])-value)
            ck(f'primal/{i}/{name}',q(c['expected'])==value and q(c['absolute_error_exact'])==err and err<=q(c['tolerance_exact']) and c['passed'] and word(c['actual_f64_be'])==F.from_float(c['actual']))
            maximum=max(maximum,err);comparisons+=1
    for i,row in enumerate(r['reverse']):
        a,b,x,y,u,v=primal[row['law_digest']];total=a+b;p=a/total;t=b/total;nu=p*u+t*v
        mn=q(row['mean_seed']);zz=q(row['z_seed']);dx=y-x;dy=v-u
        expected={'weight_minus':mn*(u-nu)/total,'weight_plus':mn*(v-nu)/total,'increment_minus':zz*dy/dx**2,'increment_plus':-zz*dy/dx**2,'utility_minus':mn*p-zz/dx,'utility_plus':mn*t+zz/dx,'duration_seconds':F(0)}
        for name,value in expected.items():
            c=row['checks'][name];err=abs(F.from_float(c['actual'])-value)
            ck(f'reverse/{i}/{name}',q(c['expected'])==value and q(c['absolute_error_exact'])==err and err<=q(c['tolerance_exact']) and c['passed'] and word(c['actual_f64_be'])==F.from_float(c['actual']))
            maximum=max(maximum,err);comparisons+=1
    ck('exact_reference_cardinality',comparisons==r['comparisons']==280 and len(r['primal'])==len(r['reverse'])==20 and float(maximum)==r['maximum_absolute_error'])
    return {'comparisons':comparisons,'maximum_absolute_error':float(maximum)}
def run():
    r=read('RESULT.original.json');k=r['kernel'];s=k['scope']
    ck('RESULT_identity',pin('RESULT.original.json')=={'path':'RESULT.original.json','bytes':492404,'sha256':'d1378c718ea1d24906cce28ed1cb593a16d056751a69d464e0ab34f6f3855d16'})
    ck('result_source',r['passed'] and r['published_commit']=='03253e0cebc3ce2bc28dc5c6e1d28ad0b205c8b3' and r['source_manifest_sha256']=='aba504fcd5c3fc41224e66c5bc936e0916434d3bf3d81cd4b8b5a0b370022f9f')
    status=tool('OBSERVATION_00_STATUS.tool-result.json');logs=tool('OBSERVATION_00_LOGS.tool-result.json')
    ck('normal',status['job_id']==logs['job_id']=='1a2b52a5da8-d253-37ab7' and status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and not status['cancelled'])
    for name,n in [('stdout',734),('stderr',0)]:
        x=logs[name];raw=bytes.fromhex(x['bytes_hex'])
        ck('complete_normal/'+name,x['offset']==0 and x['next_offset']==x['size']==len(raw)==n and x['eof'] and x['text'].encode()==raw and status['log_bytes'][name]=={'seen':n,'stored':n} and status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None)
    c=r['actual_counts'];ck('calls',c['actual_returned_calls']==c['recorded_return_calls']==c['durable_return_calls']==2985)
    for name in ['actual_returned_without_complete_capture_ids','pending_return_ids','open_call_ids','logging_errors']:ck('complete/'+name,c[name]==[])
    ck('captured_originals',r['all_typed_captures_read']==4680 and r['recording_counts']=={'captures':4680,'events':1922,'frames':6602})
    ck('native_commands',k['complete_counts']['native_commands']=={'HELLO':1,'LINEARIZE':100,'VJP':20,'QUIT':1})
    ck('native_callbacks',k['complete_counts']['native_callback_count']==487 and k['complete_counts']['c0_callback_count']==120)
    for name,n in [('zero_endpoint',420),('static_root',14)]:
        rows=k[name]['comparisons'];ck(name+'/count',len(rows)==n and k[name]['passed'])
        for i,x in enumerate(rows):ck(f'{name}/{i}',x['word_equal'] is True and x['actual_dtype']==x['saved_dtype'] and x['actual_shape']==x['saved_shape'] and x['actual_words']==x['saved_words'])
    native=refs(k['exact_reference'])
    for i,row in enumerate(k['full_NDU_fd']):
        h=(2**-13,2**-14)[i];d=(row['plus']-row['minus'])/(2*h);bound=1e-8+2e-5*max(abs(d),abs(row['analytic']));err=abs(d-row['analytic'])
        ck(f'FD/{i}',row['h']==h and d==row['central'] and bound==row['bound'] and err==row['absolute_error'] and err<=bound and row['passed'])
    pair=k['direction_pairing'];total=math.fsum((*pair['parameter_contributions'].values(),pair['embedding_contribution']))
    ck('saved_pairing',total==pair['analytic'] and len(pair['parameter_contributions'])==22)
    for name in ('readout_mix','readout_potentials'):ck('insufficient_joint_resolution/'+name,abs(pair['parameter_contributions'][name])<min(x['bound'] for x in k['full_NDU_fd']))
    ck('single_chain',k['single_chain']['passed'] and all(x['word_equal'] for x in k['single_chain']['rows'].values()))
    for name in ('root_cost','static_cost'):
        z=k[name];ck(name+'/fee_bar',z['passed'] and not z['calibrated_hardware_cost'] and z['extra_initial_fee_bar_word_equal_to_negative_actual_root_tilt'] and z['extra_initial_fee_bar']==[-x for x in z['actual_root_tilt']])
        for i,x in enumerate(z['checks']):ck(f'{name}/saved_check/{i}',abs(x['actual']-x['expected'])==x['absolute_error'] and x['absolute_error']<=x['tolerance'] and x['passed'])
    ck('scope',s['parameter_words']==829263 and len(s['parameter_names'])==22 and all(s[x] is False for x in ('external_CE_gradient_qualified','cost_calibrated','saved_G_is_new_hard_quality','hard_codec_gradient_claimed','training_or_adoption')))
    return {'schema':'hepta.root.learned22.saved-original-review.v2','status':'PASSED','checks':len(checks),'original_RESULT':pin('RESULT.original.json'),'source':pin('review_saved_learned22.py'),'native_exact':native,'saved_FD':k['full_NDU_fd'],'readout_contributions':{n:pair['parameter_contributions'][n] for n in ('readout_mix','readout_potentials')},'joint_FD_independently_validates_new_readout_blocks':False,'new_calls_model_native_FD_VJP_target':0,'root_downloaded_full_archives':False,'complete_archive_and_typed_review':'Independent reviewer v3 separately verified all 4680 typed captures, two complete archives, source closure and raw callback words; its failed v2 key-order readback is retained.','recovery_note':'New v2 root review after workspace loss; not presented as the original lost unpublished scalar-review file.','remaining_scope':k['remaining_scope']}
if __name__=='__main__':
    try:report=run()
    except Exception as e:
        (P/'ROOT_SAVED_ORIGINALS_FAILURE.v2.json').write_text(json.dumps({'error_type':type(e).__name__,'error':str(e),'checks':checks},indent=2)+'\n');raise
    (P/'ROOT_SAVED_ORIGINALS_CHECKS.v2.json').write_text(json.dumps(checks,indent=2)+'\n')
    (P/'ROOT_SAVED_ORIGINALS_REVIEW.v2.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'checks':report['checks'],'native':report['native_exact']}))
