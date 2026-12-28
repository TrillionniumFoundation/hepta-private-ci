"""Preserve an interrupted reader prefix; it is never a completed shard."""
from pathlib import Path
import os,stat
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R


def preserve(index,task,writer,checkpoint):
    io.require(task['id']==R.INTERRUPTED_ID,'one fixed interrupted original output')
    root=Path(C.NEW_ROOT)/'first_saved_readback_v1r1'/R.INTERRUPTED_ID
    before={};total=0;body=None
    try:s=root.lstat()
    except FileNotFoundError:s=None
    if s is not None:
        io.require(stat.S_ISDIR(s.st_mode) and not root.is_symlink(),'original owned flat reader prefix')
        names=sorted(root.iterdir());io.require(len(names)<=64,'finite interrupted output member count')
        for p in names:
            checkpoint();io.relative(p.name);word=io.stat_word(p)
            raw=io.read(p,C.OUTPUT_CAP);total+=len(raw)
            io.require(total<=C.OUTPUT_CAP//2,'fixed partial-copy half-output budget')
            copy=writer.raw('INTERRUPTED_PREFIX__'+p.name,raw)
            before[p.name]={'source':str(p),'stat':word,'original':io.pin(raw),'copy':copy}
            if p.name=='JOURNAL.jsonl':body=raw
        io.require(sorted(p.name for p in root.iterdir())==[p.name for p in names]
            and all(io.stat_word(root/n)==v['stat'] for n,v in before.items()),
            'original prefix whole inventory unchanged through copying')
    siblings={}
    for suffix in ('.RECEIPT.json','.original.zip'):
        p=root.with_name(root.name+suffix)
        try:word=io.stat_word(p)
        except FileNotFoundError:siblings[suffix]={'present':False};continue
        raw=io.read(p,C.OUTPUT_CAP//2);total+=len(raw)
        io.require(total<=C.OUTPUT_CAP//2,'fixed interrupted-prefix total byte budget')
        cp=writer.raw('INTERRUPTED_SIBLING'+suffix,raw)
        siblings[suffix]={'present':True,'source':str(p),'stat':word,'original':io.pin(raw),'copy':cp}
        if suffix=='.RECEIPT.json':
            value=io.decode(raw,C.OUTPUT_CAP//2)
            io.require(value.get('passed') is not True,'a late original successful receipt requires root reconciliation')
    number=task['begin'];pending=None;raw_n=compressed_n=0;trailing=0;names=sorted(index['blobs'])
    if body is not None:
        pos=0
        for line in body.splitlines(keepends=True):
            checkpoint();pos+=len(line)
            if not line.endswith(b'\n'):
                io.require(pos==len(body),'only the final partial frame may be incomplete')
                trailing=len(line);break
            io.require(len(line)<=C.ROW_CAP and number<=task['end'],'bounded actual interrupted journal prefix')
            row=io.decode(line,C.ROW_CAP)
            io.require(number<task['end'],'no entries after original slice end')
            digest=names[number];p=index['blobs'][digest]
            if row['kind']=='cas_request':
                io.require(pending is None and row['ordinal']==number and row['sha256']==digest
                    and io.exact(row['descriptor'],p),'same actual original CAS request prefix')
                pending=row
            elif row['kind']=='cas_return':
                io.require(pending is not None and row['ordinal']==number and row['sha256']==digest
                    and io.exact(row['raw'],{k:p[k] for k in ('bytes','sha256')})
                    and io.exact(row['compressed'],p['compressed']),'same actual original complete return prefix')
                raw_n+=p['bytes'];compressed_n+=p['compressed']['bytes'];number+=1;pending=None
            else:raise ValueError('Unexpected old interrupted CAS journal record')
    result={'schema':'ndu.H2.interrupted-prefix-observation.v2','old_job_id':R.INTERRUPTED_JOB,
        'root':str(root),'present':s is not None,'files':before,'siblings':siblings,
        'copied_bytes':total,'complete_return_prefix':number-task['begin'],
        'proven_repeated_raw_bytes_lower_bound':raw_n,
        'proven_repeated_compressed_bytes_lower_bound':compressed_n,
        'pending_request_preserved':pending,'partial_last_frame_bytes':trailing,
        'additional_old_read_work_unknown':True,'prefix_is_not_a_stage_completion':True,
        'original_runtime_terminal_outcome':'unknown','original_job_restarted':False}
    writer.json('INTERRUPTED_PREFIX_REPORT.json',result)
    return result
