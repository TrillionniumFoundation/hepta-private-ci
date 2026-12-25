import pathlib,hashlib,json,tarfile,gzip,io,copy,time
P=pathlib.Path('/home/alex/work')
A=P/'cell-fcf2-learn-a2-retained-v9-20261223.tar.gz'
M=P/'cell-fcf2-learn-a2-retained-members-v9-20261223.json'
D=P/'cell-fcf2-learn-a2-publication-v9-20261223'
def ident(b):
 return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def jwrite(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
 return ident(p.read_bytes())
ab=A.read_bytes();mb=M.read_bytes()
assert ident(ab)=={'bytes':18851968,'sha256':'c2b73c5e9a453256652c3049183989e56b3fb6d6b92643ea37fe282118ffe40d','git_blob':'0a397d28945be042dc1a2fe18a478c440efa6205'}
assert ident(mb)=={'bytes':394988,'sha256':'b14701c692e4ce33e57d5cf54b9ecf5051a68eeba165bc3f620ff44b5f984f0e','git_blob':'827936eebdd6c369410e41a8c932bc74ac4a1331'}
original=json.loads(mb);expected=original['files']
assert len(expected)==1504
exclude='evidence/binary/learn_r1_a2'
assert expected[exclude]=={'bytes':73264664,'sha256':'f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e','git_blob':'a48c1c47ed20490582764cad1e162f947421222e'}
D.mkdir(exist_ok=False);(D/'parts').mkdir();(D/'formatted-source').mkdir()
archive=D/'A2_V9_ORIGINALS_WITHOUT_BINARY.tar.gz';members={};source_files=[]
with tarfile.open(fileobj=io.BytesIO(ab),mode='r:gz') as old,archive.open('xb') as out:
 rows=old.getmembers()
 assert len(rows)==1505 and all(r.isfile() for r in rows)
 assert len({r.name for r in rows})==len(rows)
 assert set(r.name for r in rows)==set(expected)|{'RETAINED_MEMBER_MANIFEST_V9.json'}
 with gzip.GzipFile(fileobj=out,mode='wb',filename='',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w|') as new:
  for row in rows:
   name=row.name;rel=pathlib.PurePosixPath(name)
   assert not rel.is_absolute() and '..' not in rel.parts
   b=old.extractfile(row).read();pin=ident(b)
   assert len(b)==row.size
   assert pin==(ident(mb) if name=='RETAINED_MEMBER_MANIFEST_V9.json' else expected[name]),name
   if name=='RETAINED_MEMBER_MANIFEST_V9.json':assert b==mb
   if name==exclude:continue
   new.addfile(copy.copy(row),io.BytesIO(b));members[name]=pin
   prefix='evidence/FINAL_SOURCE_V9/'
   if name.startswith(prefix):
    relative=name[len(prefix):];dest=D/'formatted-source'/relative
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f:f.write(b)
    source_files.append({'path':str(dest),'archive_member':name,'relative_path':relative,**pin})
assert len(members)==1504 and len(source_files)==18
newpin=ident(archive.read_bytes())
member_pin=jwrite(D/'MEMBER_MANIFEST.json',{'schema':'hepta.research.a2-v9-light-originals.v1','members':members,'count':len(members),'source_archive':{'path':str(A),**ident(ab)},'source_member_manifest':{'path':str(M),**ident(mb)},'excluded_exactly':[{'archive_member':exclude,'retained_host_path':str(P/'cell-fcf2-learn-a2-validation-v9-20261223/binary/learn_r1_a2'),**expected[exclude]}],'original_full_archive_retained':True,'new_model_reader_native_calls':0})
parts=[];nb=archive.read_bytes()
for i,off in enumerate(range(0,len(nb),480000)):
 b=nb[off:off+480000];p=D/'parts'/('A2_V9_ORIGINALS_WITHOUT_BINARY.tar.gz.part%03d'%i)
 with p.open('xb') as f:f.write(b)
 parts.append({'path':str(p),'filename':p.name,'offset':off,**ident(b)})
assert b''.join(pathlib.Path(x['path']).read_bytes() for x in parts)==nb
part_pin=jwrite(D/'PARTS_MANIFEST.json',{'schema':'hepta.research.raw-concatenation.v1','archive':{'path':str(archive),**newpin},'parts':parts,'member_manifest':{'path':str(D/'MEMBER_MANIFEST.json'),**member_pin}})
source_pin=jwrite(D/'FORMATTED_SOURCE_MANIFEST.json',{'schema':'hepta.research.a2-v9-formatted-source.v1','files':source_files,'count':len(source_files),'tested_binary_binds_pre_format_source':True,'post_format_builds_or_tests':0})
result={'schema':'hepta.research.a2-v9-publication-package.v1','status':'PACKAGED_ORIGINALS_WITH_EXACT_BINARY_EXCLUSION','archive':{'path':str(archive),**newpin},'members':len(members),'expanded_retained_bytes':sum(v['bytes'] for v in members.values()),'original_member_count':1505,'original_full_archive':{'path':str(A),**ident(ab)},'original_member_manifest':{'path':str(M),**ident(mb)},'member_manifest':{'path':str(D/'MEMBER_MANIFEST.json'),**member_pin},'parts_manifest':{'path':str(D/'PARTS_MANIFEST.json'),**part_pin},'formatted_source_manifest':{'path':str(D/'FORMATTED_SOURCE_MANIFEST.json'),**source_pin},'parts':parts,'new_model_reader_native_calls':0,'formatted_source_is_not_a_rebuilt_binary':True}
jwrite(D/'DELIVERY.json',result)
print(json.dumps(result,sort_keys=True),flush=True)
