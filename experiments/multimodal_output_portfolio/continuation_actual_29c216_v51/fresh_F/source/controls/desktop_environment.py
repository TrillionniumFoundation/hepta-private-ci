"""Current full shared-environment identity; no torch/numpy/model imports."""
import importlib.metadata
import os
from pathlib import Path
import platform
import stat
import sys
from desktop_io import canonical, external, need, parse, path, pin, read, token, whole
import desktop_contract as dc


def inventory(root, limits, check):
    root = path(root, True)
    rows, count, total = [], 0, 0
    stack = [(root, 0)]
    while stack:
        directory, depth = stack.pop()
        check(); need(depth <= 32, 'Finite environment directory depth')
        before = directory.stat()
        with os.scandir(directory) as stream:
            entries = []
            for entry in stream:
                check(); count += 1
                need(count <= limits['shared_file_count'], 'Complete directory-entry count bound')
                entries.append(entry)
        for entry in sorted(entries, key=lambda e:e.name):
            check(); p = directory / entry.name
            s = entry.stat(follow_symlinks=False)
            rel = p.relative_to(root).as_posix()
            if stat.S_ISLNK(s.st_mode):
                need(rel == 'venv/lib64' and os.readlink(p) == 'lib'
                     and p.resolve() == root/'venv/lib' and s.st_nlink == 1,
                     'Only the recorded internal venv directory alias')
                row = {'path':rel,'type':'internal-directory-link','link_text':'lib','target':'venv/lib'}
            elif stat.S_ISDIR(s.st_mode):
                row = {'path':rel,'type':'directory'}; stack.append((p,depth+1))
            else:
                need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1,
                     'Only regular complete environment payloads, no hidden file aliases')
                got = whole(p, cap=2 << 30, check=check); total += got['bytes']
                need(total <= limits['shared_tree_bytes'], 'Complete environment tree byte limit')
                row = {'path':rel,'type':'regular',**got}
            need(token(s) == token(p.lstat()), 'Stable environment entry')
            row.update(mode=stat.S_IMODE(s.st_mode),uid=s.st_uid,gid=s.st_gid,
                       dev=s.st_dev,inode=s.st_ino,mtime_ns=s.st_mtime_ns,ctime_ns=s.st_ctime_ns)
            rows.append(row)
        need(token(before) == token(directory.stat()), 'No concurrent directory namespace mutation')
    rows.sort(key=lambda r:r['path'])
    out={'schema':'ndu.desktop-projection.shared-inventory.v1','root':str(root),
         'files':rows,'directory_entries':count,'total_file_bytes':total,'full_bytes_read':True,
         'not_an_OS_readonly_mount_or_capacity_reservation':True}
    need(len(canonical(out)) <= limits['shared_inventory_bytes'], 'Complete inventory publication cap')
    return out


def assets(model, check, allow_missing=False):
    observed, missing = [], []
    root = path(dc.MODEL, True)
    for row in model['assets']:
        check(); p = root / row['name']
        if not p.exists():
            need(allow_missing and row['name'] in dc.MISSING_ALLOWED and not p.is_symlink(),
                 'Only five explicitly missing small public assets may be repaired')
            missing.append(row['name']); continue
        got = whole(p,{k:row[k] for k in ('bytes','sha256')},2 << 30,check)
        observed.append({'name':row['name'],**got})
    return {'root':str(root),'files':observed,'missing':missing,
            'whole_bytes_read':sum(x['bytes'] for x in observed)}


def actual_packages():
    rows={}
    for d in importlib.metadata.distributions():
        name=d.metadata.get('Name')
        if name:
            name=name.lower().replace('_','-').replace('.','-')
            need(name not in rows,'Unique complete package metadata')
            rows[name]=d.version
    return rows


def metadata_capture_words(value, depth=0, seen=None):
    """Exact plain-metadata restriction of fresh_tensor_words' sequence projection.

    Only list/tuple containers become tuples. Bytes, scalar types and floating
    bits are untouched; no JSON, exclusions, tensor evaluation or coercion.
    This occurs before BOTH direct-capture and Calls.keep F/R pathways.
    """
    need(depth<=256,'Bounded acyclic plain environment metadata')
    if value is None or type(value) in (bool,int,float,str,bytes):return value
    need(type(value) in (list,tuple,dict),'Only the declared plain metadata domain')
    if seen is None:seen=set()
    key=id(value);need(key not in seen,'No cyclic environment metadata');seen.add(key)
    try:
        if type(value) in (list,tuple):
            return tuple(metadata_capture_words(x,depth+1,seen) for x in value)
        need(all(type(k) is str for k in value),'Original string metadata keys')
        return {k:metadata_capture_words(v,depth+1,seen) for k,v in value.items()}
    finally:seen.remove(key)


