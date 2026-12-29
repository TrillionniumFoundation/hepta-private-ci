"""Independent byte/index/count audit of saved ZIPs; no candidate execution."""
import collections, hashlib, json, struct, zipfile, zlib
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parent
NEW=ROOT/'originals'
OUR=ROOT.parent/'ndu_full_ndu_pullback_v1'
checks=[]

def need(v, label):
    checks.append({'label':label,'passed':bool(v)})
    if not v: raise ValueError(label)

def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,o):
    with p.open('xb') as f:f.write((json.dumps(o,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode())

def archive(base, rel, report_rel, tag):
    b=(base/rel).read_bytes(); r=json.loads((base/report_rel).read_bytes())
    need(ident(b)==r['archive'],tag+'.whole_archive_pin')
    need(b[-22:-18]==b'PK\x05\x06' and b[-2:]==b'\0\0',tag+'.EOCD')
    end=struct.unpack('<4s4H2LH',b[-22:])
    need(end[5]+end[6]==len(b)-22,tag+'.central_directory_exact_EOF')
    data={}; observed=[]
    with zipfile.ZipFile(base/rel) as z:
        info=z.infolist(); names=[x.filename for x in info]
        need(len(names)==len(set(names)) and not z.comment,tag+'.unique_names_no_comment')
        expected={x['name']:x for x in r['members']}
        need(len(expected)==len(r['members']) and set(names)==set(expected),tag+'.exact_member_set')
        for i in info:
            p=PurePosixPath(i.filename)
            need(not p.is_absolute() and '..' not in p.parts and not i.is_dir(),tag+'.namespace.'+i.filename)
            with z.open(i) as f: v=f.read(); need(f.read(1)==b'',tag+'.member_EOF.'+i.filename)
            row=dict(name=i.filename,**ident(v),crc32=zlib.crc32(v)&0xffffffff)
            need(row==expected[i.filename] and i.file_size==len(v) and i.CRC==row['crc32'],tag+'.member_pin.'+i.filename)
            data[i.filename]=v;observed.append(row)
    return data,{'archive':r['archive'],'members':len(observed),'member_table_sha256':hashlib.sha256(json.dumps(observed,sort_keys=True,separators=(',',':')).encode()).hexdigest()}

failed,failed_report=archive(NEW,'ACTUAL.original.zip','ARCHIVE_REPORT.json','concurrent_failed')
current,current_report=archive(NEW,'pure_actual_v2/ACTUAL.original.zip','pure_actual_v2/ARCHIVE_REPORT.json','concurrent_success')
prior,prior_report=archive(OUR,'ACTUAL.original.zip','ARCHIVE_REPORT.json','our_success')
need(len(failed)==4 and not any(n.endswith('START.original.json') for n in failed),'failed_no_child_start_in_exact_inventory')
need(json.loads(failed['actual_v1/FAILED_ADMISSION.json'])['passed'] is False,'failed_admission_preserved')
need(json.loads((NEW/'ACTUAL_RECEIPT.json').read_bytes())['passed'] is False,'failed_outer_receipt')
need(json.loads((NEW/'OUTER_FAILED.json').read_bytes())['message']=='Fixed local disk admission','failed_exact_reason')

summaries={}; all_records={}
for tag,base,data,report in [('concurrent',NEW,current,current_report),('ours',OUR,prior,prior_report)]:
    prefix='actual_v1/'
    def j(n):return json.loads(data[prefix+n])
    mf=json.loads(data['SOURCE_MANIFEST.json']); protocol=json.loads(data['PROTOCOL.json'])
    source={m['name']:{k:m[k] for k in ('bytes','sha256')} for m in mf['members']}
    need(len(source)==len(mf['members'])==13,tag+'.13_sources')
    for name,pin in source.items():
        need(ident(data[prefix+'SOURCE_ORIGINALS/'+name])==pin,tag+'.source_original.'+name)
        need(data[prefix+'SOURCE_ORIGINALS/'+name]==(base/'source'/name).read_bytes(),tag+'.source_matches_fixed_tree.'+name)
    need(j('SOURCE_BEFORE.json')==j('SOURCE_AFTER.json')==source,tag+'.source_before_after')
    request,start,status,result=j('REQUEST.json'),j('START.original.json'),j('STATUS.original.json'),j('returns/RESULT.json')
    need(request['argv']==start['argv'],tag+'.request_start_argv')
    need(request['source_manifest']==ident(data['SOURCE_MANIFEST.json']) and request['protocol']==ident(data['PROTOCOL.json']),tag+'.request_control_pins')
    need(request['limits']==protocol['limits'] and request['attempt_number']==1 and request['automatic_retries']==0,tag+'.limits_and_attempt')
    need(status['returncode']==0 and status['error'] is None and status['result_parse_error'] is None and status['passed'] is True,tag+'.normal_success')
    need(status['source_before_after_equal'] and status['all_frozen_control_pins_equal'] and status['automatic_retries']==0,tag+'.unchanged_controls')
    for key,member in [('stdout','STDOUT.original'),('stderr','STDERR.original'),('result','returns/RESULT.json')]:
        need(status[key]==ident(data[prefix+member]),tag+'.status_pin.'+key)
    index=j('returns/INDEX.json'); indexed={r['name']:r for r in index['members']}
    actual_returns={n[len(prefix+'returns/'):]:v for n,v in data.items() if n.startswith(prefix+'returns/')}
    need(set(indexed)==set(actual_returns)-{'INDEX.json'} and len(indexed)==2595,tag+'.return_index_exact_set')
    for name,pin in indexed.items():need(ident(actual_returns[name])=={k:pin[k] for k in ('bytes','sha256')},tag+'.return_index_pin.'+name)
    need(sum(len(actual_returns[n]) for n in indexed)==index['bytes_before_index'],tag+'.indexed_bytes')
    recnames=sorted(n for n in actual_returns if n.startswith('record_'))
    need(recnames==['record_%06d.json'%i for i in range(1,2593)],tag+'.2592_sequential_records')
    records={n:json.loads(actual_returns[n]) for n in recnames};all_records[tag]={n:actual_returns[n] for n in recnames}
    labels=collections.Counter(r['label'] for r in records.values())
    need(dict(labels)==j('returns/LABEL_COUNTS.json'),tag+'.complete_label_count')
    passed=[r for r in records.values() if r['label'].startswith('check.')]
    need(len(passed)==133 and all(r['value']['passed'] is True for r in passed),tag+'.133_saved_true_checks')
    completes=[r['value']['case'] for r in records.values() if r['label']=='case.complete']
    need(completes==['P%02d'%i for i in range(1,11)]==result['completed_cases'],tag+'.10_completed_cases')
    calls=j('returns/CALLS.json')
    need([c['id'] for c in calls]==list(range(1,90)),tag+'.89_sequential_calls')
    need(all(c['attempted'] is True for c in calls),tag+'.89_attempted')
    for c in calls:
        for field in ['request','return','failure']:
            if field not in c:continue
            row=c[field]; need(ident(actual_returns[row['name']])=={k:row[k] for k in ('bytes','sha256')},tag+'.call_pin.%s.%s'%(c['id'],field))
        if c['expected_rejection'] is None:
            need(c['returned'] is True and c['retained'] is True and 'return' in c,tag+'.call_return.%s'%c['id'])
        else:
            need(c['returned'] is False and c['retained'] is False and c['expected_rejection_retained'] is True and c['primary_exception']['type']==c['expected_rejection'],tag+'.expected_rejection.%s'%c['id'])
    count=dict(collections.Counter(c['case'] for c in calls))
    need(count==protocol['expected_main_by_case']==result['by_case'],tag+'.case_named_counts')
    need(sum(c['returned'] for c in calls)==sum(c['retained'] for c in calls)==80 and sum(c['expected_rejection'] is not None for c in calls)==9,tag+'.80_returns_9_rejections')
    need(result['inner_counts']==protocol['expected_inner_returns'],tag+'.inner_matrix')
    need(result['passed'] is True and result['failure'] is None and result['checks']==133 and result['vector_or_native_or_encoder_executions']==0 and result['hard_codec_or_target_accesses']==0 and result['whole_model_gradient_qualified'] is False,tag+'.scientific_scope')
    # Inner operation counts are retained in complete records as well as RESULT.
    inner_gate=[r for r in passed if r['label']=='check.inner_fixed_primitive_matrix']
    need(len(inner_gate)==1,tag+'.retained_inner_count_comparison')
    summaries[tag]={'source_manifest':ident(data['SOURCE_MANIFEST.json']),'archive':report,'request':request,'start':start,'status':status,'result':result,'record_files':len(records),'index_files':len(indexed),'checks':len(passed),'calls':len(calls),'inner_count_saved_gate':inner_gate[0]}
    dest=ROOT/(tag+'_controls');dest.mkdir()
    for n in ['REQUEST.json','START.original.json','STATUS.original.json','STDOUT.original','STDERR.original','SOURCE_BEFORE.json','SOURCE_AFTER.json','returns/RESULT.json']:
        p=dest/n.replace('/','__');p.write_bytes(data[prefix+n])

diff=[n for n in sorted(set(current)|set(prior)) if current.get(n)!=prior.get(n)]
same_records=[n for n in all_records['concurrent'] if all_records['concurrent'][n]==all_records['ours'].get(n)]
need(len(same_records)==2592,'all_2592_saved_scientific_records_byte_identical')
need(current['actual_v1/returns/CALLS.json']==prior['actual_v1/returns/CALLS.json'],'all_89_call_rows_byte_identical')
need(current['actual_v1/returns/LABEL_COUNTS.json']==prior['actual_v1/returns/LABEL_COUNTS.json'],'label_counts_identical')
result_diff={k:{'concurrent':summaries['concurrent']['result'].get(k),'ours':summaries['ours']['result'].get(k)} for k in set(summaries['concurrent']['result'])|set(summaries['ours']['result']) if summaries['concurrent']['result'].get(k)!=summaries['ours']['result'].get(k)}
need(set(result_diff)=={'wall_seconds'},'result_only_wall_time_differs')
out={'schema':'repo-audit.concurrent-full-ndu.saved-artifact-review.v1','passed':True,'check_count':len(checks),'fixed_head':'b46f69e733a703bcb02e0c0cab28f0ed50db7bf2','failed_archive':failed_report,'successful_runs':summaries,'different_archive_member_names':diff,'byte_identical_record_count':len(same_records),'result_differences':result_diff,'new_candidate_executions':0,'new_unit_test_executions':0,'raw_four_fee_unit_test_execution_evidence_in_36_files':False,'scope':'Saved source, archive, byte identity, index and original result review; no candidate or primitive calls.'}
save(ROOT/'SAVED_ARCHIVE_REVIEW.json',out)
save(ROOT/'ARCHIVE_CHECKS.json',checks)
print(json.dumps({'passed':True,'checks':len(checks),'failed_members':len(failed),'success_members_each':len(current),'identical_scientific_records':len(same_records),'different_members':diff,'result_difference_keys':list(result_diff)},indent=2))
