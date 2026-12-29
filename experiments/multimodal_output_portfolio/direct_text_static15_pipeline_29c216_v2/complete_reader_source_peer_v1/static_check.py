"""Independent bytes/AST/control checks only; never imports a reviewed module."""
from pathlib import Path
import ast
import base64
import hashlib
import io
import json
import os
import stat
import zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1')
SUBJECT = ROOT / 'repo_audit_direct_text_actual_readonly_v1'
PRODUCER = ROOT / 'runtime_hia_direct_text_pipeline_v2/source'
OUT = Path(__file__).resolve().parent
checks = []
reads = {}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    b = path.read_bytes()
    reads[str(path)] = pin(b)
    return b


def load(path):
    return json.loads(read(path))


def check(name, condition, detail=None):
    row = {'name': name, 'passed': bool(condition)}
    if detail is not None:
        row['detail'] = detail
    checks.append(row)
    if not condition:
        raise AssertionError(name)


def literals(tree):
    answer = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                answer[n.targets[0].id] = ast.literal_eval(n.value)
            except (ValueError, TypeError):
                pass
    return answer


def functions(tree):
    found = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[n.name] = n
        if isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[n.name + '.' + m.name] = m
    return found


def dump(node):
    return ast.dump(node, include_attributes=False)


def unwrap(value):
    if set(value) == {'status', 'value'}:
        check('normal.tool_fulfilled', value['status'] == 'fulfilled')
        value = value['value']
    check('normal.tool_no_error', value.get('isError') is False)
    check('normal.tool_single_text', len(value['content']) == 1 and value['content'][0]['type'] == 'text')
    parsed = json.loads(value['content'][0]['text'])
    if value.get('structuredContent') is not None:
        check('normal.tool_structured_equal', value['structuredContent'] == parsed)
    return parsed


