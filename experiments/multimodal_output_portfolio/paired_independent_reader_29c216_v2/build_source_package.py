"""Author metadata only: hash/read sources, AST/compile, no reader import."""
from pathlib import Path
import ast,base64,hashlib,json,os,zipfile
ROOT=Path(__file__).resolve().parent
OWNED='/home/qian-qi/work/ndu-hard-lower-paired-independent-readback-29c21622-v2'
def bjson(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,b):
    p=ROOT/name
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return pin(b)
names=sorted([p.relative_to(ROOT).as_posix() for folder in ('source','inputs') for p in (ROOT/folder).iterdir() if p.is_file()]
             +['PROTOCOL_ZH.md','MISSING_DATA_CONTRACT.json'])
files={n:pin((ROOT/n).read_bytes()) for n in names}
asts=[];imports=[]
for n in names:
    if not n.endswith('.py'):continue
    raw=(ROOT/n).read_bytes();tree=ast.parse(raw,filename=n);compile(tree,n,'exec');asts.append(n)
    for node in ast.walk(tree):
        if isinstance(node,ast.Import):imports.extend(x.name for x in node.names)
        elif isinstance(node,ast.ImportFrom):imports.append(node.module)
assert len(asts)==14 and len(names)==22
for forbidden in ('subprocess','ctypes','torch','requests','urllib','socket','importlib'):
    assert not any(x==forbidden or x.startswith(forbidden+'.') for x in imports),forbidden
manifest={'schema':'paired.reader.frozen-source.recovery.v2','state':'SOURCE_ONLY_NOT_EXECUTED',
          'files':files,'python_count':len(asts),'payload_count':len(names)}
mf=write('SOURCE_MANIFEST.json',bjson(manifest));all_names=names+['SOURCE_MANIFEST.json']
packet={'schema':'paired.reader.create-only-source-packet.v2','source_manifest':mf,
        'files':[{'name':n,**pin((ROOT/n).read_bytes()),'base64':base64.b64encode((ROOT/n).read_bytes()).decode()} for n in all_names]}
pack=write('SOURCE_PACKET.json',bjson(packet))
with zipfile.ZipFile(ROOT/'SOURCE.original.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in all_names:z.write(ROOT/n,n)
with zipfile.ZipFile(ROOT/'SOURCE.original.zip') as z:
    assert len(z.infolist())==23 and set(z.namelist())==set(all_names)
    for n in all_names:assert z.read(n)==(ROOT/n).read_bytes()
source_zip=pin((ROOT/'SOURCE.original.zip').read_bytes())
receipt=json.loads((ROOT/'inputs/receipt.original.json').read_bytes())
archives={'control':receipt['control_archive'],**{a:receipt['arm_archives'][a]['reported_archive'] for a in ('joint','direct')}}
originals={name:{'member':'inputs/'+name+'.original.json',**files['inputs/'+name+'.original.json']}
           for name in ('request','start','status','logs','receipt')}
binding={'profile':'ndu.mm4.hard-lower.independent-saved-reader.recovery.v2','source_manifest_sha256':mf['sha256'],
         'authorization':{'saved_data_readback':False,'model':False,'candidate':False,'native':False,'target_source':False,'H':False},
         'archives':archives,'originals':originals,'retry':False,'output':OWNED+'/first_independent_readback_v2'}
write('ROOT_BINDING.template.json',bjson(binding))
normal={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-u',OWNED+'/source_package/source/audit_once.py',
         '--root',OWNED+'/source_package','--source-sha',mf['sha256'],'--binding',OWNED+'/ROOT_BINDING.json',
         '--binding-sha','ROOT_FILLED_ACTUAL_BINDING_SHA256','--output',binding['output']],
        'cwd':OWNED,'timeout_seconds':1620,'cpu_quota_percent':100,'memory_max_bytes':2<<30,'nice':15,
        'idempotency_key':'ndu-hard-lower-paired-independent-readback-29c21622-v2'}
write('NORMAL_AUDIT_REQUEST.template.json',bjson(normal))
write('STATIC_REPORT.json',bjson({'schema':'paired.reader.ast-only.v2','passed':True,'python_files':asts,
      'python_count':len(asts),'imports':sorted(set(imports)),'reader_imports':0,'reader_calls':0,
      'source_manifest':mf,'source_packet':pack,'source_zip':source_zip,'zip_members':23,
      'original_scientific_inputs_changed':False}))
print(json.dumps({'source_manifest':mf,'source_packet':pack,'source_zip':source_zip,'AST':len(asts),
                  'reader_calls':0,'candidate_calls':0},sort_keys=True))
