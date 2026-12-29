"""Build a complete immutable-file binding from root-selected saved directories.

No tool calls. It writes MISSING rather than inventing absent returns. Recovered
semantic request text is labelled explicitly and is never called original wire.
"""
from pathlib import Path
import argparse
import os
import sys
from q13_io import json_bytes, parse, pin, read, require, same, service, write_new
from q13_capture_plan import STAGES, KINDS
from q13_metadata import ZIP_PIN, RECEIPT_PIN, COMPACT_PIN

def file_pin(path):
    path = Path(path).resolve(strict=True); raw = read(path)
    return {'path': str(path), **pin(raw)}

def choose(paths, terminal=False):
    rows = []
    for path in paths:
        if not path.is_file(): continue
        raw = read(path); obj = service(raw)
        if terminal and obj.get('status') != 'completed': continue
        rows.append((path, obj))
    require(bool(rows), 'missing saved file among ' + ', '.join(str(x) for x in paths))
    require(all(same(obj, rows[0][1]) for _,obj in rows), 'conflicting saved histories need an explicit directory')
    return rows[0][0]

def normal_files(directory, stage):
    status = choose([directory/(stage+'.NORMAL_STATUS.original.json')])
    logs = sorted(directory.glob(stage+'.NORMAL_LOGS*.original.json'))
    require(0 < len(logs) <= 256, 'missing complete original normal logs for '+stage)
    return {'status': file_pin(status), 'pages': [file_pin(path) for path in logs]}

def service_files(directory, stage):
    primary = directory/(stage+'.REQUEST.json')
    recovered = directory/(stage+'.REQUEST.recovered-semantic.json')
    request = primary if primary.is_file() else recovered
    require(request.is_file(), 'missing actual saved request '+stage)
    initial = directory/(stage+'.INITIAL.original.json')
    declaration = directory/(stage+'.CUSTODY_MODE.json')
    if declaration.is_file():
        require(stage == 'WORKLOAD_ARTIFACT' and request == primary and not initial.exists(),
                'explicit terminal-only mode is limited to workload upload with missing initial')
        require(not list(directory.glob(stage+'.POLL_*.original.json')),
                'terminal-only directory cannot silently discard saved poll history')
        terminal = choose([directory/(stage+'.COMPLETED.original.json')], terminal=True)
        value = parse(read(declaration)); request_pin = file_pin(request); terminal_pin = file_pin(terminal)
        require(value.get('schema') == 'q13.workload-upload-custody.terminal-only.v1' and
                value.get('stage') == stage and value.get('custody_kind') == 'terminal_only_original' and
                value.get('initial_lost') is True and value.get('initial_reconstructed') is False and
                value.get('scientific_execution') is False and
                same(value.get('request'), request_pin) and same(value.get('completed'), terminal_pin),
                'explicit retained request/completed declaration')
        return {'request': request_pin, 'initial': None, 'polls': [], 'completed': terminal_pin,
                'custody_kind': 'terminal_only_original', 'custody_declaration': file_pin(declaration),
                'request_retention_kind': 'saved_original_argument'}
    require(initial.is_file(), 'missing original initial '+stage)
    polls = sorted(directory.glob(stage+'.POLL_*.original.json'))
    terminal = choose([directory/(stage+'.COMPLETED.original.json'),
                       directory/(stage+'.LAST_CACHED.original.json'),
                       directory/(stage+'.RECOVERY_OBSERVATION.original.json')]+polls, terminal=True)
    init = service(read(initial))
    if init.get('status') == 'completed': polls=[]
    elif terminal not in polls: polls.append(terminal)
    out = {'request': file_pin(request), 'initial': file_pin(initial),
           'polls': [file_pin(path) for path in polls], 'completed': file_pin(terminal),
           'request_retention_kind': 'saved_original_argument' if request==primary else 'recovered_semantic_argument'}
    if stage in ('NATIVE_PROOF','EVALUATE'): out['normal']=normal_files(directory,stage)
    return out

