"""Author-side AST/identity package only; never loads the reader or producer."""
import ast,base64,builtins,hashlib,json,os,symtable,zipfile,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def pin(path):
 b=path.read_bytes();return {'name':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,value):
 b=(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode();p=ROOT/name
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 if p.read_bytes()!=b:raise IOError('Static artifact readback')
 return pin(p)
p=ROOT/'source/audit_saved.py';raw=p.read_bytes();tree=ast.parse(raw);compile(tree,str(p),'exec')
table=symtable.symtable(raw.decode(),str(p),'exec')
defined={x.get_name()for x in table.get_symbols()if x.is_assigned()or x.is_imported()}|set(dir(builtins))|{'__file__','__name__'}
unknown=[]
def walk(t):
 for x in t.get_symbols():
  if x.is_referenced()and x.is_global()and x.get_name()not in defined:unknown.append((t.get_name(),x.get_name()))
 for child in t.get_children():walk(child)
walk(table)
imports=[n for n in tree.body if isinstance(n,(ast.Import,ast.ImportFrom))]
roots={n.module.split('.')[0]if isinstance(n,ast.ImportFrom)else a.name.split('.')[0]for n in imports for a in(n.names if isinstance(n,ast.Import)else[n])}
allowed={'argparse','ast','bisect','collections','dataclasses','fractions','math','hashlib','json','os','pathlib','resource','signal','stat','sys','time','traceback','zipfile','zlib'}
calls=[n for n in ast.walk(tree)if isinstance(n,ast.Call)]
forbidden=[ast.unparse(n.func)for n in calls if(isinstance(n.func,ast.Name)and n.func.id in{'exec','eval','__import__'})or(isinstance(n.func,ast.Attribute)and n.func.attr in{'exp','log','sqrt','expm1','log1p','Popen','system'})]
static_checks={'AST_compile_only':True,'unresolved_globals_empty':not unknown,'stdlib_import_allowlist':roots<=allowed,'no_candidate_or_transcendental_execution_calls':not forbidden,'no_subprocess_import':'subprocess'not in roots,'no_network_import':not roots&{'socket','requests','urllib','http'},'integer_sqrt_only':any(isinstance(n,ast.ImportFrom)and n.module=='math'and[a.name for a in n.names]==['isqrt']for n in imports),'producer_v2_fixed_sha_present':b'89c0c229ce064242f06ff9100d3e4df8719c73ae4f058f51e3bbae6c5eed1344'in raw,'reader_entry_present':any(isinstance(n,ast.FunctionDef)and n.name=='main'for n in tree.body)}
if not all(static_checks.values()):raise AssertionError(static_checks)
source_names=['source/audit_saved.py','README_ZH.md','PROTOCOL.json','ACTUAL_BINDING.template.json','THEOREM_REVIEW_ZH.md','THEOREM_SOURCE_PIN.json']
manifest=write('SOURCE_MANIFEST.json',{'schema':'ndu.kl-portfolio.actual-peer-source.v1','files':[pin(ROOT/x)for x in source_names]})
report=write('STATIC_REPORT.json',{'schema':'ndu.kl-portfolio.actual-peer-static.v1','passed':True,'checks':static_checks,'source':pin(p),'source_manifest':manifest,'AST_files':1,'candidate_imports':0,'reader_calls':0,'actual_inputs_supplied':False,'unresolved_globals':unknown,'forbidden_calls':forbidden})
members=source_names+['SOURCE_MANIFEST.json','STATIC_REPORT.json','BUILD_STATIC.py']
packet=write('SOURCE_PACKET.json',{'schema':'ndu.lossless.source-packet.v1','source_manifest':manifest,'members':[dict(pin(ROOT/x),base64=base64.b64encode((ROOT/x).read_bytes()).decode())for x in members]})
z=ROOT/'SOURCE_PACKAGE_V1.zip'
with z.open('xb')as stream:
 with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as archive:
  for name in members:archive.write(ROOT/name,name)
 stream.flush();os.fsync(stream.fileno())
with zipfile.ZipFile(z)as archive:
 if set(archive.namelist())!=set(members)or len(archive.namelist())!=len(members):raise ValueError('Archive names')
 for name in members:
  b=archive.read(name);expected=(ROOT/name).read_bytes()
  if b!=expected or(zlib.crc32(b)&0xffffffff)!=archive.getinfo(name).CRC:raise ValueError('Archive original bytes/CRC')
handoff=write('HANDOFF.json',{'schema':'ndu.kl-portfolio.actual-peer-handoff.v1','status':'FROZEN_SOURCE_ONLY_READER_NOT_EXECUTED','source':pin(p),'source_manifest':manifest,'static_report':report,'packet':packet,'archive':pin(z),'members':len(members),'candidate_calls':0,'reader_calls':0,'required_before_execution':'Root provides complete V2 ZIP plus raw script stdout/stderr pins and authorizes only this readonly audit. Formal provider terminal admitted separately by root.','theorem_review':pin(ROOT/'THEOREM_REVIEW_ZH.md'),'scope':'Saved full typed originals, five exact rational cover/gap recompositions, fixed inputs and cap prefix; no new exp/log/optimizer.'})
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps({'passed':True,'source':pin(p),'manifest':manifest,'handoff':handoff,'archive':pin(z),'reader_executed':False},sort_keys=True))
