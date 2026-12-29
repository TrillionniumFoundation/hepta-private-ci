"""Author metadata only: immutable source identities and AST/compile; no imports of candidates."""
from pathlib import Path
import ast,base64,hashlib,io,json,os,zipfile

ROOT=Path(__file__).resolve().parents[1]
OUTPUTS={'SOURCE_MANIFEST.json','SOURCE_ORIGINALS.zip','SOURCE_PACKET.json','HANDOFF.json'}

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode('ascii')
def write(path,raw):
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if path.read_bytes()!=raw:raise OSError('Full source metadata readback')
    return pin(raw)

def main():
    if any((ROOT/name).exists() for name in OUTPUTS):raise FileExistsError('Already frozen; preserve this version')
    read_list=json.loads((ROOT/'metadata/DEPENDENCY_SOURCE_READS.json').read_bytes())
    inherited=[]
    for item in read_list['files']:
        raw=(ROOT/item['destination']).read_bytes()
        if pin(raw)!={k:item[k] for k in ('bytes','sha256')}:raise ValueError('Original inherited bytes changed')
        inherited.append({'name':item['destination'],**pin(raw)})
    pair_raw=(ROOT/'dependencies/paired/SOURCE_MANIFEST.json').read_bytes()
    if pin(pair_raw)['sha256']!='aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe':
        raise ValueError('Exact paired V2 source')
    pair=json.loads(pair_raw)
    for name,expected in pair['files'].items():
        if pin((ROOT/'dependencies/paired'/name).read_bytes())!=expected:raise ValueError('Exact paired payload')
    h2=json.loads((ROOT/'metadata/H2_EXACT_INHERITANCE.json').read_bytes())
    h2raw=(ROOT/'provenance/H2_SOURCE_MANIFEST.original.json').read_bytes()
    if pin(h2raw)!=h2['source_manifest']:raise ValueError('Original H2 source manifest')
    h2files=json.loads(h2raw)['files']
    for item in h2['files']:
        original='source/'+Path(item['name']).name
        if pin((ROOT/item['name']).read_bytes())!={k:item[k] for k in ('bytes','sha256')} or h2files[original]!={k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('Six exact source-bound H2 modules')
    syntax=[]
    for path in sorted(ROOT.rglob('*.py')):
        if path.is_symlink():raise ValueError('No hidden source symlink')
        raw=path.read_bytes();name=path.relative_to(ROOT).as_posix()
        tree=ast.parse(raw,filename=name);compile(tree,name,'exec',dont_inherit=True)
        syntax.append({'name':name,**pin(raw),'lines':len(raw.splitlines()),'AST_compile_only':True})
    resources=json.loads((ROOT/'metadata/RESOURCE_CONTRACT.json').read_bytes())
    expected={'address_space_bytes':3<<30,'complete_evidence_bytes':256<<20,'archive_bytes':288<<20,
        'typed_evidence_subcap':240<<20,'unique_raw_blob_bytes':232<<20,
        'control_metadata_subcap':16<<20,'free_disk_before_entry':1<<30}
    if any(resources[k]!=v for k,v in expected.items()):raise ValueError('Declared source resource metadata')
    # Constant inspection only; no evaluation/import of source functions.
    constants={}
    def literal(node):
        if isinstance(node,ast.Constant):return node.value
        if isinstance(node,(ast.Tuple,ast.List)):return [literal(x) for x in node.elts]
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.LShift):return literal(node.left)<<literal(node.right)
        raise ValueError('Not a needed literal source constant')
    for node in ast.parse((ROOT/'source/gain_contract.py').read_bytes()).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            try:constants[node.targets[0].id]=literal(node.value)
            except ValueError:pass
    for name,key in [('ADDRESS_SPACE','address_space_bytes'),('EVIDENCE_CAP','typed_evidence_subcap'),
        ('RAW_CAP','unique_raw_blob_bytes'),('ARCHIVE_CAP','archive_bytes'),('FREE_DISK','free_disk_before_entry')]:
        if constants[name]!=resources[key]:raise ValueError('Literal source/template resource mismatch')
    for name in ('ROOT_RUN_BINDING.template.json',):
        if json.loads((ROOT/'templates'/name).read_bytes())['resource_limits']!=resources:
            raise ValueError('Run binding resource projection')
    report={'schema':'ndu.joint-raw-gain.author-static.v1','passed':True,
        'inherited_members':inherited,'paired_payload_members':len(pair['files']),
        'h2_exact_modules':h2['files'],'AST_compile_only':syntax,'python_files':len(syntax),
        'resource_metadata_checked':resources,'candidate_imports':0,'candidate_function_calls':0,
        'new_target_body_reads':0,'numerical_qualification_runs':0,
        'scope':'Source bytes, AST, compile-only and source metadata; not candidate acceptance'}
    write(ROOT/'metadata/AST_COMPILE_ONLY_02.json',encode(report))
    contents={}
    for path in sorted(ROOT.rglob('*')):
        if path.is_symlink():raise ValueError('Source payload must contain exact files, not symlinks')
        if not path.is_file():continue
        name=path.relative_to(ROOT).as_posix()
        if name in OUTPUTS:continue
        if '__pycache__' in path.parts or path.suffix=='.pyc':raise ValueError('No generated import artifacts')
        contents[name]=path.read_bytes()
    if len(contents)>511 or sum(map(len,contents.values()))>15<<20:raise ValueError('Fixed complete source cap')
    manifest={'schema':'ndu.joint-raw-gain.source-manifest.v1','profile':'ndu.mm4.joint-raw-gain.flow-qualification.v1',
        'status':'SOURCE_ONLY_NOT_EXECUTED','files':{name:pin(raw) for name,raw in contents.items()},
        'candidate_imports':0,'candidate_function_calls':0,'new_targets':0,
        'immutable_old_scientific_sources':True,'source_member_count':len(contents)}
    mraw=encode(manifest);mpin=write(ROOT/'SOURCE_MANIFEST.json',mraw)
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in {**contents,'SOURCE_MANIFEST.json':mraw}.items():
            info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    zraw=archive.getvalue();zpin=write(ROOT/'SOURCE_ORIGINALS.zip',zraw)
    with zipfile.ZipFile(io.BytesIO(zraw)) as z:
        if z.namelist()!=list(contents)+['SOURCE_MANIFEST.json']:raise ValueError('Complete archive order')
        for name in z.namelist():
            if z.read(name)!=(mraw if name=='SOURCE_MANIFEST.json' else contents[name]):raise ValueError('Full source ZIP bytes/EOF/CRC')
    packet={'schema':'ndu.joint-raw-gain.source-packet.v1','manifest':mpin,'files':[
        {'name':name,**pin(raw),'base64':base64.b64encode(raw).decode('ascii')}
        for name,raw in {**contents,'SOURCE_MANIFEST.json':mraw}.items()]}
    ppin=write(ROOT/'SOURCE_PACKET.json',encode(packet))
    handoff={'schema':'ndu.joint-raw-gain.source-handoff.v1','status':'SOURCE_ONLY_NOT_EXECUTED',
        'source_manifest':mpin,'source_originals_zip':zpin,'source_packet':ppin,
        'payload_members':len(contents),'archive_members':len(contents)+1,'python_files':len(syntax),
        'new_source_lines':{x['name']:x['lines'] for x in syntax if not x['name'].startswith('dependencies/')},
        'inherited_files':len(inherited),'candidate_calls':0,'new_target_reads':0,
        'qualification':{'N2_forwards':10,'row_forwards':20,'candidate_blocks':80,'warmup_candidates':10,
            'warmup_ticks':32,'row_VJPs':2,'candidate_VJPs':8,'readout_VJPs':2,'fixed_FD_groups':4},
        'resource_limits':resources,'entry':'source/run_once.py','readback':'source/verify_saved.py',
        'source_installation':'executor/prepare_install.py','readonly_preflight':'executor/preflight.py',
        'science_launch_and_adoption':'root-only; actual source publication, host/input preflight and explicit one-run binding required',
        'retention':'Complete typed originals with explicitly validated lossless stencil references; no total80-return graph',
        'limits':'Real-expression local raw-flow derivative only; no hard quality/NDU/training/generation-clock claim'}
    hpin=write(ROOT/'HANDOFF.json',encode(handoff))
    print(json.dumps({'handoff':hpin,'manifest':mpin,'archive':zpin,'packet':ppin,
        'payload_members':len(contents),'python_files':len(syntax),'candidate_calls':0},sort_keys=True))

if __name__=='__main__':main()
