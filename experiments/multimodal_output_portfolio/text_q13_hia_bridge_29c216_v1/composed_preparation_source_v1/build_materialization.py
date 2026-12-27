"""Source and original-control transport only. No candidate imports or calls."""
from pathlib import Path
import ast, base64, copy, difflib, gzip, hashlib, io, json, os, zipfile

BASE=Path('/workspace/scratch/29c21622cfa1')
SOURCE=BASE/'ndu_text_q13_hia_composed_v1'
OUT=Path(__file__).resolve().parent
PARENT=BASE/'runtime_hia_absorbing_poisson_finite_horizon_v1/metadata/PREPARE_SOURCE.py'
REMOTE='/home/qian-qi/work/ndu-text-q13-composed-29c21622-v1'
MF_SHA='2d8856f6d9a9563472b7c3d470df23921328fbae1a994d483bd8556030ea8a6f'

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)+'\n').encode()
def put(name,b):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(p.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    assert p.read_bytes()==b
    return pin(b)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)

def main():
    rawmf=(SOURCE/'SOURCE_MANIFEST.json').read_bytes();mf=json.loads(rawmf)
    assert pin(rawmf)['sha256']==MF_SHA and mf['member_count']==len(mf['members'])==22
    files={}
    for row in mf['members']:
        n=row['path'];b=(SOURCE/n).read_bytes()
        assert n not in files and pin(b)=={k:row[k] for k in ('bytes','sha256')}
        files[n]=b
    files['SOURCE_MANIFEST.json']=rawmf
    packed=(SOURCE/'SOURCE_ONLY.zip').read_bytes();ix=json.loads((SOURCE/'PACKAGE_INDEX.json').read_bytes())
    assert pin(packed)=={k:ix['archive'][k] for k in ('bytes','sha256')}
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        assert len(z.infolist())==len(set(z.namelist()))==24
        assert set(z.namelist())==set(files)|{'HANDOFF.json'}
        for n in z.namelist():assert z.read(n)==(SOURCE/n).read_bytes()
    template=json.loads(files['contracts/EXTRACTION_BINDING.template.json'])
    binding=copy.deepcopy(template);fixed=binding['fixed_input'];sidecars={};mappings=[]
    binding['authorized_saved_metadata_extraction']=True;binding['source_manifest_sha256']=MF_SHA
    assert binding['new_hia_or_model_execution_authorized'] is False
    for key in ('request','start','status','logs'):
        p=fixed['normal'][key];n='NORMAL_'+key.upper()+'.original.json';original=Path(p['path'])
        b=original.read_bytes();assert pin(b)=={k:p[k] for k in ('bytes','sha256')}
        sidecars[n]=b;mappings.append({'field':'fixed_input.normal.'+key+'.path','from':str(original),'to':REMOTE+'/'+n,**pin(b)})
        p['path']=REMOTE+'/'+n
    for key,n in [('prior_readback','PRIOR_READBACK.original.json'),('prior_readback_process','PRIOR_READBACK_PROCESS.original.json')]:
        p=fixed[key];original=Path(p['path']);b=original.read_bytes()
        assert pin(b)=={k:p[k] for k in ('bytes','sha256')}
        sidecars[n]=b;mappings.append({'field':'fixed_input.'+key+'.path','from':str(original),'to':REMOTE+'/'+n,**pin(b)})
        p['path']=REMOTE+'/'+n
    oldout='/home/qian-qi/work/ndu-text-q13-hia-29c21622-v1/first_qualification_v1'
    for key,suffix in [('archive','.original.zip'),('receipt','.RECEIPT.json')]:
        p=fixed[key];mappings.append({'field':'fixed_input.'+key+'.path','from':p['path'],'to':oldout+suffix,**{k:p[k] for k in ('bytes','sha256')}})
        p['path']=oldout+suffix
    verify=copy.deepcopy(binding)
    verify['authorized_saved_metadata_extraction']=False;verify['source_manifest_sha256']=None
    for key in ('request','start','status','logs'):verify['fixed_input']['normal'][key]['path']=template['fixed_input']['normal'][key]['path']
    for key in ('prior_readback','prior_readback_process','archive','receipt'):verify['fixed_input'][key]['path']=template['fixed_input'][key]['path']
    assert verify==template and len(mappings)==8
    bindingraw=enc(binding);sidecars['ROOT_BINDING.json']=bindingraw
    for n,b in sidecars.items():put('sidecars/'+n,b)
    put('ROOT_BINDING.json',bindingraw)
    put('PATH_RELOCATION.json',enc({'schema':'ndu.q13-composed.path-relocation.v1','path_changes':mappings,
        'other_changes':{'authorized_saved_metadata_extraction':[False,True],'source_manifest_sha256':[None,MF_SHA]},
        'new_hia_or_model_execution_authorized':False,'historical_job_key_source_root_output_root_unchanged':True,
        'six_control_raws_unchanged':True,'old_archive_and_receipt_not_transferred_or_modified':True}))
    sidepins={n:pin(b) for n,b in sorted(sidecars.items())}
    packet={'schema':'ndu.q13-composed.materialization-packet.v1','source_manifest':pin(rawmf),
        'files':[{'name':n,**pin(b),'base64':base64.b64encode(b).decode()} for n,b in sorted(files.items())],
        'sidecars':[{'name':n,**pin(b),'base64':base64.b64encode(b).decode()} for n,b in sorted(sidecars.items())]}
    raw=enc(packet);pp=put('SOURCE_PACKET.json',raw);gz=gzip.compress(raw,compresslevel=6,mtime=0)
    assert gzip.decompress(gz)==raw
    gp=put('SOURCE_PACKET.json.gz',gz);wire=base64.b64encode(gz)
    assert len(wire)<=1<<20 and len(raw)<=4<<20
    put('INSTALL_STDIN.original.b64',wire)
    finish(files,rawmf,packed,sidepins,bindingraw,pp,gp,wire)

