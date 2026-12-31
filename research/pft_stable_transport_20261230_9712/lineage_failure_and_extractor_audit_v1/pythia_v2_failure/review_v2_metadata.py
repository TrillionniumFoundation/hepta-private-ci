"""Read frozen JSON/ZIP/source bytes only; never import production source."""
import argparse, ast, hashlib, io, json, resource, time, traceback, zipfile
from pathlib import Path

PINS = {
    'actual': {'bytes':345566,'sha256':'cbec57a0db8a25d77e4bf1e4bdb33e6b9a44e5b6868ef73d0f150bbcb00d2f7f'},
    'qualification': {'bytes':326770,'sha256':'526577800e4d9a84f7afe81bf3f4ccb4ff4f4090df14b39aa1ea76141e5b749a'},
    'stdout': {'bytes':20807,'sha256':'d1209676853133c389a6bb04171fe9743add41b618e39a4d3d97e0a2f56ec19f'},
    'stderr': {'bytes':0,'sha256':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'},
}
CHECKS, READS = [], {}
def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(ok, label):
    CHECKS.append({'check':label,'passed':bool(ok)})
    if not ok: raise ValueError(label)
def decode(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            if k in d: raise ValueError('duplicate_json_key')
            d[k]=v
        return d
    def bad(_): raise ValueError('nonfinite_json')
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)
def equal(a,b):
    if type(a) is not type(b): return False
    if isinstance(a,dict): return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list): return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b
def zero(x): return all(zero(v) for v in x.values()) if isinstance(x,dict) else type(x) is int and x==0
def objects(x,depth=0):
    if depth>32: raise ValueError('nested_json_depth')
    if isinstance(x,dict):
        yield x
        for v in x.values(): yield from objects(v,depth+1)
    elif isinstance(x,list):
        for v in x: yield from objects(v,depth+1)
    elif isinstance(x,str) and x.lstrip().startswith(('{','[')):
        try: y=decode(x)
        except ValueError: return
        yield from objects(y,depth+1)
def archive(raw,count,label):
    z=zipfile.ZipFile(io.BytesIO(raw)); infos=z.infolist()
    check(len(infos)==count and len({x.filename for x in infos})==count,label+':unique_roster')
    check(sum(x.file_size for x in infos)<4*1024*1024,label+':expanded_cap')
    check(all(not Path(x.filename).is_absolute() and '..' not in Path(x.filename).parts and not x.is_dir() for x in infos),label+':safe_paths')
    return z

