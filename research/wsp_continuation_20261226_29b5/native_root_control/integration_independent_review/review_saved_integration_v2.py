"""Pure saved-evidence review; do not import any model or native producer."""
import argparse,collections,gzip,hashlib,json,math,pathlib,struct,time
from fractions import Fraction as F
LABELS=('b17','ball_direct','ball_adam','full_mlp_adam')
REQUEST_SHA='dd0cbae217073ea716f124c32dc2429b98dc7e9b7909249fc5f135a71461e44f'
def need(v,m):
    if not v:raise ValueError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def read(it):
    b=pathlib.Path(it['path']).read_bytes();need(pin(b)==it['identity'],'source identity');return b
def main(a):
    cpu,wall=time.process_time(),time.monotonic();reqraw=a.request.read_bytes();need(pin(reqraw)['sha256']==REQUEST_SHA,'request freeze');req=json.loads(reqraw)
    inputs={k:read(v) for k,v in req['inputs'].items()};shared=json.loads(inputs['shared_request'])
    for it in shared['source_files'].values():read(it)
    original=json.loads(read(shared['original_request']));origfreeze=json.loads(read(shared['original_freeze']));need(origfreeze['request_identity']==pin(read(shared['original_request'])),'original freeze')
    models={}
    for label,it in original['models'].items():
        raw=read(it);obj=json.loads(gzip.decompress(raw));need(hashlib.sha256(wire(obj)).hexdigest()==it['canonical_sha256'],'canonical checkpoint');models[label]=it['identity']
    result_raw=(a.evidence/'RESULT.public.json').read_bytes();result=json.loads(result_raw);need(result['completed'] is True and result['failure'] is None and result['request']==pin(reqraw),'completed worker')
    need((a.evidence/'REQUEST.private.json').read_bytes()==reqraw,'actual request bytes')
    for k in ('models_unchanged','original_methods_unmodified','sources_unchanged'):need(result[k] is True,'source/model gate')
    for k in ('new_worlds','new_endpoints','new_training','new_quality_alpha'):need(result[k]==0,'unexpected new work')
    om=json.loads(read(shared['input_manifest']))['files'];oldroot=pathlib.Path(shared['input_root']);old0=(oldroot/'observations/0000.jsonl.gz').read_bytes();need(pin(old0)==om['observations/0000.jsonl.gz'],'old OOD chunk')
    oldlines=gzip.decompress(old0).splitlines();need(len(oldlines)==256,'old chunk extent');rows=[]
    for i,line in enumerate(oldlines[:64]):
        x=json.loads(line);need(x['index']==i,'old OOD order');rows.append((x,pin(line+b'\n'),'completed_32768_OOD'))
    iid=[x for x in json.loads(gzip.decompress(read(shared['iid_mechanics_observations']))) if x['cohort']=='iid'];need(len(iid)==16 and [x['index'] for x in iid]==list(range(16)),'old IID extent')
    for x in iid:
        y={k:x[k] for k in ('index','public','decision','endpoint_f64le_hex','gains')};y['root_tail']=x['tails'];rows.append((y,pin(wire(x)),'separate_old_IID_mechanics'))
    manifest=json.loads((a.evidence/'OBSERVATIONS_MANIFEST.private.json').read_bytes());need(set(manifest['files'])=={'observations/0000.jsonl.gz'},'new chunk set');nb=(a.evidence/'observations/0000.jsonl.gz').read_bytes();need(pin(nb)==manifest['files']['observations/0000.jsonl.gz'],'new chunk identity')
    decoded=gzip.decompress(nb);newlines=decoded.splitlines();need(len(newlines)==80 and len(decoded)==manifest['uncompressed_bytes'],'new extent')
    raw=(a.evidence/'NATIVE_CALLS.private.bin').read_bytes();need(pin(raw)==result['native_call_records'] and len(raw)==248*56,'actual native record identity');records=iter(struct.iter_unpack('<7Q',raw));counts=collections.Counter();returns=collections.Counter()
    def call(words,answer,kind):
        rec=next(records);need(tuple(rec[:6])==tuple(words) and rec[6]==answer,'native input/order/output');counts[kind]+=1;returns[str(answer)]+=1
    for (old,identity,kind),line in zip(rows,newlines):
        new=json.loads(line);d=old['decision'];need(new['source_row']==identity and new['input_kind']==kind and new['index']==old['index'],'row identity')
        need(new['phase']=='native_shared_integration' and new['mode']=='shared' and new['control_backend']=='pinned_HIA_native_root_v2','record role')
        need(new['scope']==d['scope'] and new['parent_action']==d['parent_action'] and new['sides']==d['sides'],'decisions')
        price=old['public']['read_price'][0];need(type(price) is float and math.isfinite(price),'price');scope=price<.03 or price>.12;need(scope==d['scope'],'public scope')
        words=d['complete_prediction_f64le_hex'];pq=struct.unpack('<6d',bytes.fromhex(words['e6']['q']));need(all(math.isfinite(q) for q in pq),'parent scores');parent=sorted(d['legal'],key=lambda n:(-pq[n],n))[0];need(parent==d['parent_action'],'parent argmax')
        pw=struct.unpack('<Q',struct.pack('<d',price))[0];request=10 if scope and parent in (4,5) else parent;call((0,parent,1,pw,0,0),request,'phase0_records')
        wanted={'e6'}|(set(LABELS) if request==10 else set());need(set(new['complete_prediction_f64le_hex'])==set(words)==wanted,'candidate call set')
        for label in wanted:
            left,right=new['complete_prediction_f64le_hex'][label],words[label];sizes={'q':48,'belief':8,'mass':264,'bank':72,'logit':8};need(set(left)==set(right)==set(sizes),'output fields')
            for k,n in sizes.items():
                b,c=bytes.fromhex(left[k]),bytes.fromhex(right[k]);need(len(b)==len(c)==n and b==c,'complete F64 words')
            counts['output_pairs']+=1;counts['F64_word_pairs']+=50
        if request==10:
            for label in LABELS:
                qw=struct.unpack('<6Q',bytes.fromhex(new['complete_prediction_f64le_hex'][label]['q']));q4,q5=(struct.unpack('<d',struct.pack('<Q',v))[0] for v in qw[4:]);need(math.isfinite(q4) and math.isfinite(q5),'finite terminal scores');side=4 if q4>q5 else 5 if q5>q4 else parent
                need(side==new['sides'][label],'side argmax');call((1,parent,1,pw,qw[4],qw[5]),side,'phase1_records')
        else:need(all(new['sides'][label]==parent for label in LABELS),'bypass sides')
        for law in ('learned','independent'):
            ep=old['endpoint_f64le_hex'][law]
            if parent in (4,5):
                need(ep is not None,'required evaluation endpoint');p=F(struct.unpack('<d',bytes.fromhex(ep))[0]);need(0<=p<=1,'endpoint range');tail=p if parent==4 else 1-p
            else:need(ep is None,'unused endpoint');p=None;tail=F(0)
            need(F(new['root_tail'][law])==F(old['root_tail'][law])==tail,'unique tail');counts['unique_tail_pairs']+=1
            for label in LABELS:
                gain=(new['sides'][label]-parent)*(4*p-2) if scope and parent in (4,5) else F(0)
                need(gain==F(new['gains'][law][label])==F(old['gains'][law][label]),'exact gain');counts['gain_pairs']+=1
        need(new['cache_identity']['bytes']==1064 and len(new['cache_identity']['sha256'])==64,'cache record extent')
        counts['queries']+=1;counts['parent_SUBMIT']+=parent in (4,5);counts['scope_false']+=not scope
        if not scope:need(parent not in (4,5),'observed IID branch coverage differs')
    need(next(records,None) is None,'trailing native record');need(dict(counts)=={'phase0_records':80,'output_pairs':248,'F64_word_pairs':12400,'unique_tail_pairs':160,'gain_pairs':640,'queries':80,'parent_SUBMIT':42,'scope_false':16,'phase1_records':168},'exact reconstructed counts')
    check=result['checks'];expected={'graph_queries':80,'full_output_pairs_exact':248,'F64_word_pairs_exact':12400,'paired_G_tail_equalities':1280,'parent_SUBMIT_queries':42,'parent_non_SUBMIT_queries':38,'scope_false_queries':16};need(all(check[k]==v for k,v in expected.items()),'producer check count')
    source_counts={'graph_queries':80,'native_phase0_calls':80,'native_phase1_calls':168,'representation_invocations_source_bound':80,'encoder_invocations_source_bound':122,'original_4x48_head_invocations_source_bound':248,'full_prediction_outputs':248};need(all(result['graph_counts'][k]==v for k,v in source_counts.items()) and result['actual_native_calls']==248,'source count')
    for label in ('e6',*LABELS):need(result['graph_counts']['shared_'+label+'_attempts']==result['graph_counts']['shared_'+label+'_returns']==(80 if label=='e6' else 42),'role executions')
    before=json.loads((a.prior/'ACTOR_IDENTITIES_AFTER.private.json').read_bytes());after=json.loads((a.evidence/'ACTOR_IDENTITIES_AFTER.private.json').read_bytes());alignment_differences=[]
    for label in before:
        for array in ('w1','b1','w2','b2'):
            x=before[label]['network'][array]['layout']['address_mod_64'];y=after[label]['network'][array]['layout']['address_mod_64']
            need(type(x) is int and type(y) is int and 0<=x<64 and 0<=y<64,'valid recorded address residues')
            if x!=y:alignment_differences.append({'role':label,'array':array,'previous_address_mod_64':x,'integration_address_mod_64':y})
            before[label]['network'][array]['layout']['address_mod_64']=0;after[label]['network'][array]['layout']['address_mod_64']=0
    need(before==after,'same model words and all non-address runtime descriptors')
    costraw=(a.process/'PROCESS_COST.public.json').read_bytes();cost=json.loads(costraw);frraw=(a.process/'FREEZE.private.json').read_bytes();fr=json.loads(frraw)
    need(cost['completed'] is True and cost['error'] is None and cost['exit_code']==0 and cost['forced_owned_group_kill'] is False and cost['request']==pin(reqraw) and cost['worker_result']==pin(result_raw) and cost['freeze']==pin(frraw),'outer completion')
    need(0<=cost['CPU_total_seconds']<=120 and 0<=cost['wall_seconds']<=300 and fr['CPU_limit_seconds']==120 and fr['wall_limit_seconds']==300,'measured budget')
    need(fr['request']==pin(reqraw) and fr['argv'][1:]==[req['inputs']['runner']['path'],'--request',str(a.request),'--out',str(a.evidence)] and all(v=='1' for v in fr['numeric_thread_env'].values()) and len(fr['numeric_thread_env'])==6,'argv/profile')
    need(fr['observed_output_free_bytes']>=fr['minimum_output_free_bytes']==536870912 and fr['address_space_bytes']==2147483648 and fr['file_size_bytes']==67108864,'resource contract')
    stdout=json.loads((a.process/'stdout.log').read_bytes());need(stdout['completed'] is True and stdout['failure'] is None and stdout['checks']==check and stdout['actual_native_calls']==248,'saved stdout')
    for it in req['inputs'].values():read(it)
    return {'schema':'hepta.native-shared-integration-independent-review.v1','ok':True,'review_source':pin(pathlib.Path(__file__).read_bytes()),'request':pin(reqraw),'producer_result':pin(result_raw),'native_records':pin(raw),'new_observations':pin(nb),'reconstructed':dict(counts),'native_return_code_counts':dict(returns),'source_bound_components':source_counts,'current_five_checkpoint_identities':models,'saved_model_words_and_nonaddress_descriptors_match_prior_full_shared_replay':True,'process_address_residue_differences':alignment_differences,'whole_child_CPU_seconds':cost['CPU_total_seconds'],'whole_child_wall_seconds':cost['wall_seconds'],'producer_maximum_RSS_KiB':cost['maximum_RSS_KiB'],'all_saved_records_match':True,'unique_gain_values_checked':640,'unique_tail_values_checked':160,'producer_equality_check_sites':1280,'new_model_calls':0,'new_native_calls':0,'new_worlds':0,'new_endpoint_calls':0,'new_quality_alpha':0,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,'limitations':['80 old engineering inputs only; not a new full 32768 integrated execution.','All 16 IID examples have non-SUBMIT parents; the inactive-scope/SUBMIT branch is not observed here.','Counts are bound to executed sources and saved returns, not hardware instrumentation.','Memory addresses differ across processes; output equality is checked on these 80 inputs, not assumed from alignment.','Function, graph and process times are nested. Zero short-function CPU readings do not establish zero work.','No new quality claim, optimization, training or production adoption.']}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('request','evidence','process','prior','output'):p.add_argument('--'+k,type=pathlib.Path,required=True)
    a=p.parse_args();r=main(a)
    with a.output.open('x') as s:s.write(json.dumps(r,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'ok':r['ok'],'CPU_seconds':r['CPU_seconds'],'wall_seconds':r['wall_seconds']}))
