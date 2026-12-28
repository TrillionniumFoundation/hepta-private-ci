"""Independent inert full readback. No forward, VJP, codec, tanh or FD replay."""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,os,resource,signal,sys,time,traceback,zipfile
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gain_io as io
import gain_contract as C
from gain_admission import configure

SCHEMA='ndu.joint-raw-gain.saved-readback-causal.v1'
PRODUCER_SOURCE='9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff'
EXTERNAL='__joint_gain_stencil_reference_v1__'


def full_pin(path, maximum):
    path=Path(path)
    if path.is_symlink() or not path.is_file(): raise ValueError('Whole regular original')
    before=path.stat(); size=0; h=hashlib.sha256()
    with path.open('rb') as f:
        while True:
            chunk=f.read(1<<20)
            if not chunk: break
            size+=len(chunk)
            if size>maximum: raise ValueError('Whole original cap')
            h.update(chunk)
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns) or size!=before.st_size:
        raise ValueError('Original changed during complete read')
    return {'bytes':size,'sha256':h.hexdigest()}


def _refs(value):
    seen=set(); found={}; todo=[value]
    while todo:
        x=todo.pop()
        if type(x) not in (dict,list,tuple) or id(x) in seen: continue
        seen.add(id(x))
        if type(x) is dict and EXTERNAL in x:
            if set(x)!={EXTERNAL,'instance'} or type(x['instance']) is not int: raise ValueError('Exact external marker')
            if x['instance'] in found and found[x['instance']]!=x[EXTERNAL]: raise ValueError('Conflicting reference instance')
            found[x['instance']]=x[EXTERNAL]
        elif type(x) is dict: todo.extend(y for p in x.items() for y in p)
        else: todo.extend(x)
    return found