def artifact_files(directory):
    declaration = directory/'TRANSPORT_MODE.json'
    if declaration.is_file():
        value = parse(read(declaration))
        require(value.get('source_kind') == 'git_complete_original' and
                value.get('historical_page_custody_reaudited') is False,
                'explicit complete-original mode, not a missing-pages fallback')
        complete = value['complete']; git = value['git_original']
        require(file_pin(complete['path']) == complete and file_pin(git['file']['path']) == git['file'],
                'actual complete/Git source files exactly pinned')
        return {'source_kind': 'git_complete_original', 'complete': complete, 'git_original': git,
                'historical_page_custody_reaudited': False,
                'transport_declaration': file_pin(declaration)}
    requests = sorted(directory.glob('PAGE_*.REQUEST.json'))
    require(0 < len(requests) <= 128, 'missing bounded original pages at '+str(directory))
    pages=[]
    for index,path in enumerate(requests):
        stem='PAGE_%03d'%index
        require(path.name==stem+'.REQUEST.json', 'missing page number')
        initial=directory/(stem+'.RESPONSE.original.json')
        polls=sorted(directory.glob(stem+'.POLL_*.original.json'))
        require(initial.is_file(), 'missing original page response')
        terminal=choose([initial]+polls,terminal=True)
        if service(read(initial)).get('status')=='completed': require(not polls,'unexpected polls after completed page')
        pages.append({'request':file_pin(path),'initial':file_pin(initial),
                      'polls':[file_pin(x) for x in polls],'completed':file_pin(terminal)})
    complete=directory/'COMPLETE_ARTIFACT.original.json'
    return {'source_kind':'paged_originals','pages':pages,
            'complete':file_pin(complete) if complete.is_file() else None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--services',action='append',default=[])
    p.add_argument('--artifacts',action='append',default=[])
    p.add_argument('--batch-dir',action='append',default=[])
    p.add_argument('--metadata-archive',required=True);p.add_argument('--metadata-receipt',required=True)
    p.add_argument('--metadata-kind', choices=('original_full','verified_compact_recovery_v1'),
                   default='original_full')
    p.add_argument('--history',action='append',default=[])
    p.add_argument('--reader-source-sha',required=True);p.add_argument('--output',required=True)
    a=p.parse_args(); require(len(a.services)<=8 and len(a.artifacts)<=8 and len(a.history)<=128,'bounded discovery roots')
    output=Path(a.output);require(output.is_absolute(),'absolute fresh output');output.mkdir(exist_ok=False)
    fd=os.open(output.parent,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
    try:os.fsync(fd)
    finally:os.close(fd)
    selected={}
    for value in a.batch_dir:
        number,path=value.split('=',1);b=int(number);require(0<=b<24 and b not in selected,'unique explicit batch')
        selected[b]=Path(path).resolve(strict=True)
    missing=[];batches=[]
    for b in range(24):
        try:
            if b in selected: directory=selected[b]
            else:
                choices=list(dict.fromkeys(Path(x).resolve(strict=True)/('batch_%02d'%b) for x in a.services
                                           if (Path(x)/('batch_%02d'%b)).is_dir()))
                require(len(choices)==1,'missing/ambiguous service directory');directory=choices[0]
            choices=list(dict.fromkeys(Path(x).resolve(strict=True)/('batch_%02d'%b) for x in a.artifacts
                                       if (Path(x)/('batch_%02d'%b)).is_dir()))
            require(len(choices)==1,'missing/ambiguous artifact directory'); artifact_root=choices[0]
            row={'batch':b,'stages':{s:service_files(directory,s) for s in STAGES},
                 'artifacts':{kind:artifact_files(artifact_root/kind) for kind in KINDS}}
            write_new(output/('batch_%02d.BINDING.json'%b),json_bytes(row));batches.append(row)
        except (ValueError,FileNotFoundError,KeyError,TypeError) as exc:
            missing.append({'batch':b,'type':type(exc).__name__,'error':str(exc)})
    meta={'container_kind':a.metadata_kind}
    zip_pin=COMPACT_PIN if a.metadata_kind=='verified_compact_recovery_v1' else ZIP_PIN
    for key,path,wanted in [('archive',a.metadata_archive,zip_pin),('receipt',a.metadata_receipt,RECEIPT_PIN)]:
        try:
            actual=file_pin(path);require({k:actual[k] for k in wanted}==wanted,'fixed original metadata '+key);meta[key]=actual
        except (ValueError,FileNotFoundError) as exc:missing.append({'metadata':key,'error':str(exc)})
    history=[file_pin(path) for path in a.history]
    binding={'schema':'q13.complete-official.saved-binding.recovery-v3r1',
             'authorized_saved_data_readback':False,'new_service_native_model_execution_authorized':False,
             'source_manifest_sha256':a.reader_source_sha,'metadata':meta,'batches':batches,'history':history,
             'missing':missing,'all_inputs_located':not missing and len(batches)==24,
             'legacy_requests_may_be_recovered_semantic':True,
             'no_claim_recovered_text_equals_lost_original_wire_bytes':True}
    write_new(output/'ROOT_BINDING.template.json',json_bytes(binding))
    print(json_bytes({'state':'binding_only','complete_batches':len(batches),'missing':missing,
                      'actual_admission':False}).decode(),end='')
    return 0

if __name__=='__main__':sys.exit(main())
