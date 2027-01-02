from pathlib import Path
import hashlib,json,subprocess,zipfile,importlib.util,os
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022');D=R/'mobi048-recovery-navigation-candidate-r1';OUT=D/'qualification-r1';OUT.mkdir()
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def run(name,argv):
 save(OUT/(name+'.ARGV.json'),argv);r=subprocess.run(argv,capture_output=True,timeout=240)
 (OUT/(name+'.stdout')).write_bytes(r.stdout);(OUT/(name+'.stderr')).write_bytes(r.stderr)
 assert r.returncode==0,(name,r.returncode,r.stderr.decode(errors='replace'));return json.loads(r.stdout)
nav=json.loads((D/'RESULT.json').read_text());assert nav['pass'] and ref(D/'RESULT.json')['sha256']=='cda1ce74904dd7b46463b4aac57407e17d952b297be1ded625f7c0be1175eed8'
jar=Path(nav['compiled_jar']['path']);assert ref(jar)==nav['compiled_jar']
P=R/'combined-next023-r1/build-r1/RESULT.json';prior=json.loads(P.read_text());assert prior['pass'] and ref(P)['sha256']=='fdb357c8d4a725282c06f60442b6c0329e9dc281cad645a1c9af5b453f2bc7d8'
with zipfile.ZipFile(prior['compiled_jar']['path']) as z:old={n:z.read(n) for n in z.namelist()}
with zipfile.ZipFile(jar) as z:new={n:z.read(n) for n in z.namelist()}
changes={v['name'] for v in nav['class_delta']};assert len(changes)==2 and all(new[n]==b for n,b in old.items() if n not in changes)
tool=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py')
assert ref(tool)['sha256']=='55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847'
spec=importlib.util.spec_from_file_location('navigation024_closure',tool);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
oldc={n:b for n,b in old.items() if n.endswith('.class')};newc={n:b for n,b in new.items() if n.endswith('.class')};abi=[]
for name,raw in oldc.items():
 a,b=mod.parse(raw),mod.parse(newc[name])
 for kind in ['fields','methods']:
  before={(x['name'],x['descriptor'],x['access']) for x in a[kind] if not x['access']&2}
  after={(x['name'],x['descriptor'],x['access']) for x in b[kind] if not x['access']&2}
  abi.append({'class_name':name,'kind':kind,'removed_nonprivate_members':sorted(before-after)})
assert not any(x['removed_nonprivate_members'] for x in abi)
closure=mod.verify(oldc,newc,changes,abi);assert closure['pass']
save(OUT/'SYNTHETIC-ACCESSOR-CLOSURE.json',closure);save(OUT/'STRICT-ABI.json',{'pass':True,'classes_checked':len(oldc),'nonprivate_removed':0})

tests={}
for label,count in [('ctrip-new',105),('ctrip-legacy',84),('jd-form',162),('jd-readback',55)]:
 oldrow=prior['production_regressions'][label];assert ref(oldrow['argv']['path'])==oldrow['argv']
 argv=json.loads(Path(oldrow['argv']['path']).read_text());ix=argv.index('-cp')+1;parts=argv[ix].split(os.pathsep)
 assert parts.count(prior['compiled_jar']['path'])==1
 parts=[str(jar) if p==prior['compiled_jar']['path'] else p for p in parts];argv[ix]=os.pathsep.join(parts)
 value=run(label,argv);assert value.get('pass',value.get('passed')) is True and any(type(v) is int and v==count for k,v in value.items() if 'check' in k)
 tests[label]={'pass':True,'check_count':count,'report':ref(OUT/(label+'.stdout')),'argv':ref(OUT/(label+'.ARGV.json')),'production_classpath_uses_only_composed_jar':True}
inverse=json.loads((R/'ctrip-preparation-budget-candidate-r1/inverse-r1/inverse.ARGV.json').read_text());inverse[-2]=str(jar);inverse[-1]=str(OUT)
assert run('ctrip-inverse',inverse)['pass']
delta=[{'entry':v['name'],'before_sha256':v['parent_sha256'],'after_sha256':v['sha256'],'bytes':v['bytes']} for v in nav['class_delta']]
result={'schema':'hepta024.navigation-only-exact023-production-qualification.v1','pass':True,'parent':nav['parent'],'compiled_jar':nav['compiled_jar'],'class_count':len(newc),'changed_classes':delta,'all_other_original_entries_byte_identical':True,'unchanged_original_classes':len(oldc)-1,'added_classes':1,'strict_abi':ref(OUT/'STRICT-ABI.json'),'accessor_closure':ref(OUT/'SYNTHETIC-ACCESSOR-CLOSURE.json'),'production_regressions':tests,'ctrip_whole_class_inverse':ref(OUT/'ctrip-inverse.stdout'),'ready_layout_proof':prior['ready_layout_proof'],'navigation_method_inverse':ref(D/'RESULT.json'),'navigation_regression':ref(D/'actual-helper-regression.stdout'),'navigation_cases':64,'total_actual_new_jar_checks':470,'original_main_methods_unchanged_except_navigation':True,'model316_included':False,'phone_operations':0,'new_phone_tasks_still_required':True,'business_goal_verified':False,'sources':nav['sources'],'builder':ref(Path(__file__))}
save(OUT/'RESULT.json',result)
print(json.dumps({'pass':True,'result':ref(OUT/'RESULT.json'),'checks':470,'compiled_jar':nav['compiled_jar']},ensure_ascii=False),flush=True)
