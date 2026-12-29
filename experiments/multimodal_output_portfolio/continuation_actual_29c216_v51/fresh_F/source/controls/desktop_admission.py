"""Saved complete normal/archive admission for the independent desktop backend."""
import hashlib
import math
import re
from pathlib import Path, PurePosixPath
import stat
import zipfile
from desktop_io import canonical, external, need, parse, path, pin, read, whole
from desktop_normal import normal
import desktop_contract as dc


def unit_stderr_profile(raw, kind):
    """Preserve complete stderr; admit only the declared weight-loading rendering.

    This grammar is restricted to the fixed 1376-item loading display observed
    in both failed V4 originals. It never turns a failed normal into success.
    Timing/rate text may differ in a genuinely new F, but no other text may.
    """
    need(type(raw) is bytes and kind in ('forward','replay'),'Original complete stderr and stage')
    if kind=='replay' or not raw:
        need(raw==b'','Replay stderr remains strictly empty')
        return {'schema':'ndu.desktop-projection.stderr-profile.v5','kind':kind,
                'classification':'empty','whole_original':pin(raw),'discarded_bytes':0}
    need(len(raw)<=2 << 20,'Original declared per-stream bound')
    text=raw.decode('utf8')
    need(text.startswith('\r') and text.endswith('\n') and text.count('\n')==1,
         'One whole CR-rendered loading display and final newline only')
    frames=text[:-1].split('\r')
    need(frames[0]=='' and 2<=len(frames)-1<=4096,'Complete finite loading progress frames')
    pattern=re.compile(r'Loading weights: (?P<pct> {0,2}[0-9]{1,3})%\|(?P<bar>[ █▏▎▍▌▋▊▉]{10})\| '
        r'(?P<n>0|[1-9][0-9]{0,3})/1376 \[(?P<elapsed>[0-9]{2}:[0-5][0-9])<'
        r'(?P<remaining>\?|[0-9]{2}:[0-5][0-9]), '
        r'(?P<rate>\?it/s|(?:0|[1-9][0-9]{0,11})\.[0-9]{2}(?:it/s|s/it))\] {0,128}')
    previous=-1;previous_elapsed=-1;rows=[];symbols=' ▏▎▍▌▋▊▉█'
    for i,frame in enumerate(frames[1:]):
        match=pattern.fullmatch(frame)
        need(match is not None,'No warning, exception, ANSI escape or unclassified stderr byte')
        item=match.groupdict();n=int(item['n']);pct=int(item['pct'])
        need(0<=n<=1376 and previous<=n and 0<=pct<=100
             and item['pct']==str(pct).rjust(3) and abs(pct*1376-100*n)<=688,
             'Monotone exact bounded count and displayed whole percentage')
        eighths=(80*n)//1376;full,part=divmod(eighths,8)
        expected='█'*full+(symbols[part] if part else '')
        need(item['bar']==expected.ljust(10),'Exact corresponding ten-column block rendering')
        minute,second=map(int,item['elapsed'].split(':'));elapsed=60*minute+second
        need(previous_elapsed<=elapsed<=1200,'Loading elapsed is monotone inside original work bound')
        if i==0:
            need(n==0 and item['elapsed']=='00:00' and item['remaining']=='?' and item['rate']=='?it/s',
                 'Original complete zero-count initial loading frame')
        else:
            need(item['remaining']!='?' and item['rate']!='?it/s'
                 and any(c in '123456789' for c in item['rate'] if c.isdigit()),
                 'A numeric positive recorded loading rate after the initial frame')
        previous=n;previous_elapsed=elapsed
        rows.append({'completed_items':n,'percent':pct,'elapsed':item['elapsed'],
                     'remaining':item['remaining'],'rate':item['rate']})
    need(previous==1376 and rows[-1]['percent']==100 and rows[-1]['remaining']=='00:00',
         'Complete terminal loading-progress frame; still not evidence of mathematical success')
    return {'schema':'ndu.desktop-projection.stderr-profile.v5','kind':kind,
            'classification':'complete fixed-model loading-progress rendering only',
            'whole_original':pin(raw),'frames':rows,'rendered_total':1376,
            'discarded_bytes':0,'normal_success_inferred_from_progress':False,
            'warnings_or_exceptions_allowed':False,'old_V4_empty_stderr_rule_pass_claimed':False}


