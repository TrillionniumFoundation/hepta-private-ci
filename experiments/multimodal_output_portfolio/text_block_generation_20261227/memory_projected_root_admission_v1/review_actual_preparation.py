"""Verify the source-only normal and every actual source identity."""
from pathlib import Path
import hashlib,json
B=Path(__file__).resolve().parents[1];O=Path(__file__).resolve().parent
R=B/'runtime_hia_text_block_producer_v3r2';A=R/'normal_static/originals';checks=[]
def load(p):return json.loads(p.read_bytes())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(n,v):
    checks.append({'name':n,'passed':bool(v)})
    if not v:raise AssertionError(n)
def main():
    hand=load(R/'STATIC_READY_HANDOFF.json')
    records=list(hand['controls'].values())+hand['read_only_transport_errors']
    records += [hand[k] for k in ('SOURCE_PACKET','cohort_proposal','source_manifest','executor_manifest','request','scientific_normal_template','unchanged_math_counts_budget')]
    for row in records:check('original '+row['path'],pin(Path(row['path']).read_bytes())=={k:row[k]for k in ('bytes','sha256')})
    status=load(A/'NORMAL_STATUS.original.json');logs=load(A/'NORMAL_LOGS.original.json')
    check('same successful single normal',status['job_id']==logs['job_id']==hand['job_id']=='1a2b656f769-d253-3b387'and status['state']=='succeeded'and status['exit_code']==0 and status['output_complete']and status['output_durable']and not any(status[k]for k in ('automatic_retry','timed_out','cancelled')))
    for name,n in [('stdout',320),('stderr',0)]:
        raw=(A/(name+'.original')).read_bytes();row=logs[name]
        check(name+'complete',len(raw)==n and bytes.fromhex(row['bytes_hex'])==raw==row['text'].encode()and row['offset']==0 and row['size']==row['next_offset']==n and row['eof']and status['log_bytes'][name]=={'seen':n,'stored':n}and status['log_synced'][name]and not status['log_truncated'][name]and status['log_errors'][name]is None)
    report=load(A/'STATIC_REPORT.json');after=load(A/'SOURCE_AFTER.json');process=load(A/'PROCESS.json')
    check('source-only actual complete',report['passed']and report['AST_count']==54 and report['all_destinations_create_only']and all(report[k]==0 for k in ('LP_calls','candidate_imports','native_calls','scientific_calls','target_body_reads'))and process['passed_before_archive']and process['error']is None and process['finalization_errors']==[])
    expected={}
    for folder,mf in [('source','SOURCE_MANIFEST.json'),('execution','EXECUTOR_MANIFEST.json')]:
        names=set(load(R/folder/mf)['files'])|{mf}
        for name in names:expected[folder+'/'+name]=pin((R/folder/name).read_bytes())
    check('all69 actual source return identities',len(expected)==69 and report['source_files']==expected and after=={'files':expected,'unchanged':True})
    for row in report['AST_compile_only']:check('actual AST '+row['path'],{k:row[k]for k in ('bytes','sha256')}==expected[row['path']])
    result={'schema':'ndu.T.source-preparation-root-review.v3r2','passed':True,'checks':len(checks),'normal_job':hand['job_id'],'complete_durable_stream_bytes':[320,0],'source_members':69,'actual_AST_only':54,'new_model_LP_native_codec_target_calls':0,'archive_all_members_verified_by_original_normal':True,'independent_local_full_archive_readback':False,'archive_transfer_error_and_partial_bytes_preserved':True,'admission':'Complete source/control comparison sufficient for same-source bounded T run after Git publication; extra ZIP transfer continues independently'}
    (O/'PREPARATION_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
    (O/'PREPARATION_RESULT.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