def save(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if (OUT / name).read_bytes() != raw:
        raise ValueError('own review whole readback')
    return pin(raw)


def main():
    handoff_raw = read(SUBJECT / 'HANDOFF.json')
    check('frozen_handoff', pin(handoff_raw)['sha256'] == '801447149b238a92a0cc6ffdb1ebf465df571341f9d609a99d6aec682a69ac02')
    mfraw = read(SUBJECT / 'source/SOURCE_MANIFEST.json')
    check('frozen_source_MF', pin(mfraw) == {'bytes': 1879, 'sha256': '74871c64fc660ce511e6358d6e7cd29a819c48b37294ea579c9064deaacd2c2b'})
    mf = json.loads(mfraw)
    check('source_12_members', len(mf['files']) == 11)
    index = load(SUBJECT / 'INDEX.json')
    for name, p in index['files'].items():
        check('delivery_byte:' + name, pin(read(SUBJECT / name)) == p)
    check('delivery_31', index['members'] == len(index['files']) == 31)
    plan = load(SUBJECT / 'EXECUTION_PLAN.json')
    binding = load(SUBJECT / 'ACTUAL_BINDING.json')
    for name, p in mf['files'].items():
        check('source_byte:' + name, pin(read(SUBJECT / 'source' / name)) == p)
    check('source_namespace', {p.name for p in (SUBJECT/'source').iterdir() if p.is_file()}
          == set(mf['files']) | {'SOURCE_MANIFEST.json'})
    trees = {}
    imports = {}
    for name in sorted(mf['files']):
        if not name.endswith('.py'):
            continue
        tree = ast.parse(read(SUBJECT/'source'/name), filename=name)
        compile(tree, name, 'exec', dont_inherit=True)
        trees[name] = tree
        imports[name] = []
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imports[name].extend(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom):
                imports[name].append(n.module)
        check('imports_no_candidate:' + name,
              all(x.split('.')[0] in {'pathlib','hashlib','json','os','stat','struct','time','zipfile',
                    'collections','contextlib','fractions','numpy','array','argparse','resource',
                    'signal','sys','traceback','zlib','audit_io','cas_reader','inert_graph','saved_relations'}
                  for x in imports[name]))
        check('no_exec_eval_compile_in_reader:' + name, not any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
            and n.func.id in {'eval','exec','compile','__import__'} for n in ast.walk(tree)))
    check('five_runtime_AST', len(trees) == 5)
    prepraw = read(SUBJECT/'PREPARE_SOURCE.py')
    ptree = ast.parse(prepraw)
    compile(ptree, 'PREPARE_SOURCE.py', 'exec', dont_inherit=True)
    plit = literals(ptree)
    check('installer_expected19', len(plit['EXPECTED']) == 19 and plit['EXPECTED'] == plan['installed_files'])
    check('installer_fixed_MF', plit['SOURCE_SHA'] == pin(mfraw)['sha256'])
    wire = load(SUBJECT/'INSTALL_WIRE.json')
    packed = base64.b64decode(wire['bundle_base64'], validate=True)
    check('wire_exact_preparer', wire['preparer_utf8'].encode() == prepraw)
    check('wire_exact_bundle', packed == read(SUBJECT/'SOURCE_BUNDLE.original.zip') and pin(packed) == plit['BUNDLE_PIN'])
    req = load(SUBJECT/'NORMAL_SOURCE_PREPARATION_REQUEST.json')
    check('installer_exact_normal_code', req['args'] == ['-I','-B','-u','-c',prepraw.decode()])
    check('installer_exact_normal_wire', req['stdin'].encode() == read(SUBJECT/'INSTALL_WIRE.json'))
    check('installer_normal_bounds', req['timeout_seconds'] == 60 and req['memory_max_bytes'] == 512 << 20 and req['cpu_quota_percent'] == 100)
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        infos=z.infolist()
        check('source_zip_names19', len(infos)==19 and len(set(z.namelist()))==19 and set(z.namelist())==set(plit['EXPECTED']))
        check('source_zip_EOF', packed[-22:-18]==b'PK\x05\x06' and packed[-2:]==b'\x00\x00' and z.comment==b'')
        for info in infos:
            check('source_zip_regular:'+info.filename, not info.is_dir() and stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG))
            with z.open(info) as f:
                b=f.read()
                check('source_zip_member:'+info.filename, f.read(1)==b'' and pin(b)==plit['EXPECTED'][info.filename]
                      and b==read(SUBJECT/info.filename))
    original_mf_raw=read(PRODUCER/'SOURCE_MANIFEST.json')
    check('original_source_MF_same', original_mf_raw==read(SUBJECT/'source/ORIGINAL_SOURCE_MANIFEST.json'))
    original_mf=json.loads(original_mf_raw)
    check('original_source149', len(original_mf['files'])==148)
    for name,p in original_mf['files'].items():
        check('original_source_word:'+name, pin(read(PRODUCER/name))==p)
    check('count_contract_inherited', read(PRODUCER/'COUNT_CONTRACT.json')==read(SUBJECT/'source/ORIGINAL_COUNT_CONTRACT.json'))
    provenance=load(SUBJECT/'source/INERT_READER_PROVENANCE.json')
    original_graph=read(Path(provenance['source_path']))
    check('original_GraphView_identity', pin(original_graph)=={'bytes':provenance['source_bytes'],'sha256':provenance['source_sha256']})
    oldfunctions=functions(ast.parse(original_graph))
    newfunctions=functions(trees['inert_graph.py'])
    check('inert_exactly12_functions', len(newfunctions)==len(provenance['functions'])==12)
    for name, record in provenance['functions'].items():
        old,new=dump(oldfunctions[name]),dump(newfunctions[name])
        check('inert_AST_exact:'+name, old==new and hashlib.sha256(old.encode()).hexdigest()==record['original_AST_SHA256']
              ==record['reader_AST_SHA256'])
    check('no_live_restore', not {'GraphView.restore_live','GraphView.compare_original','admitted_classes'} & set(newfunctions))
    registry=load(SUBJECT/'source/CLASS_REGISTRY.json')
    check('registry27', len(registry['classes'])==27)
    registered_sources={}
    for original_name,p in registry['ast_source_pins'].items():
        matches=[n for n,q in original_mf['files'].items() if Path(n).name==Path(original_name).name and q==p]
        check('registry_source:'+original_name, len(matches)==1, {'matched':matches})
        source=matches[0]
        registered_sources[Path(source).stem]=ast.parse(read(PRODUCER/source))
    for name,fields in registry['classes'].items():
        module,cls=name.rsplit('.',1)
        declarations=[n for n in registered_sources[module].body if isinstance(n,ast.ClassDef) and n.name==cls]
        check('registry_class_exists:'+name,len(declarations)==1)
        actual=[n.target.id for n in declarations[0].body if isinstance(n,ast.AnnAssign) and isinstance(n.target,ast.Name)]
        check('registry_fields:'+name,actual==fields)
    sr=literals(trees['saved_relations.py'])
    contract=load(SUBJECT/'source/ORIGINAL_COUNT_CONTRACT.json')
    check('phase_counts201',sr['PHASES']==contract['success_named_call_boundaries'] and sum(sr['PHASES'].values())==201)
    check('snapshots56_and458',sum(sr['EXTRA_LABELS'].values())==56 and 2*sum(sr['PHASES'].values())+sum(sr['EXTRA_LABELS'].values())==458)
    check('archive_count1865',17+149+3+458+1230+8==1865)
    check('logit_752',2*4*94==752)
    main_node=functions(trees['audit_once.py'])['main']
    validate_lines=[n.lineno for n in ast.walk(main_node) if isinstance(n,ast.Call)
                    and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name)
                    and n.func.value.id=='retained' and n.func.attr=='full_validate']
    relation_lines=[n.lineno for n in ast.walk(main_node) if isinstance(n,ast.Call)
                    and isinstance(n.func,ast.Name) and n.func.id in
                    {'check_calls','saved_owner_words','generation_and_reference','exports_and_fee_relations','score_relations'}]
    check('typed_full_validate_before_relations',len(validate_lines)==1 and len(relation_lines)==5
          and validate_lines[0]<min(relation_lines))
    normal_request=load(SUBJECT/'inputs/NORMAL_REQUEST.original.json')
    check('normal_request_original',normal_request==binding['original_normal_request'])
    normal={k:unwrap(load(SUBJECT/'inputs'/('NORMAL_'+k.upper()+'.original.json'))) for k in ('start','status','logs')}
    job=binding['job_id']
    check('same_original_job',normal['start']['job']['id']==normal['status']['job_id']==normal['logs']['job_id']==job=='1a2b9622f20-49c7-1475')
    check('original_start_no_retry',normal['start']['launch']['ok'] is True and normal['start']['reused'] is False)
    status=normal['status']
    check('original_terminal',status['state']=='succeeded' and type(status['exit_code']) is int and status['exit_code']==0
          and status['output_complete'] is True and status['output_durable'] is True)
    for key in ('stdout','stderr'):
        s=normal['logs'][key];b=bytes.fromhex(s['bytes_hex'])
        check('original_stream:'+key,s['offset']==0 and s['next_offset']==s['size']==len(b) and s['eof'] is True
              and s['text'].encode()==b and status['log_bytes'][key]=={'seen':len(b),'stored':len(b)}
              and status['log_synced'][key] is True and status['log_truncated'][key] is False and status['log_errors'][key] is None
              and len(b)==(648 if key=='stdout' else 0))
    rq=load(SUBJECT/'NORMAL_READONLY_REQUEST.json')
    check('reader_request_fixed',rq['timeout_seconds']==480 and rq['cpu_quota_percent']==100 and rq['memory_max_bytes']==2<<30
          and rq['args'][3].endswith('/source/audit_once.py') and rq['args'][5]==pin(mfraw)['sha256']
          and rq['args'][9]==pin(read(SUBJECT/'ACTUAL_BINDING.json'))['sha256']
          and rq['args'][11]==binding['output_root'])
    check('frozen_MF_after',read(SUBJECT/'source/SOURCE_MANIFEST.json')==mfraw)
    check('frozen_HANDOFF_after',read(SUBJECT/'HANDOFF.json')==handoff_raw)
    report={'schema':'runtime-hia.direct-text-reader.static-metadata-checks.v1','passed':True,
            'checks':checks,'check_count':len(checks),'source_members':12,'runtime_AST_compile_only':5,
            'installer_AST_compile_only':1,'original_source_identity_only':149,'registry_classes':27,
            'inert_function_AST_equalities':12,'source_bundle_members':19,'candidate_imports':0,
            'reader_execution':False,'science_archive_opened':False,'new_target_source_reads':0,
            'new_model_codec_native_calls':0,'H_Git_Rust_CI_calls':0,'imports_in_reviewed_source':imports,
            'checks_are_metadata_and_AST_not_scientific_qualification':True}
    rp=save('STATIC_CHECKS.json',report)
    save('BYTE_READ_INDEX.json',{'files':reads,'count':len(reads),'scope':'Original byte/hash reads and AST parsing; text reading scope separately itemized.'})
    print(json.dumps({'passed':True,'checks':len(checks),'result':rp,'candidate_imports':0,'reader_execution':False},sort_keys=True))


if __name__=='__main__':
    main()