def finite_elapsed(value, maximum):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=maximum


def archive_members(record, output, cap, schema, check):
    need(type(record) is dict and set(record)=={'path','bytes','sha256'}, 'Complete original archive descriptor')
    whole(record['path'],{k:record[k] for k in ('bytes','sha256')},cap,check)
    rows={};output=path(output,True)
    with zipfile.ZipFile(record['path']) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        need(not z.comment and len(names)==len(set(names))<=256 and 'FILE_MANIFEST.json'in names,
             'Complete finite unique original ZIP namespace')
        total=0
        for info in infos:
            check();n=info.filename;p=PurePosixPath(n)
            need(not p.is_absolute() and str(p)==n and '..' not in p.parts and '\\' not in n
                 and not info.is_dir() and info.compress_type==zipfile.ZIP_STORED
                 and info.flag_bits&1==0 and stat.S_ISREG(info.external_attr>>16),
                 'Unencrypted regular exact original member')
            total+=info.file_size;need(total<=cap,'Full original member byte bound')
            h=hashlib.sha256();size=0
            with z.open(info) as f:
                while True:
                    check();b=f.read(1 << 20)
                    if not b:break
                    h.update(b);size+=len(b)
                    need(size<=info.file_size,'Exact archive member length')
            row={'bytes':size,'sha256':h.hexdigest()}
            need(size==info.file_size,'Complete member EOF/CRC')
            whole(output/n,row,cap,check);rows[n]=row
        manifest=parse(read(output/'FILE_MANIFEST.json',2 << 20,check=check))
        need(manifest['schema']==schema and manifest['files']=={k:v for k,v in rows.items() if k!='FILE_MANIFEST.json'},
             'All and only complete original manifest members')
    actual=set()
    for p in output.rglob('*'):
        check();need(not p.is_symlink(),'No unadmitted output aliases')
        if p.is_file():actual.add(p.relative_to(output).as_posix())
        need(len(actual)<=256,'Finite actual output namespace')
    need(actual==set(rows),'Complete actual output namespace equals the original ZIP')
    return rows