def readback(root,source_sha,binding,writer):
    if source_sha!=PRODUCER_SOURCE: raise ValueError('Unchanged frozen JointStep producer source')
    source=io.source_inventory(root,source_sha,C.SOURCE_CAP)
    import gain_saved_causal as causal
    configure(root)
    from hl_admission import normal
    from hl_io import unwrap_tool
    from hl_retention import RetainedView
    from mm4_typed import GraphView
    if (set(binding)!={'schema','source_manifest_sha256','normal','output_root','run_binding','receipt','archive_report','archive'}
        or binding['schema']!='ndu.joint-raw-gain.saved-input.v1' or binding['source_manifest_sha256']!=source_sha):
        raise ValueError('Complete actual readback input; null templates cannot pass')
    def original(label,pin,cap):
        if type(pin) is not dict or set(pin)!={'path','bytes','sha256'} or not Path(pin['path']).is_absolute():
            raise ValueError('Actual full original descriptor '+label)
        raw=io.read_file(pin['path'],cap,pin);writer.raw(label+'.original.json',raw);return raw
    n=binding['normal']
    if set(n)!={'job_id','request','start','status','logs','representation','start_representation'}: raise ValueError('Explicit normal formats')
    request=json.loads(original('NORMAL_REQUEST',n['request'],C.META_CAP))
    start_raw=original('NORMAL_START',n['start'],C.META_CAP)
    start=json.loads(start_raw)
    if n['start_representation']=='tool-envelope': start=unwrap_tool(start)
    elif n['start_representation']!='flat-json': raise ValueError('Explicit START original representation')
    status=original('NORMAL_STATUS',n['status'],C.META_CAP);logs=original('NORMAL_LOGS',n['logs'],C.META_CAP)
    proof=normal(status,logs,n['job_id'],representation=n['representation'])
    if type(start) is not dict or start.get('job_id')!=n['job_id']: raise ValueError('Same actual START job')
    if 'launch_nonce' in start and start['launch_nonce']!=proof['status']['launch_nonce']: raise ValueError('Same actual normal launch nonce')
    out=Path(binding['output_root'])
    rb=binding['run_binding'];rbraw=io.read_file(rb['path'],C.META_CAP,rb);rbind=json.loads(rbraw)
    writer.raw('ROOT_RUN_BINDING.original.json',rbraw)
    expected_args=['-I','-B','-u',str(Path(root)/'source/run_once.py'),'--root',str(root),
        '--source-sha',source_sha,'--binding',rb['path'],'--binding-sha',rb['sha256'],'--output',str(out)]
    if (request.get('host')!='rog' or request.get('executable')!='/usr/bin/python3.14'
        or request.get('idempotency_key')!=C.KEY or request.get('args')!=expected_args
        or request.get('cpu_quota_percent')!=100 or request.get('memory_max_bytes')!=C.ADDRESS_SPACE
        or request.get('timeout_seconds')!=600 or rbind['output_root']!=str(out)
        or rbind['source_manifest_sha256']!=source_sha): raise ValueError('Exact original science invocation and source')
    for name in ('stdout','stderr'): writer.raw('NORMAL_'+name+'.original',proof['streams'][name]['raw'])
    stdout=json.loads(proof['streams']['stdout']['raw'])
    if (stdout!={'schema':'ndu.joint-raw-gain.receipt.v1','passed':True,'receipt':str(out/'RECEIPT.json')}
        or proof['streams']['stderr']['raw']!=b''): raise ValueError('Complete successful original output')
    receipt=json.loads(original('RECEIPT',binding['receipt'],C.RECEIPT_CAP))
    report=json.loads(original('ARCHIVE_REPORT',binding['archive_report'],C.ARCHIVE_REPORT_CAP))
    if (binding['receipt']['path']!=str(out/'RECEIPT.json') or binding['archive_report']['path']!=str(out/'ARCHIVE_REPORT.json')
        or receipt.get('passed') is not True or receipt['error'] is not None or receipt['preservation_errors']
        or receipt['source_manifest_sha256']!=source_sha or receipt['binding_sha256']!=rb['sha256']
        or receipt['archive_report']!=binding['archive_report'] or report.get('passed') is not True
        or report['full_member_sha_and_eof_crc_checked'] is not True): raise ValueError('All original author gates')
    arc=binding['archive']
    if (arc!={k:report[k] for k in ('path','bytes','sha256')}
        or arc['path']!=str(out/'ORIGINALS.zip') or full_pin(arc['path'],C.ARCHIVE_CAP)!={k:arc[k] for k in ('bytes','sha256')}
        or receipt['archive']!={k:report[k] for k in ('path','bytes','sha256','member_count','passed','full_member_sha_and_eof_crc_checked')}):
        raise ValueError('Same entire actual archive')
    actual=io.inventory(out/'run',file_cap=C.FILE_CAP,count_cap=C.MAX_FILES+64,total_cap=C.EVIDENCE_CAP+C.RUN_META_CAP)
    if actual!=report['members'] or len(actual)!=report['member_count']: raise ValueError('Complete disk/ZIP member equality')
    with zipfile.ZipFile(arc['path']) as z:
        if z.namelist()!=list(actual) or len(set(z.namelist()))!=len(actual): raise ValueError('No omitted/duplicate ZIP member')
        for name,pin in actual.items():
            with z.open(name) as f:
                h=hashlib.sha256();size=0
                while True:
                    chunk=f.read(1<<20)
                    if not chunk: break
                    size+=len(chunk);h.update(chunk)
                    if size>C.FILE_CAP: raise ValueError('Bounded full member')
            if {'bytes':size,'sha256':h.hexdigest()}!=pin: raise ValueError('Every member EOF/CRC/SHA')
    run=out/'run';idx=io.read_json(run/'evidence/INDEX.json',C.FILE_CAP)
    if idx['run_identity']!=rb['sha256'] or idx['failed'] or idx['complete_readback'].get('passed') is not True:
        raise ValueError('Complete retained source identity and closure')
    view=RetainedView(run/'evidence',idx['blobs']);typed=[]
    # Read EVERY stored blob even when unused after a failure or duplicate graph.
    if sum(p['bytes'] for p in idx['blobs'].values())!=idx['raw_unique_bytes'] or idx['raw_unique_bytes']>C.RAW_CAP:
        raise ValueError('Exact unique raw accounting')
    for digest,pin in idx['blobs'].items():
        if digest!=pin['sha256']: raise ValueError('CAS key identity')
        view.raw(pin)
    for key,item in idx['stencils'].items():
        graph=dict(item['graph']);graph['parts']=tuple(graph['parts'])
        gv=GraphView(graph,view.load_part)
        try: typed.append({'stencil':key,'report':gv.validate()})
        finally: gv.close()
    labels=Counter();entries={};objects={};candidate_origins={};comparisons={x['sequence']:x for x in idx['comparisons']}
    if len(comparisons)!=len(idx['entries']): raise ValueError('Every ACK has a complete saved comparison')
    selected={'GAIN.COMPLETE_RESULT','gain.complete_case.return','gain.complete_forward.return','gain.complete_reverse.return',
        'gain.inputs.ledger','gain.checkpoint.ledger','gain.warmup.ledger','gain.zero_gain_original_word_comparison'}
    for pos,e in enumerate(idx['entries'],1):
        if e['sequence']!=pos or e['name']!='%06d.json'%pos: raise ValueError('Complete contiguous actual entries')
        record,gv=view.graph(e)
        try:
            validation=gv.validate();value=gv.materialize();found=_refs(value)
        finally: gv.close()
        expected={x['instance']:x['key'] for x in record['stencil_instances']}
        if (found!=expected or set(found)!=set(range(len(found))) or any(k not in idx['stencils'] for k in found.values())
            or record['run_identity']!=rb['sha256'] or record['cross_boundary_aliases_rejected'] is not True):
            raise ValueError('Lossless external-instance graph closure')
        cp=comparisons[pos]
        check=io.read_json(run/'evidence/comparisons'/('%06d.json'%pos),C.FILE_CAP,cp['pin'])
        if check['entry']!=e or check.get('passed') is not True: raise ValueError('Every original full comparison passed')
        reuse=record['reused_candidate_entry']
        if reuse is not None:
            if type(reuse) is not int or not 1<=reuse<pos or entries[reuse]['graph']!=record['graph']:
                raise ValueError('Same prior complete candidate graph, not a skipped call')
        entries[pos]=record;labels[e['label']]+=1
        if e['label'] in {'gain.candidate.%d.return'%m for m in range(4)}:
            candidate_origins[pos]={'identity':value['identity'],'mode':value['modality'],
                'owner_identity':value['owner']['identity'],'cache_identity':value['source_composed_identity']}
        if (e['label'] in selected or e['label'].startswith('gain.fixed_fd.') and e['label'].endswith('.return')
            or causal.retain_for_join(e['label'],e['phase'])):
            objects[pos]=value
        typed.append({'sequence':pos,'typed':validation,'external_instances':len(found)})
    def values(label): return [(i,objects[i]) for i,r in entries.items() if r['label']==label]
    def one(label):
        pairs=values(label)
        if len(pairs)!=1: raise ValueError('Unique required original '+label)
        return pairs[0][1]
    result=one('GAIN.COMPLETE_RESULT')
    if (json.loads(io.json_bytes(result))!=io.read_json(run/'RESULT.json',C.RUN_META_CAP)
        or result.get('passed') is not True or result['matrix']!=C.qualification_matrix()
        or result['actual_operator_counts']!={'forward':20,'candidate':80,'reverse':2,'candidate_reverse':8}
        or result['source_manifest_sha256']!=source_sha or result['training_or_hard_quality_gain_claimed'] is not False):
        raise ValueError('Same complete fixed actual RESULT, not a recomputation')
    wanted={'gain.complete_forward.return':20,'gain.complete_reverse.return':2,'gain.complete_case.return':10,
        'gain.zero_gain_original_word_comparison':2,'gain.warmup.ledger':2}
    for m in range(4):
        wanted['gain.candidate.%d.request'%m]=20;wanted['gain.candidate.%d.return'%m]=20
        wanted['gain.exponential.%d.request'%m]=20;wanted['gain.exponential.%d.return'%m]=20
        wanted['gain.candidate_raw_vjp.%d.return'%m]=2
    for group in C.GROUPS: wanted['gain.fixed_fd.'+group+'.return']=1
    if any(labels[k]!=v for k,v in wanted.items()): raise ValueError('Actual named call matrix')
    for label,count in (('gain.inputs.ledger',65),('gain.checkpoint.ledger',61),('gain.warmup.ledger',44)):
        for _,v in values(label):
            if len(v['rows'])!=count or v['failed'] or v['limits']!=v['reserved'] or v['reserved']!=v['returned_work']:
                raise ValueError('Original complete Recorder work')
    for _,v in values('gain.zero_gain_original_word_comparison'):
        if v['checks']!=(True,)*8 or v['candidate_blocks_actually_called']!=4 or v['charge']!=C.forward_work():
            raise ValueError('Actual zero-gain carry still paid four candidates')
    for case in C.CASES:
        case_result=result['cases'][case]
        if len(case_result['rows'])!=2: raise ValueError('Original N2, not single-row qualification')
        for row in case_result['rows']:
            ref=row['complete_forward_return'];i=ref['sequence']
            if ref['sha256']!=idx['entries'][i-1]['sha256'] or entries[i]['label']!='gain.complete_forward.return':
                raise ValueError('Case points to its actual complete forward return')
            f=objects[i]
            if f['identity']!=row['forward_identity'] or f['parent_identity']!=row['parent_identity'] or f['owner_identity']!=row['owner_identity']:
                raise ValueError('Case/row/owner/current-parent identity')
            for item in f['candidate_returns']:
                r=item['receipt'];j=r['sequence']
                if (r['sha256']!=idx['entries'][j-1]['sha256'] or entries[j]['label']!='gain.candidate.%d.return'%item['mode']
                    or r.get('durable') is not True or r['run_identity']!=rb['sha256']
                    or candidate_origins[j]!={'identity':item['identity'],'mode':item['mode'],
                        'owner_identity':f['owner_identity'],'cache_identity':f['cache_identity']}):
                    raise ValueError('All four complete actual candidate receipts')
            if tuple(x['mode'] for x in f['candidate_returns'])!=(0,1,2,3):
                raise ValueError('Exactly one original candidate for each modality')
            for flow,item in zip(f['flows'],f['candidate_returns']):
                if (flow['mode']!=item['mode'] or flow['candidate_identity']!=item['identity']
                    or flow['candidate_receipt']!=item['receipt']):
                    raise ValueError('Actual flow binds the same complete candidate return')
    for group in C.GROUPS:
        original=one('gain.fixed_fd.'+group+'.return')
        if original!=result['directional_comparisons'][group] or original.get('passed') is not True:
            raise ValueError('Actual preregistered FD returns; never rerun or retune')
    process=io.read_json(run/'PROCESS.json',C.RUN_META_CAP)
    admitted=io.read_json(run/'ADMISSION.json',C.RUN_META_CAP)
    if (process.get('passed') is not True or process['error'] is not None or process['preservation_errors']
        or process['source_manifest_sha256']!=source_sha or process['binding_sha256']!=rb['sha256']
        or admitted['root_binding']!=rbind or admitted['run_identity']!=rb['sha256'] or admitted['source']!=source
        or io.read_json(run/'SOURCE_BEFORE.json',C.RUN_META_CAP)!=source
        or io.read_json(run/'SOURCE_AFTER.json',C.RUN_META_CAP)!=source): raise ValueError('All actual process/source gates')
    if (len(idx['entries'])>C.MAX_ENTRIES or len(actual)>C.MAX_FILES+64
        or receipt['wall_seconds']>C.TOTAL_WALL or receipt['closing_seconds']>C.CLOSE_WALL):
        raise ValueError('Declared finite actual caps')
    causal_report=causal.verify(idx,entries,objects,result,writer)
    complete={'schema':SCHEMA,'passed':True,'normal_job':n['job_id'],'source_manifest_sha256':source_sha,
        'run_identity':rb['sha256'],'archive':arc,'full_archive_members':len(actual),
        'complete_typed_graph_readback':typed,'named_labels':dict(labels),'actual_operator_counts':result['actual_operator_counts'],
        'scientific_or_numerical_replay_calls':0,'new_target_reads':0,'no_new_gradient_accuracy_claim':True,
        'independent_causal_join':causal_report}
    writer.json('READBACK_FULL_RETURN.json',complete)
    return complete


