#!/usr/bin/env python3
"""Compose only exact-qualified Ctrip, JD and visible-status overlays; no phone writes."""
from pathlib import Path
import hashlib,importlib.util,json,os,subprocess,traceback,zipfile
D=Path(__file__).resolve().parent
R=D.parent
B=R/'ctrip/build-r1/compiled-app.jar'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def checked(p,h):p=Path(p);assert p.is_file() and not p.is_symlink() and ref(p)['sha256']==h,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def contents(p):
 with zipfile.ZipFile(p) as z:
  assert len(z.namelist())==len(set(z.namelist()))
  return {n:z.read(n) for n in z.namelist()}
def main():
 out=D/'build-r1';out.mkdir()
 result={'schema':'hepta023.ctrip-jd-visible-readiness.composition.v1','pass':False,'phone_calls':0,'apk_built':False,'model316_included':False}
 def run(name,argv):
  argv=list(map(str,argv));save(out/(name+'.ARGV.json'),argv);p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=240)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==0,(name,p.returncode,p.stderr.decode(errors='replace')[-10000:])
  return p.stdout
 try:
  checked(B,'7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b');old=contents(B)
  c=R/'ctrip-preparation-budget-candidate-r1';j=R/'jd-current022-audit-r1/next-form-candidate-r1';u=R/'ready-layout-candidate-r1'
  cb=json.loads(checked(c/'build-r2/RESULT.json','bb54fcbd95345fccded0668edb50531099edd6c8e48ad57c008a8022deaafe4c').read_text())
  jq=json.loads(checked(j/'qualification-r2/RESULT.json','85ae7c958f7e86f307921a0fcc76186b85f0ef3a9857386ebf88a6e4da876f39').read_text())
  uq=json.loads(checked(u/'RESULT.json','e9dc786096634bab115bcc581d370046a416c67dba948f93c043124ef64af5be').read_text())
  assert cb['pass'] and jq['pass'] and uq['pass']
  overlays=[checked(c/'build-r2/qualified-class-overlay.zip','a384a9d145e6483b89db706b5131c1973130b3f241983e2152948c0715384094'),
   checked(j/'qualification-r2/class-overlay.zip','da25273584608d698a70d2082b01b92760dfafd030fc8e724ac0387709849568'),
   checked(u/'class-overlay.zip','151dbbd832c0d76b6a2586873e7869954c149aae775f1d79b367bbafe2965f3d')]
  expected={x['entry']:x['before_sha256'] for x in cb['changed_classes']}
  expected.update({'org/trillionnium/hepta/local/GeneralAppHcsnJdQuery$Request.class':'7ba97a114880f4b34aefb96013746c675fd9d4ae6d9073d3f5685ebb4d2a7a71',
   'org/trillionnium/hepta/local/GeneralAppReadTaskResult$JdSearch.class':'708d1bc6a1b931c4ba33c6f420d9f65c630d591334509778a6617239335b9048',
   'org/trillionnium/hepta/local/GeneralAppJdSearchForm.class':None,
   uq['parent_class']['entry']:uq['parent_class']['sha256']})
  changes={}
  for p in overlays:
   for name,b in contents(p).items():
    assert name.endswith('.class') and name not in changes and name in expected,name
    assert (sha(old[name]) if name in old else None)==expected[name],name
    changes[name]=b
  assert set(changes)==set(expected) and len(changes)==11
  new=dict(old);new.update(changes)
  jar=out/'compiled-app.jar'
  with zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for n in sorted(new):
    info=zipfile.ZipInfo(n,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o644<<16;z.writestr(info,new[n])
  closure_path=checked(Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py'),'55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847')
  spec=importlib.util.spec_from_file_location('combined023_closure',closure_path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  oldc={k:v for k,v in old.items() if k.endswith('.class')};newc={k:v for k,v in new.items() if k.endswith('.class')}
  abi=[]
  for name,raw in oldc.items():
   a,b=mod.parse(raw),mod.parse(newc[name])
   for kind in ('fields','methods'):
    before={(x['name'],x['descriptor'],x['access']) for x in a[kind] if not x['access']&2}
    after={(x['name'],x['descriptor'],x['access']) for x in b[kind] if not x['access']&2}
    abi.append({'class_name':name,'kind':kind,'removed_nonprivate_members':sorted(before-after)})
  assert not any(x['removed_nonprivate_members'] for x in abi),'nonprivate ABI removed'
  closure=mod.verify(oldc,newc,set(changes),abi);save(out/'SYNTHETIC-ACCESSOR-CLOSURE.json',closure);assert closure['pass']
  save(out/'STRICT-ABI.json',{'pass':True,'classes_checked':len(oldc),'nonprivate_removed':0})
  delta=[{'entry':n,'before_sha256':expected[n],'after_sha256':sha(changes[n]),'bytes':len(changes[n])} for n in sorted(changes)]
  save(out/'CLASS-DELTA.json',delta)
  cases=[('ctrip-new',c/'qualification-r2/new-budget.ARGV.json',105),('ctrip-legacy',c/'qualification-r2/legacy-client.ARGV.json',84),('jd-form',j/'qualification-r2/candidate-form-regression.ARGV.json',162),('jd-readback',j/'qualification-r2/inherited-readback-55-regression.ARGV.json',55)]
  tests={}
  for label,path,count in cases:
   argv=json.loads(path.read_text());index=argv.index('-cp')+1;items=argv[index].split(os.pathsep)
   previous={str(B),str(c/'build-r2/compiled-app.jar'),str(j/'qualification-r2/candidate-overlay')}
   assert any(x in previous for x in items)
   newcp=[]
   for item in items:
    if item in previous:
     if str(jar) not in newcp:newcp.append(str(jar))
    else:newcp.append(item)
   assert newcp.count(str(jar))==1 and not any(x in previous for x in newcp)
   argv[index]=os.pathsep.join(newcp)
   value=json.loads(run(label,argv))
   assert value.get('pass',value.get('passed')) is True,(label,value)
   assert any(type(v) is int and v==count for k,v in value.items() if 'check' in k),(label,value)
   tests[label]={'pass':True,'check_count':count,'report':ref(out/(label+'.stdout')),'argv':ref(out/(label+'.ARGV.json')),'production_classpath_uses_only_composed_jar':True}
  inverse=json.loads(c.joinpath('inverse-r1/inverse.ARGV.json').read_text())
  inverse[-2]=str(jar);inverse[-1]=str(out)
  inv=json.loads(run('ctrip-inverse',inverse));assert inv['pass']
  assert all(new[n]==b for n,b in old.items() if n not in changes)
  result.update({'pass':True,'parent':ref(B),'compiled_jar':ref(jar),'overlays':[ref(x) for x in overlays],'changed_classes':delta,'all_other_original_entries_byte_identical':True,'unchanged_original_classes':len(oldc)-sum(n in oldc for n in changes),'added_classes':sum(n not in oldc for n in changes),'strict_abi':ref(out/'STRICT-ABI.json'),'accessor_closure':ref(out/'SYNTHETIC-ACCESSOR-CLOSURE.json'),'production_regressions':tests,'ctrip_whole_class_inverse':ref(out/'ctrip-inverse.stdout'),'ready_layout_proof':ref(u/'RESULT.json'),'builder':ref(Path(__file__)),'new_phone_tasks_still_required':True,'current_phone_tasks_rewritten':False,'business_goal_verified':False})
 except BaseException as e:
  result.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
 finally:
  save(out/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':ref(out/'RESULT.json'),'compiled_jar':result.get('compiled_jar'),'error':result.get('error')},ensure_ascii=False))
 if not result['pass']:raise SystemExit(1)
if __name__=='__main__':main()