def preparation(binding, source_sha, check=lambda:None, full_archive=True):
    execution_source_sha=source_sha
    current_mf=read(dc.SOURCE/'SOURCE_MANIFEST.json',2 << 20,check=check)
    need(pin(current_mf)['sha256']==execution_source_sha,'Current V5 execution manifest is distinct from preparation origin')
    expected,origin_raw=dc.fixed_preparation_origin(check)
    need(canonical(binding)==canonical(expected),'Exact actual original V4 preparation binding, not a regenerated success')
    source_sha=dc.PREPARATION_SOURCE_SHA
    original_mf=read(dc.PREPARATION_SOURCE/'SOURCE_MANIFEST.json',2 << 20,check=check)
    need(pin(original_mf)['sha256']==source_sha
         and original_mf==read(dc.SOURCE/'V4_SOURCE_MANIFEST.original.json',2 << 20,check=check),
         'Exact complete original preparation source manifest')
    for name,wanted in parse(original_mf)['files'].items():
        whole(dc.PREPARATION_SOURCE/name,wanted,4 << 20,check)
    need(type(binding) is dict and set(binding)=={'job_id','normal','report','inventory','receipt','archive'},
         'Complete actual desktop preparation, no synthesized provider fields')
    locations={'report':dc.PREPARATION/'REPORT.json','inventory':dc.PREPARATION/'SHARED_INVENTORY.json',
               'receipt':dc.PREPARATION.with_name(dc.PREPARATION.name+'.RECEIPT.json'),
               'archive':dc.PREPARATION.with_name(dc.PREPARATION.name+'.original.zip')}
    for name,p in locations.items():
        need(binding[name]['path']==str(p),'Fixed actual preparation original path: '+name)
    br=read(dc.PREPARATION_REMOTE/'PREPARE_BINDING.json',1 << 20,check=check)
    cfg=dc.preparation_config(br)
    need(cfg['source_manifest_sha256']==source_sha,'Original preparation source closure; the new execution source is separate')
    request=dc.normal_request('prepare',str(dc.PREPARATION_REMOTE/'PREPARE_BINDING.json'),pin(br)['sha256'])
    norm=normal(binding['normal'],expected_job=binding['job_id'],expected_key=dc.PREP_KEY,expected_request=request)
    need(not norm['streams']['stderr'],'Complete preparation normal stderr must be empty')
    rr=external(binding['report'],2 << 20,check);ir=external(binding['inventory'],8 << 20,check)
    tr=external(binding['receipt'],1 << 20,check)
    r,t,inv=parse(rr),parse(tr),parse(ir)
    terminal=parse(norm['streams']['stdout'])
    need(terminal=={'schema':'ndu.desktop-projection.preparation-terminal.v1','passed':True,'receipt_sha256':pin(tr)['sha256']},
         'Actual complete normal stdout is this original preparation receipt')
    need(r['schema']=='ndu.desktop-projection.preparation-result.v1' and r['passed'] is True
         and r['host']=='desktop' and r['source_manifest_sha256']==source_sha
         and r['model_calls']==r['target_reads']==0 and r['automatic_retry'] is False
         and r['shared_inventory_complete'] is True and r['shared_root']==str(dc.SHARED)
         and r['model_root']==str(dc.MODEL) and finite_elapsed(r['elapsed_seconds'],1020)
         and finite_elapsed(r['observed_CPU_seconds'],235), 'Complete bounded successful metadata/install preparation')
    need(t['schema']=='ndu.desktop-projection.preparation-receipt.v1' and t['passed'] is True
         and t['source_manifest_sha256']==source_sha and t['report']==binding['report']
         and t['closing_error'] is None and t['model_calls']==t['target_reads']==0
         and t['no_automatic_retry'] is True and finite_elapsed(t['elapsed_seconds'],1020)
         and finite_elapsed(t['observed_CPU_seconds'],235)
         and {k:t['artifact'][k] for k in ('path','bytes','sha256')}==binding['archive']
         and t['artifact']['complete_readback'] is True,'Complete original preparation closing and archive')
    need(inv['schema']=='ndu.desktop-projection.shared-inventory.v1' and inv['root']==str(dc.SHARED)
         and inv['full_bytes_read'] is True, 'Original complete shared environment inventory')
    c,_=dc.contract(check=check)
    need(r['details']['environment']['packages']==c['packages']
         and r['details']['environment']['transformers_sources']==c['transformers_sources']
         and r['details']['environment']['resolved_executable']==dc.PYTHON
         and r['details']['new_model_copy_bytes']==0
         and r['details']['model_assets']['files']==[{k:x[k] for k in ('name','bytes','sha256')} for x in c['model']['assets']],
         'All fixed39 distributions,11 sources and15 model assets without a new large model copy')
    need(len(r['commands'])==5 and [x['name'] for x in r['commands']]==
         ['venv-create','pip-bootstrap','provider-install','pip-check','environment']
         and all(x['complete'] is True and x['reaped'] is True and x['returncode']==0 for x in r['commands']),
         'Five complete actual install/metadata commands')
    sb=read(dc.PREPARATION/'SOURCE_BEFORE.json',2 << 20,check=check)
    sa=read(dc.PREPARATION/'SOURCE_AFTER.json',2 << 20,check=check)
    mf=read(dc.PREPARATION_SOURCE/'SOURCE_MANIFEST.json',2 << 20,check=check)
    need(sb==sa and parse(sb)=={'manifest':pin(mf),'files':parse(mf)['files']}
         and pin(mf)['sha256']==source_sha,'Original whole source before/after identities')
    if full_archive:
        rows=archive_members(binding['archive'],dc.PREPARATION,32 << 20,'ndu.desktop-projection.files.v1',check)
        need(rows['REPORT.json']==pin(rr) and rows['SHARED_INVENTORY.json']==pin(ir), 'Same fully archived preparation originals')
    else:
        whole(binding['archive']['path'],{k:binding['archive'][k] for k in ('bytes','sha256')},32 << 20,check)
    return {'report_original':rr,'inventory_original':ir,'receipt_original':tr,
            'normal_originals':{k:external(v,20 << 20,check) for k,v in binding['normal'].items()},
            'normal_job':binding['job_id'],'full_archive_revisited':full_archive,
            'preparation_source_manifest_sha256':source_sha,
            'execution_source_manifest_sha256':execution_source_sha,
            'explicit_reused_preparation_binding_original':origin_raw,
            'new_pip_or_environment_copy_claimed':False}