def current_record(root, context_raw, check):
    """Recheck current bytes each F/R use, return deterministic evidence at this point."""
    import desktop_admission as admission
    ctx=parse(context_raw)
    need(type(ctx) is dict and set(ctx)=={'schema','unit_binding','normal_request','preparation','preflight'}
         and ctx['schema']=='ndu.desktop-projection.environment-context.v1',
         'Separate desktop context, with no provider/task attestation')
    binding_raw=external(ctx['unit_binding'],1 << 20,check)
    binding=dc.unit_config(binding_raw)
    need(canonical(binding['preparation'])==canonical(ctx['preparation']), 'Exact preparation selected by this unit')
    expected,request_raw=dc.request_input(binding,binding_raw,ctx['unit_binding']['path'],binding['stage'],check)
    need(pin(request_raw)=={k:ctx['normal_request'][k] for k in ('bytes','sha256')}
         and ctx['normal_request']['path']==binding['normal_request_path'], 'Original current normal request')
    preflight_raw=external(ctx['preflight'],2 << 20,check)
    preflight=parse(preflight_raw)
    need(ctx['preflight']['path']==str(Path.cwd()/(binding['stage']+'.DESKTOP_ADMISSION.json'))
         and preflight['schema']=='ndu.desktop-projection.preflight.v1' and preflight['passed'] is True
         and preflight['unit_binding']==ctx['unit_binding'] and preflight['normal_request']==pin(request_raw)
         and preflight['source_manifest_sha256']==binding['source_manifest_sha256'],
         'Actual desktop entry admission before any model or replay invocation')
    c,cr=dc.contract(root,check)
    admitted=admission.preparation(ctx['preparation'],binding['source_manifest_sha256'],check,full_archive=False)
    report=parse(admitted['report_original']); inv_raw=admitted['inventory_original']
    actual=inventory(dc.SHARED,c['limits'],check)
    need(binding['stage']=='forward', 'This distinct source admits only one fresh F per declared row')
    # Keep ep_environment and all 19 reference algorithms byte-identical. The
    # new whole source manifest authorizes this one explicit metadata bridge.
    manifest=parse(read(Path(root)/'SOURCE_MANIFEST.json',2 << 20,check=check))
    transition_path=Path(root)/'controls/desktop_transition.py'
    read(transition_path,1 << 20,expected=manifest['files']['controls/desktop_transition.py'],check=check)
    loaded=sys.modules.get('desktop_transition')
    need(loaded is None or Path(loaded.__file__).resolve()==transition_path,
         'The exact declared transition module, not a replaced control namespace')
    from desktop_transition import admit_current
    transition=admit_current(root,inv_raw,actual,dc.SHARED,check)
    model=assets(c['model'],check)
    need(not model['missing'] and model['files']==report['details']['model_assets']['files'],
         'All15 current shared original model files')
    need(sys.executable==dc.PYTHON and str(Path(sys.executable).resolve())==dc.PYTHON
         and sys.prefix==str(dc.SHARED/'venv') and platform.python_version()=='3.12.3'
         and platform.system()=='Linux' and platform.machine()=='x86_64' and sys.byteorder=='little'
         and len(os.sched_getaffinity(0))==1, 'Actual separately prepared desktop Python execution')
    binary=whole(dc.PYTHON,report['details']['environment']['python_executable_whole'],64 << 20,check)
    packages=actual_packages()
    need(packages==c['packages']==report['details']['environment']['packages'], 'Actual exact39 distributions')
    site=dc.SHARED/'venv/lib/python3.12/site-packages'
    sources={name:whole(site/'transformers'/name,wanted,1 << 20,check)
             for name,wanted in c['transformers_sources'].items()}
    need(sources==report['details']['environment']['transformers_sources'], 'All11 current implementation sources')
    record={'desktop_contract_original':cr,'desktop_context_original':context_raw,
            'desktop_unit_binding_original':binding_raw,'desktop_normal_request_original':request_raw,
            'desktop_preflight_original':preflight_raw,
            'preparation_report_original':admitted['report_original'],
            'preparation_inventory_original':inv_raw,'preparation_receipt_original':admitted['receipt_original'],
            'exact_cache_transition':transition,
            'fresh_forward_execution_source':binding['source_manifest_sha256'],
            'preparation_normal_originals':admitted['normal_originals'],
            'complete_preparation_normal_admitted':True,'actual_binary':binary,
            'actual_packages':packages,'actual_sources':sources,'model_assets':model,
            'current_whole_environment_bytes_read':actual['total_file_bytes'],
            'current_whole_asset_bytes_read':model['whole_bytes_read'],
            'same_historical_binary_claimed':False,'provider_attestation_claimed':False,
            'preparation_source_manifest_sha256':admitted['preparation_source_manifest_sha256'],
            'execution_source_manifest_sha256':binding['source_manifest_sha256'],
            'metadata_representation':'fresh_tensor_words plain-sequence projection before capture; bytes/scalars unchanged'}
    return metadata_capture_words(record)