def finish(files,rawmf,packed,sidepins,bindingraw,pp,gp,wire):
    old=PARENT.read_text()
    prep=once(old,"ROOT = Path('/home/qian-qi/work/ndu-absorbing-poisson-finite-horizon-29c21622-20261227-v1')",f'ROOT = Path({REMOTE!r})')
    prep=once(prep,"PACKET_SHA = '507a1a04518e632011e53b27c58382efbfeb57cb85b786e2983e2536b7401801'",f"PACKET_SHA = '{pp['sha256']}'")
    prep=once(prep,"MANIFEST_SHA = 'a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614'",f"MANIFEST_SHA = '{MF_SHA}'")
    prep=once(prep,'EXPECTED_FILES = 41','EXPECTED_FILES = 23')
    prep=once(prep,'EXPECTED_AST = 25','EXPECTED_AST = 10\nEXPECTED_SIDECARS = '+repr(sidepins))
    prep=once(prep,"{r['name'] for r in entries}","{r['path'] for r in entries}")
    prep=once(prep,"pin(decoded[row['name']])","pin(decoded[row['path']])")
    extra="""    sidecars = {}
    for item in packet['sidecars']:
        name = item['name']
        if name not in EXPECTED_SIDECARS or name in sidecars:
            raise ValueError('Only seven exact flat metadata sidecars')
        body = base64.b64decode(item['base64'], validate=True)
        if pin(body) != EXPECTED_SIDECARS[name] or pin(body) != {k:item[k] for k in ('bytes','sha256')}:
            raise ValueError('Original control or authorization sidecar identity')
        sidecars[name] = body
    if set(sidecars) != set(EXPECTED_SIDECARS) or sum(map(len, sidecars.values())) > 65536:
        raise ValueError('Complete bounded seven sidecars')
"""
    prep=once(prep,"    job = os.environ.get('HEPTA_RUNTIME_JOB_ID')",extra+"    job = os.environ.get('HEPTA_RUNTIME_JOB_ID')")
    prep=once(prep,'    checked, python_files, error, archive = {}, [], None, None',
        '    checked, sidecar_checked, python_files, error, archive = {}, {}, [], None, None')
    prep=once(prep,"        write(output/'SOURCE_PACKET.original.json', raw)","""        write(output/'SOURCE_PACKET.original.json', raw)
        for name in sorted(sidecars):
            bounded(); target = ROOT/name
            write(target, sidecars[name])
            returned = target.read_bytes()
            if returned != sidecars[name]:
                raise IOError('Complete original metadata sidecar readback')
            sidecar_checked[name] = pin(returned)""")
    prep=once(prep,"        write(output/'SOURCE_AFTER.json', encode(checked))",
        "        write(output/'SOURCE_AFTER.json', encode(checked))\n        write(output/'CONTROL_AFTER.json', encode(sidecar_checked))")
    prep=once(prep,"            'files': EXPECTED_FILES, 'AST_compile_only': python_files, 'candidate_imports': 0,",
        "            'files': EXPECTED_FILES, 'sidecars': sidecar_checked, 'AST_compile_only': python_files, 'candidate_imports': 0,")
    prep=once(prep,"        members = {'source_package/'+n: pin(b) for n,b in decoded.items()}",
        "        members = {'source_package/'+n: pin(b) for n,b in decoded.items()}\n        members.update({n: pin(b) for n,b in sidecars.items()})")
    prep=once(prep,"        'checked': checked, 'AST_compile_only': python_files, 'archive': archive,",
        "        'checked': checked, 'sidecars_checked': sidecar_checked, 'AST_compile_only': python_files, 'archive': archive,")
    prep=once(prep,"    print(json.dumps({'passed': result['passed'], 'files': len(checked), 'AST': len(python_files),",
        "    print(json.dumps({'passed': result['passed'], 'files': len(checked), 'sidecars': len(sidecar_checked), 'AST': len(python_files),")
    preparer=put('PREPARE_SOURCE.py',prep.encode())
    put('PREPARER_DIFF.patch',''.join(difflib.unified_diff(old.splitlines(True),prep.splitlines(True),
        fromfile=str(PARENT),tofile='PREPARE_SOURCE.py')).encode())
    ast_files=[]
    for name,body in sorted(files.items()):
        if name.endswith('.py'):
            tree=ast.parse(body,filename=name);compile(tree,name,'exec',dont_inherit=True)
            ast_files.append({'name':name,**pin(body)})
    assert len(ast_files)==10
    compile(ast.parse(prep),'PREPARE_SOURCE.py','exec',dont_inherit=True)
    request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-u','-c',prep],
        'cwd':'/home/qian-qi/work','stdin':wire.decode(),'timeout_seconds':120,'cpu_quota_percent':100,
        'memory_max_bytes':512<<20,'nice':15,'idempotency_key':'ndu-text-q13-composed-source-29c21622-v1'}
    rp=put('NORMAL_SOURCE_PREPARATION_REQUEST.json',enc(request))
    extraction={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-u',
        REMOTE+'/source_package/source/run_once.py',REMOTE+'/source_package',REMOTE+'/ROOT_BINDING.json',
        REMOTE+'/first_extraction_v1',MF_SHA],'cwd':REMOTE,'timeout_seconds':90,
        'cpu_quota_percent':100,'memory_max_bytes':512<<20,'nice':15,
        'idempotency_key':'ndu-text-q13-composed-extract-first-29c21622-v1'}
    ep=put('NORMAL_EXTRACTION_REQUEST.json',enc(extraction))
    report={'schema':'ndu.q13-composed.materialization-static.v1','passed':True,
        'source_manifest':pin(rawmf),'frozen_source_payloads':22,'installed_source_with_MF':23,
        'original_source_zip':pin(packed),'original_source_zip_members':24,
        'AST_compile_only':ast_files,'installer_AST_compile_only':1,'candidate_imports':0,
        'extractor_runs':0,'HIA_model_codec_target_calls':0,'original_normal_controls':6,
        'root_binding':pin(bindingraw),'sidecars':sidepins,'path_relocations':8,
        'source_and_core_unchanged':all((SOURCE/n).read_bytes()==b for n,b in files.items()),
        'installer_parent':{'path':str(PARENT),**pin(PARENT.read_bytes())},'preparer':preparer,
        'packet':pp,'gzip':gp,'wire_bytes':len(wire),'sourceprep_request':rp,
        'extraction_request':ep,'remote_root':REMOTE,
        'expected_source_preparation_archive_members':35,'all_execution_deferred_to_root':True}
    put('STATIC_REPORT.json',enc(report))
    print(json.dumps(report,sort_keys=True))

if __name__=='__main__':main()