def review(args):
    paths={'actual':args.actual,'qualification':args.qualification,'stdout':args.outer/'stdout.log','stderr':args.outer/'stderr.log'}
    raw={k:p.read_bytes() for k,p in paths.items()}
    for k,b in raw.items(): check(ident(b)==PINS[k],k+':external_pin')
    z=archive(raw['actual'],56,'actual'); q=archive(raw['qualification'],76,'qualification')
    def data(name,which='actual'):
        b=(z if which=='actual' else q).read(name);READS[which+':'+name]=ident(b);return b
    def obj(name,which='actual'): return decode(data(name,which))
    A='actual_received_v2/'; S='prepared_v2_r2/source/'; Q='qualification_v2/'
    manifest=obj('ACTUAL_CHECKPOINT_MANIFEST_V2.private.json')
    check(set(z.namelist())==set(manifest['files'])|{'ACTUAL_CHECKPOINT_MANIFEST_V2.private.json'},'complete_actual_bundle_roster')
    for n,pin in manifest['files'].items(): check(ident(data(n))==pin,'bundle_pin:'+n)
    op=obj(A+'OPERATOR_RESULT.json'); r=obj(A+'unpacked/science/science/RESULTS.json')
    exc=obj(A+'unpacked/science/science/EXCEPTION.private.json'); guard=obj(A+'unpacked/science/OFFLINE_GUARD.json')
    fetch=obj(A+'unpacked/fetch/FETCH_RESULT.json'); receipts=obj(A+'RAW_TERMINAL_COLLECT_EVIDENCE.private.json')
    freeze=obj(S+'SOURCE_PACK_FREEZE.json'); sci=obj(S+'SCIENTIFIC_PROTOCOL.json'); old=obj(S+'prepared/ORIGINAL_SCIENTIFIC_PROTOCOL.json')
    expected=dict(freeze['files']);expected['SOURCE_PACK_FREEZE.json']=ident(data(S+'SOURCE_PACK_FREEZE.json'))
    check(len(expected)==25 and op['source_before']==op['source_after']==expected and op['source_unchanged'] is True,'all_25_runtime_sources_bound_unchanged')
    for n,pin in expected.items(): check(ident(data(S+n))==pin,'runtime_source:'+n)
    sourcezip=data('prepared_v2_r2/PUBLIC_GREEDY_COMPAT_SOURCE_PACK_V2.zip');check(ident(sourcezip)==op['source_archive'],'source_zip_pin')
    with archive(sourcezip,25,'source') as sz:
        check(set(sz.namelist())==set(expected),'source_zip_roster')
        for n,pin in expected.items(): check(ident(sz.read(n))==pin,'source_zip_member:'+n)
    check(r['protocol_sha256']==ident(data(S+'SCIENTIFIC_PROTOCOL.json'))['sha256'] and r['source_manifest_sha256']==ident(data(S+'science/SOURCE_MANIFEST.json'))['sha256'],'science_protocol_source_binding')
    azraw=data(A+'RESULTS_ARCHIVE.zip');check(ident(azraw)==op['results_archive'],'result_zip_pin')
    inventory=obj(A+'unpacked/ARCHIVE_CONTENTS.json')['files']
    check(inventory==op['artifact_inventory'] and len(inventory)==12 and sum(v['bytes'] for v in inventory)==op['artifact_payload_bytes']==17276,'artifact_inventory_and_logical_bytes')
    with archive(azraw,13,'result') as az:
        check(set(az.namelist())=={v['name'] for v in inventory}|{'ARCHIVE_CONTENTS.json'},'result_zip_roster')
        for v in inventory:
            b=az.read(v['name']);check(ident(b)=={k:v[k] for k in ('bytes','sha256')} and b==data(A+'unpacked/'+v['name']),'artifact:'+v['name'])
        check(all(Path(n).suffix not in ('.npz','.npy','.safetensors') for n in az.namelist()),'no_array_or_checkpoint_results')
    check(op['scientific_completed'] is False and op['scientific_gates_passed'] is None and r['status']=='execution_failed' and r['phase']=='identity' and r['quality_admission']=='NOT_EVALUATED','science_failed_before_quality')
    check(r['failure']=={'type':'ValueError','reason':'lineage_protocol_exact_additions'},'exact_failure')
    check(r['load_counts']==op['science_load_counts'] and len(r['load_counts'])==10 and zero(r['load_counts']),'all_load_counts_zero')
    check(r['forward_counts']==op['science_forward_counts'] and zero(r['forward_counts']),'all_forward_position_counts_zero')
    check(all(type(r[k]) is int and r[k]==0 for k in ('construction_attempts','optimizer_updates','autograd_calls','production_writes','independent_holdout_reads')),'other_scientific_counts_zero')
    check(r['checkpoint_access_attempted'] is False and r['checkpoint_weights_read'] is False and zero(guard['observed_counts']),'science_weight_access_zero')
    check(r['failure_detail']['persisted'] is True and exc['truncated'] is False and r['failure_detail']['truncated'] is False,'full_exception_preserved')
    for kind in ('message','traceback'): check(ident(exc[kind].encode())=={'bytes':exc['original_'+kind+'_bytes'],'sha256':exc['original_'+kind+'_sha256']},'exception_'+kind+'_digest')
    check(exc['message']==r['failure']['reason'] and 'greedy_lineage.py", line 47' in exc['traceback'],'failure_source_location')
    existing={'execution_lineage','model_load_assets_manifest_sha256'}
    extra={'loader_compatibility','prior_failed_source_sha256','scientific_thresholds_algorithm_and_caps_changed'}
    check(set(sci)==set(old)|existing|extra,'exact_five_protocol_extensions')
    check(all(equal(sci[k],v) for k,v in old.items() if k!='source_manifest_sha256'),'original_values_and_types_equal')
    tree=ast.parse(data(S+'science/greedy_lineage.py').decode())
    gates=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='require' and len(n.args)==2 and isinstance(n.args[1],ast.Constant) and n.args[1].value=='lineage_protocol_exact_additions']
    term=ast.parse("set(protocol) == set(original) | {'execution_lineage', 'model_load_assets_manifest_sha256'}",mode='eval').body
    check(len(gates)==1 and gates[0].lineno==47 and ast.dump(gates[0].args[0])==ast.dump(term),'frozen_gate_exact_ast')
    check(set(sci)!=set(old)|existing,'deterministic_fieldset_rejection')
    check(fetch==op['fetch_result'] and fetch['acquisition_attempted']==1 and fetch['automatic_retry'] is False and fetch['checkpoint_rehash_verified'] is True,'one_new_fetch_complete')
    check(fetch['expected']==op['checkpoint_final_identity'] and fetch['expected']['bytes']==28143920 and all(fetch[k]==28143920 for k in ('final_body_application_bytes_read','disk_bytes_written','rehash_bytes_read')),'fixed_fetch_identity_and_byte_counts')
    check(op['old_fetch_status']==fetch['old_fetch_state']=='UNKNOWN unchanged' and op['scientific_retry_performed'] is False,'unknown_history_and_no_science_retry')
    for name,exit_code in (('fetch',0),('science',1)):
        p=op['phases'][name];check(p['child_exit_code']==exit_code and p['child_terminal_received'] is True and p['terminal_unknown'] is False and p['complete_child_cost_available'] is True and p['cleanup_completed'] is True and p['cleanup_kill_sent']==p['cleanup_kill_attempted']==0,'normal_terminal_cost:'+name)
    records=receipts['records'];er=records['execute_normal_result']['result'];cr=records['collect_normal_result']['result']
    check(records['execute_normal_result']['ok'] is True and records['collect_normal_result']['ok'] is True and er['state']=='REMOTE_TERMINAL' and er['outcome']['provider_terminal_state']=='failed' and er['receipts']['run']['cloud_execution_stopped'] is True,'normal_failed_and_stopped')
    check(cr['state']=='COLLECTED' and cr['effects']['release']['status']=='confirmed' and cr['receipts']['release']['phase']=='released','normal_collected_released')
    check(er['adapter_job_id']==cr['adapter_job_id'] and er['digest']==cr['digest'] and er['artifact_manifest']==cr['artifact_manifest'],'same_normal_run_and_artifacts')
    for readkey,normalkey in (('execute_read','execute_normal_result'),('collect_read','collect_normal_result')):
        check(any(equal(x,records[normalkey]) for x in objects(records[readkey])),'raw_normal_output:'+readkey)
    for name in ('OPERATOR_RESULT.json','RESULTS_ARCHIVE.zip'):
        pin=ident(data(A+name)); rows=[v for k,v in er['artifact_manifest'].items() if k.endswith('/'+name)]
        check(rows==[{'size':pin['bytes'],'sha256':pin['sha256']}],'provider_artifact:'+name)
    check(raw['stdout']==data(A+'OPERATOR_RESULT.json') and raw['stderr']==b'','independent_outer_logs_byte_equal')
    check(receipts['evidence_gap']['lost_raw_transient_nonterminal_status_calls']==1,'lost_transient_read_not_hidden')
    qo=obj(Q+'actual_v2/OPERATOR.private.json','qualification');qc=obj(Q+'actual_v2/controls/CONTROLS.private.json','qualification');qf=obj(Q+'QUALIFICATION_FREEZE_V2.json','qualification')
    check(ident(data(Q+'actual_v2/OPERATOR.private.json','qualification'))=={'bytes':14797,'sha256':'65e8341c5efc5ded00ccb6cd8c0ec04d1b741915a1f0a0067b50d4d54a7e082b'},'qualification_operator_original_pin')
    check(ident(data(Q+'actual_v2/controls/CONTROLS.private.json','qualification'))=={'bytes':21315,'sha256':'88c2803b50de16456012f06a2df20f2d1df7314882303bfba594b2b6299ef939'},'qualification_controls_original_pin')
    qs={'production':qf['production_files'],'qualification':qf['qualification_files']}
    check(qo['source_before']==qo['source_after']==qc['source_before']==qc['source_after']==qs and len(qs['production'])==29 and len(qs['qualification'])==4,'qualification_33_sources_bound')
    for section,prefix in (('production','prepared_v2_r2/'),('qualification',Q)):
        for n,pin in qs[section].items(): check(ident(data(prefix+n,'qualification'))==pin,'qualification_source:'+prefix+n)
    check(qc['status']=='passed' and qc['attempted_groups']==qc['passed_groups']==8 and qc['assertions_attempted']==qc['assertions_completed']==71 and qc['fixture_counts']==qo['qualification_summary']['fixture_counts'],'qualification_8_71_original_results')
    check(qo['new_qualification_attempts']==1 and qo['old_suites_executed']==qo['real_model_or_fetch_or_cloud_calls']==0 and qo['child_exit_code']==0 and qo['terminal_unknown'] is False,'qualification_single_attempt_scope')
    for k,p in paths.items(): check(ident(p.read_bytes())==PINS[k],k+':unchanged_after')
    return {'status':'passed_metadata_review_of_failed_science','science_result':r,'exception_without_traceback':{k:v for k,v in exc.items() if k!='traceback'},'source_roster':expected,'artifact_inventory':inventory,'protocol_unadmitted_fields':sorted(extra),'normal_route':{'provider_terminal':'failed','cloud_stopped':True,'collected':True,'release_confirmed':True,'outer_logs_independently_equal':True},'evidence_gap':receipts['evidence_gap'],'fetch':fetch,'science_guard':guard,'costs':{'fetch_whole_child':op['phases']['fetch'],'science_whole_child':op['phases']['science'],'operator_self_cpu_seconds_before_receipt':op['operator_self_cpu_seconds_before_receipt'],'operator_wall_seconds_before_receipt':op['operator_wall_seconds_before_receipt'],'operator_self_peak_rss_kib_before_receipt':op['operator_self_peak_rss_kib_before_receipt'],'provider_billing':None,'full_controller_cpu':None,'lost_transient_read_cost':None},'logical_file_io':op['file_io'],'qualification':{'summary':qo['qualification_summary'],'whole_child_cpu':qo['whole_child_tree_cpu_seconds'],'whole_child_wall':qo['whole_child_tree_wall_seconds'],'peak_rss_kib':qo['waited_process_peak_rss_kib'],'supervisor_self_prefix':qo['operator_self_cost_before_receipt'],'scope':'Existing limited mock qualification; no rerun; main stub bypassed real perform and lineage.'}}

def main():
    ap=argparse.ArgumentParser()
    for name in ('actual','qualification','outer','out'):ap.add_argument('--'+name,required=True,type=Path)
    args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=False);wall=time.perf_counter();cpu=time.process_time()
    result={'status':'failed_metadata_review'}
    try: result=review(args)
    except Exception as error:
        result['error']={'type':type(error).__name__,'message':str(error)}
        (args.out/'REVIEW_EXCEPTION.private.txt').write_text(traceback.format_exc())
    finally:
        result.update(schema='hepta.pythia.compat-v2.failure-independent-review.v1',checks=CHECKS,checks_total=len(CHECKS),checks_passed=sum(x['passed'] for x in CHECKS),read_identities=READS,input_pins=PINS,review_source_identity=ident(Path(__file__).read_bytes()),review_cost_before_write={'wall_seconds':time.perf_counter()-wall,'cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'New stdlib metadata processing only; earlier manual reads, Library transfer and provider/controller cost excluded.'})
        (args.out/'V2_FAILURE_REVIEW_RESULTS_V1.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'passed':result['checks_passed'],'total':result['checks_total']}))
    return 0 if result['status']=='passed_metadata_review_of_failed_science' else 1
if __name__=='__main__': raise SystemExit(main())