def completed_unit(binding, source_sha, kind, unit_id, check=lambda:None, column=None):
    need(type(binding) is dict and set(binding)=={'job_id','normal','unit_binding','receipt','archive'},
         'Original complete desktop unit controls and archive')
    root=dc.work_root(kind,unit_id,column);output=root/(kind+'_once_v1')
    need(kind in ('forward','replay') and unit_id in ('02','03')
         and binding['unit_binding']['path']==str(root/(kind+'.BINDING.json'))
         and binding['receipt']['path']==str(output.with_name(output.name+'.RECEIPT.json'))
         and binding['archive']['path']==str(output.with_name(output.name+'.original.zip')),
         'Fixed unit original paths and stage')
    br=external(binding['unit_binding'],1 << 20,check);cfg=dc.unit_config(br)
    need(cfg['stage']==kind and cfg['unit_id']==unit_id and cfg['column']==column and cfg['source_manifest_sha256']==source_sha,
         'This exact normal source, stage and development identity')
    rq=dc.normal_request(kind,binding['unit_binding']['path'],pin(br)['sha256'],unit_id,column)
    n=normal(binding['normal'],expected_job=binding['job_id'],expected_key=rq['idempotency_key'],expected_request=rq)
    stderr_classification=unit_stderr_profile(n['streams']['stderr'],kind)
    tr=external(binding['receipt'],1 << 20,check);t=parse(tr)
    need(parse(n['streams']['stdout'])==t and t['schema']=='ndu.encoder-unit.receipt.v1'
         and t['exit_code']==0 and t['passed'] is True and finite_elapsed(t['wall_seconds'],1380)
         and {k:t['artifact'][k] for k in ('path','bytes','sha256')}==binding['archive']
         and t['artifact']['complete_readback'] is True,'Actual completed normal and original bounded unit receipt')
    rows=archive_members(binding['archive'],output,96 << 20,'ndu.encoder-unit.files.v1',check)
    original=read(output/'BINDING.original.json',1 << 20,check=check)
    need(parse(original)==dc.science_binding(cfg),'Actual exact ep_entry input transformed only by the desktop contract')
    mf=read(output/'SOURCE_MANIFEST.original.json',2 << 20,check=check)
    before=read(output/'SOURCE_BEFORE.json',2 << 20,check=check)
    after=read(output/'SOURCE_AFTER.json',2 << 20,check=check)
    need(pin(mf)['sha256']==source_sha and before==after and parse(before)==parse(mf)['files'],
         'Actual whole science source before/after and archive')
    for name,wanted in parse(mf)['files'].items():
        need(rows['source/'+name]==wanted,'Full original source member in actual archive')
    result=parse(read(output/'RESULT.json',1 << 20,check=check))
    counts=(4,0,0,12,42,44) if kind=='forward' else (0,4,1,9,29,29)
    need(result['schema']=='ndu.encoder-unit.result.v1' and result['passed'] is True
         and result['source_manifest_sha256']==source_sha and result['stage']==kind
         and tuple(result[k] for k in ('foundation_forwards','projection_replays','shared_vjps',
             'named_boundary_calls','typed_captures','typed_frames'))==counts
         and result['target_reads']==result['model_updates']==0
         and result['whole_IEEE_gradient_claimed'] is False,'Actual original limited F/R call and target scope')
    typed=parse(read(output/'FULL_TYPED_READBACK.json',2 << 20,check=check))
    need(typed.get('passed') is True,'Original inherited full typed readback report')
    return {'schema':'ndu.desktop-projection.completed-unit-admission.v2','passed':True,
            'stderr_profile':stderr_classification,'stderr_original_removed_or_modified':False,
            'kind':kind,'unit_id':unit_id,'column':column,'source_manifest_sha256':source_sha,
            'normal_job':binding['job_id'],'original_normal_pins':n['originals'],
            'unit_binding':cfg,'full_archive_members':rows,'original_result':result,
            'original_complete_typed_report':typed,
            'model_or_gradient_recomputed_by_this_reader':False,
            'independent_typed_replay_claimed':False}