def main():
    p=argparse.ArgumentParser()
    for name in ('root','source-sha','reader-source-sha','binding','binding-sha','output'):p.add_argument('--'+name,required=True)
    a=p.parse_args();began=time.monotonic();out=io.directory(a.output,exclusive=True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(240,270))
    resource.setrlimit(resource.RLIMIT_AS,(C.ADDRESS_SPACE,C.ADDRESS_SPACE))
    def hard_exit(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,hard_exit);signal.signal(signal.SIGXCPU,hard_exit);signal.alarm(300)
    writer=io.Writer(out,file_cap=8<<20,count_cap=32,total_cap=16<<20);result=None;error=None
    try:
        reader_root=Path(__file__).resolve().parent.parent
        before=io.source_inventory(reader_root,a.reader_source_sha,C.SOURCE_CAP)
        writer.json('READER_SOURCE_BEFORE.json',before)
        writer.raw('READER_SOURCE_MANIFEST.original.json',io.read_file(reader_root/'SOURCE_MANIFEST.json',C.SOURCE_CAP))
        raw=io.read_file(a.binding,C.META_CAP)
        if io.sha(raw)!=a.binding_sha:raise ValueError('Actual root reader binding')
        writer.raw('READER_BINDING.original.json',raw)
        result=readback(Path(a.root).resolve(strict=True),a.source_sha,json.loads(raw),writer)
        after=io.source_inventory(reader_root,a.reader_source_sha,C.SOURCE_CAP)
        writer.json('READER_SOURCE_AFTER.json',after)
        if before!=after: raise ValueError('Independent consumer source changed during readback')
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    summary={'schema':SCHEMA,'passed':error is None and result is not None,'error':error,
        'wall_seconds':time.monotonic()-began,'new_scientific_calls':0,'automatic_retry':False,
        'reader_source_manifest_sha256':a.reader_source_sha,'producer_source_manifest_sha256':a.source_sha}
    writer.json('RESULT.json',summary);print(json.dumps(summary,sort_keys=True),flush=True)
    os._exit(0 if summary['passed'] else 1)


if __name__=='__main__':main()
