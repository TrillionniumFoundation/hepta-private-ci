#!/usr/bin/env python3
from pathlib import Path
import ast,hashlib,io,json,subprocess,sys,tokenize
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
PARENT=ROOT/'product030-monitor-completion-r1'
TASK=ROOT/'product031-current-history-r1'
RELEASE=ROOT/'release568766031-r1'
def need(v,m):
 if not v:raise RuntimeError(m)
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,s):
 p.parent.mkdir(parents=True,exist_ok=True);b=s.encode()
 if p.exists():need(p.read_bytes()==b,'source differs')
 else:p.write_bytes(b)
def versioned(source):
 out=[]
 for t in tokenize.generate_tokens(io.StringIO(source).readline):
  text=t.string
  if t.type==tokenize.NUMBER and text=='568766030':text='568766031'
  elif t.type==tokenize.STRING:
   try:value=ast.literal_eval(text)
   except Exception:value=None
   if isinstance(value,str):
    new=value
    if value.startswith('hepta.hcsn030.'):new=new.replace('hepta.hcsn030.','hepta.hcsn031.',1)
    if value.startswith('hepta.030.'):new=new.replace('hepta.030.','hepta.031.',1)
    if value.startswith('hepta030_'):new=new.replace('hepta030_','hepta031_',1)
    for a,b in [('0.568766030.0-hcsn-local-bg','0.568766031.0-hcsn-local-bg'),('release568766030-r1','release568766031-r1'),('sign_hcsn_candidate030.py','sign_hcsn_candidate031.py'),('product030-monitor-completion-r1','product031-current-history-r1')]:
     if a in new:new=new.replace(a,b)
    if value=='FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD':new='FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX'
    new=new.replace('functional-monitor-completion-build','functional-current-history-build').replace('monitor-completion-independent-verification','current-history-independent-verification')
    if new!=value:text=repr(new)
  out.append(t._replace(string=text))
 return tokenize.untokenize(out)
signer_old=PARENT/'source-signing-r1/sign_hcsn_candidate030.py'
need(pin(signer_old)['sha256']=='abcbdaca93dc33fff1e86d55869fe201044407e5afc626057473f6647483d8e7','actual030 signer pin')
signer=versioned(signer_old.read_text())
for a,b in [("'unchanged_existing_methods':316","'unchanged_existing_methods':322"),("'modified_existing_methods':5,'added_methods':3","'modified_existing_methods':1,'added_methods':2")]:
 need(signer.count(a)==1,'signer method cohort anchor');signer=signer.replace(a,b)
signer=signer.replace('HCSN030','HCSN031')
dest=TASK/'source-signing-r1';put(dest/'sign_hcsn_candidate031.py',signer)
prepare_old=PARENT/'source-signing-r1/prepare_signing030.py'
parent_cfg=json.loads((ROOT/'release568766030-r1/SIGNING-INPUT.json').read_bytes())
pinned_parent=parent_cfg['evidence']['signing_preparer'];need(pin(prepare_old)['sha256']==pinned_parent['sha256'],'actual030 signing preparer pin')
prepare=versioned(prepare_old.read_text())
prepare=prepare.replace('functional030','functional031').replace('fresh030','fresh031').replace('exact030','exact031')
prepare=prepare.replace("SIGNER_SHA='abcbdaca93dc33fff1e86d55869fe201044407e5afc626057473f6647483d8e7'","SIGNER_SHA="+repr(hashlib.sha256(signer.encode()).hexdigest()))
prepare=prepare.replace('len(raw)==13497','len(raw)=='+str(len(signer.encode())))
prepare=prepare.replace('parent029_sign_result','parent030_sign_result').replace('parent029_signing_configuration','parent030_signing_configuration')
prepare=prepare.replace('release568766029-r1','release568766030-r1').replace('9d936c7c117039d8afac5fe1053121e34f0154725de4452aea6b66ad76e0d7f8','b66fe9a547fc51b7033285825748aff71a164588ac24363695ac57064421e487')
prepare=prepare.replace("TASK/'build-r1/BUILD-RESULT.json'","TASK/'build-r2/BUILD-RESULT.json'").replace('actual030_','actual031_').replace("'actual030_build'","'actual031_build'")
prepare=prepare.replace("v['modified_existing_methods']==5","v['modified_existing_methods']==1").replace("v['added_methods']==3","v['added_methods']==2").replace("v['unchanged_existing_methods']==316","v['unchanged_existing_methods']==322").replace("v['unchanged_class_entries']==2825","v['unchanged_class_entries']==2826").replace("v['new_class_method_count']==7","v['new_class_method_count']==4").replace("'parent029_proof'","'parent030_proof'")
put(dest/'prepare_signing031.py',prepare)
# Canonical file, sandbox, credential loader, and payload helpers remain identical.
old_ast=ast.parse(signer_old.read_text());new_ast=ast.parse(signer)
old_helpers={x.name:ast.dump(x,include_attributes=False) for x in old_ast.body if isinstance(x,ast.FunctionDef) and x.name!='main'}
new_helpers={x.name:ast.dump(x,include_attributes=False) for x in new_ast.body if isinstance(x,ast.FunctionDef) and x.name!='main'}
need(old_helpers==new_helpers,'non-target signer helper changed')
report={'schema':'hepta.031.signing-source-derivation.v1','passed':True,'parent_sources':[pin(signer_old),pin(prepare_old)],'new_sources':[pin(dest/'sign_hcsn_candidate031.py'),pin(dest/'prepare_signing031.py')],
 'unchanged_signer_helpers':sorted(old_helpers),'phone_operations':0,'private_key_read_by_deriver':False}
put(dest/'DERIVATION.json',json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
build=TASK/'build-r2/BUILD-RESULT.json';verify=TASK/'verify-r1/VERIFICATION.json'
need(json.loads(build.read_bytes())['passed'] is True and json.loads(verify.read_bytes())['passed'] is True,'passed build and verification required')
command=[sys.executable,'-I','-B',str(dest/'prepare_signing031.py'),'--build-sha256',pin(build)['sha256'],'--verification-sha256',pin(verify)['sha256']]
p=subprocess.run(command,timeout=60);need(p.returncode==0,'signing preparation failed')
signing=RELEASE/'SIGNING-INPUT.json'
command=[sys.executable,'-I','-B',str(dest/'sign_hcsn_candidate031.py'),'--input',str(signing),'--input-sha256',pin(signing)['sha256'],'--execute']
raise SystemExit(subprocess.run(command,timeout=300).returncode)
