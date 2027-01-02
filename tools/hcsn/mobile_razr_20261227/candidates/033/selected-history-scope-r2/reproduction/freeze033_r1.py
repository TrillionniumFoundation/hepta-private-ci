README="# 033 candidate: selected-history discovery retains the current observation\n\nThis is a HOST-qualified, one-class candidate derived from the actual signed/installed 032 class JAR. It is not an installed 033 product and does not claim complete phone, cleanup, model or business success.\n\n## Observed failure and corrected attribution\n\nThe real Calculator 032 task reached display 1059, root 1345 and leaf 3875. Its first policy failure was `PHYSICAL_HISTORY_CANDIDATE_IDENTITY` during `TASK_LOCATION_CENSUS`. Actual 032 LineNumberTable maps `omittedVisibleRow:1355` to `omittedHistoryCandidate`; the earlier HOME attribution was incorrect.\n\nThe actual `lambda$requireUnlockedRead$43` branch at bytecode 163 checks `generalAppLease`. The explicit-readonly branch supplies null location at 197 and calls `ProfileTaskPlatform.targetSnapshot(PublicTaskRead,...)` at 229. That overload preserves the original read's start/deadline and uses monitor=null. Its physical-scope path called `SelectedUnassignedRecents.detect`, which used unscoped `inspectHistoryCandidates` before the caller's typed live context was available. The active 3875 row cannot satisfy the strict dormant row requirement root==task and empty Activities.\n\nThe unchanged 032 JAR reproduces this failure through the actual scope entry with all three original raw Recents inputs. Its existing typed scope parser and existing OwnedPair parser accept the same active row when supplied with explicit HOST task fixtures. The latter is only a parser test, not phone ownership evidence.\n\n## Production change\n\nOnly `PublicDormantRecentRead.class` changes. Two original call sites pass the same raw String, target, live Snapshot, began, deadline, clock and monitor into one new private helper. The helper uses the existing scopeOnly + discoveryOnly reader, closes it within the same call, and returns only the original optional SelectedUnassignedRecents classification. It creates no OwnedPair, action/cleanup capability, projected Snapshot or exported census.\n\nThe two modified methods can be exactly reversed to their original instruction streams by undoing this single call redirect and its four argument loads. The other 39 original methods are preserved. Every other entry of the actual 032 JAR remains byte-identical. HOME/history parsers, finish, requireCensus, TaskFence, identity, physical protection, original read and lease limits are unchanged.\n\n## Qualification and limits\n\nThe final HOST qualification has 29 checks, including 20 expected refusals. It covers the three exact Recents/Activities pairs, target UID, child user, display/root/name/leaf conflicts, missing input, original deadline and 1500 ms limit, clock and Activity reader failure, monitor binding/shortening/closure, physical target rejection and unchanged legacy General discovery.\n\nExact raw files and target wire are original evidence. Binder Snapshot/TaskInfo objects, token/cookie objects, clocks and monitor objects are declared HOST fixtures. The explicit retained-reader fixture checks the original raw/context handoff and deliberately throws `HOST_RETAINED_INPUT_UNAVAILABLE`; no retained proof is fabricated. Original finish reaches that reader and preserves the refusal. Full live finish/TaskFence/phone success remains a device qualification requirement.\n\n## Reproduce\n\nUse the pinned actual 032 JAR, Android API JAR and JDK listed in REPRODUCTION-INPUTS.json. The fixture files and all source files are included. Run:\n\n```sh\npython3 REPRODUCE.py --out /absolute/new/empty/output-directory\n```\n\nOptional `--parent-jar`, `--android-jar` and `--jdk` may relocate the exact pinned inputs. The output directory must not exist. The script performs only HOST Java compilation, exact method merge and the same finite regression; it never invokes adb, installs software, signs an APK, edits a Git ref or accesses the phone.\n\nThe reproduced donor contains exactly one production class. It must be merged into a new product identity and pass the normal ABI, D8, payload, signing and installer gates before deployment. The actual installed 032 and its retained task cannot be altered or declared cleaned up by this candidate.\n"
REPRODUCER="#!/usr/bin/env python3\n\"\"\"Rebuild the one-class scope donor and repeat its bounded HOST regression.\nNo adb, device, signing, network, installation or repository mutation.\nInputs called Binder, clock and retained-reader in tests are explicitly HOST fixtures.\n\"\"\"\nimport argparse,hashlib,json,pathlib,subprocess,zipfile\ndef pin(p):\n b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}\ndef checked(p,expected):\n actual=pin(p)\n if any(actual[k]!=expected[k]for k in ('bytes','sha256')):raise ValueError('Input identity mismatch: '+str(p))\n return actual\ndef main():\n ap=argparse.ArgumentParser();ap.add_argument('--out',type=pathlib.Path,required=True)\n ap.add_argument('--parent-jar',type=pathlib.Path);ap.add_argument('--android-jar',type=pathlib.Path);ap.add_argument('--jdk',type=pathlib.Path)\n a=ap.parse_args();bundle=pathlib.Path(__file__).resolve().parent\n spec=json.loads((bundle/'REPRODUCTION-INPUTS.json').read_text())\n for row in spec['bundle_inputs']:checked(bundle/row['relative_path'],row)\n parent=a.parent_jar or pathlib.Path(spec['parent_jar']['path']);android=a.android_jar or pathlib.Path(spec['android_jar']['path'])\n jdk=a.jdk or pathlib.Path(spec['jdk_root'])\n checked(parent,spec['parent_jar']);checked(android,spec['android_jar'])\n for row in spec['jdk_inputs']:checked(jdk/row['relative_path'],row)\n out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)\n classes=out/'compiled';tools=out/'tools';fixture=out/'fixtures';empty=out/'empty-sourcepath';overlay=out/'overlay'\n for d in (classes,tools,fixture,empty,overlay):d.mkdir()\n commands=[]\n def run(label,argv):\n  p=subprocess.run([str(x)for x in argv],stdin=subprocess.DEVNULL,capture_output=True,timeout=120)\n  stdout=out/(label+'.stdout');stderr=out/(label+'.stderr');stdout.write_bytes(p.stdout);stderr.write_bytes(p.stderr)\n  commands.append({'argv':[str(x)for x in argv],'exit_code':p.returncode,'stdout':pin(stdout),'stderr':pin(stderr)})\n  if p.returncode:raise RuntimeError(label+' failed; see '+str(stderr))\n  return p.stdout\n source=bundle/'source';cp=str(parent)+':'+str(android)\n exports=['--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED','--add-exports=java.base/jdk.internal.org.objectweb.asm.util=ALL-UNNAMED']\n run('compile-production',[jdk/'bin/javac','-source','8','-target','8','-Xlint:-options','-Werror','-implicit:none','-sourcepath',empty,'-cp',cp,'-d',classes,source/'PublicDormantRecentRead.java'])\n run('compile-merge',[jdk/'bin/javac',*exports,'-d',tools,source/'MergeScopeDiscovery.java'])\n name='org/trillionnium/hepta/background/PublicDormantRecentRead.class'\n with zipfile.ZipFile(parent)as z:original=z.read(name)\n old=out/'actual032-PublicDormantRecentRead.class';old.write_bytes(original)\n merged=overlay/name;merged.parent.mkdir(parents=True)\n proof=json.loads(run('merge',[jdk/'bin/java',*exports,'-cp',tools,'MergeScopeDiscovery',old,classes/name,merged]))\n checked(merged,spec['merged_class'])\n if proof['unchanged_old_methods']!=39 or len(proof['changed_methods'])!=2 or not proof['exact_reverse_of_two_call_redirects']:raise ValueError('Method preservation')\n donor=out/'hepta033-scope-discovery-donor.jar'\n info=zipfile.ZipInfo(name,(2027,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16\n with zipfile.ZipFile(donor,'w')as z:z.writestr(info,merged.read_bytes())\n checked(donor,spec['donor_jar'])\n fixturecp=str(overlay)+':'+cp\n run('compile-fixtures',[jdk/'bin/javac','-source','8','-target','8','-Xlint:-options','-Werror','-cp',fixturecp,'-d',fixture,\n   bundle/'tests/ScopeContextProbe.java',bundle/'tests/ScopeDiscoveryRegression.java'])\n arguments=[bundle/'fixtures/target-wire.txt']\n for n in range(1,4):arguments.extend([bundle/('fixtures/recents-'+str(n)+'.txt'),bundle/('fixtures/activities-'+str(n)+'.txt')])\n data=run('regression',[jdk/'bin/java','-Xverify:all','-cp',str(fixture)+':'+fixturecp,'org.trillionnium.hepta.background.ScopeDiscoveryRegression',*arguments])\n summary=json.loads(data)\n if summary['checks']!=29 or summary['expected_refusals']!=20 or summary['complete_phone_or_retained_reader_qualification']is not False:raise ValueError('Regression contract')\n result={'schema':'hepta.selected-history-scope-reproduction.v1','passed':True,'phone_operations':0,\n 'parent_jar':pin(parent),'merged_class':pin(merged),'donor_jar':pin(donor),'method_proof':proof,'summary':summary,\n 'commands':commands,'limitations':['HOST fixtures do not supply a real retained-reader observation or phone authority.','Complete live end-to-end qualification remains required.']}\n p=out/'RESULT.json';p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\\n')\n print(json.dumps({'result':pin(p),'summary':summary,'donor_jar':pin(donor)},ensure_ascii=False))\nif __name__=='__main__':main()\n"
import pathlib,json,hashlib,subprocess,zipfile,tarfile,shutil,os
root=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1');out=root/'delivery033-r1';out.mkdir(exist_ok=False)
def ref(p):b=p.read_bytes();return{'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(rel,b):p=out/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b);return ref(p)
def copy(p,rel):return put(rel,p.read_bytes())
build=root/'scope-discovery-fix-r1/RESULT.json';qualification=root/'scope-regression-r2/RESULT.json'
assert ref(build)['sha256']=='ea926a7b38adf4a5c7ee3af4196fd4337f549f0fea8075402dd35abd29024686'
assert ref(qualification)['sha256']=='5838b51003378f93b8dabb50b00d8afb704e48ae943c6c71941dd52bcf250284'
b=json.loads(build.read_text());q=json.loads(qualification.read_text());assert q['passed']and q['summary']['checks']==29 and q['summary']['expected_refusals']==20
candidate=pathlib.Path(b['candidate_jar']['path']);parent=pathlib.Path(b['parent_jar']['path'])
assert ref(candidate)==b['candidate_jar']and ref(parent)==b['parent_jar']
name='org/trillionnium/hepta/background/PublicDormantRecentRead.class'
with zipfile.ZipFile(parent)as a,zipfile.ZipFile(candidate)as z:
 assert a.namelist()==z.namelist();changed=[n for n in a.namelist()if a.read(n)!=z.read(n)]
 assert changed==[name];classdata=z.read(name);preserved=len(a.namelist())-1
donor=out/'hepta033-scope-discovery-donor.jar'
info=zipfile.ZipInfo(name,(2027,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
with zipfile.ZipFile(donor,'w')as z:z.writestr(info,classdata)
source=root/'scope-discovery-fix-r1/source'
for p in sorted(source.iterdir()):copy(p,'source/'+p.name)
copy(root/'scope-context-probe-r2/ScopeContextProbe.java','tests/ScopeContextProbe.java')
copy(root/'scope-regression-r2/ScopeDiscoveryRegression.java','tests/ScopeDiscoveryRegression.java')
copy(root/'scope-context-probe-r2/target-wire.txt','fixtures/target-wire.txt')
for n,f in enumerate(q['fixtures'],1):
 for key,label in [('recents','recents'),('activities','activities')]:
  p=pathlib.Path(f[key]['path']);assert ref(p)==f[key];copy(p,'fixtures/'+label+'-'+str(n)+'.txt')
for p,rel in [
 (build,'evidence/BUILD-RESULT.json'),(qualification,'evidence/HOST-REGRESSION-RESULT.json'),
 (root/'scope-discovery-fix-r1/METHOD-PROOF.json','evidence/METHOD-PROOF.json'),
 (root/'scope-regression-r2/CALLER-BINDING.json','evidence/CALLER-BINDING.json'),
 (root/'scope-context-probe-r2/RESULT.json','evidence/ORIGINAL-BASELINE-RESULT.json'),
 (root/'scope-context-activities-r1/RESULT.json','evidence/ACTIVITIES-FIXTURE-RESULT.json'),
 (root/'caller-audit-r1/RESULT.json','evidence/ACTUAL032-CALLER-AUDIT.json'),
 (root/'caller-audit-r1/TARGET-SNAPSHOT-CALLERS.json','evidence/ACTUAL032-UPSTREAM-METHODS.json'),
 (root/'build_scope_discovery_r1.py','historical/build_scope_discovery_r1.py'),
 (root/'qualify_scope_discovery_r2.py','historical/qualify_scope_discovery_r2.py')]:copy(p,rel)
for stem in ['scope-discovery-fix-r1','scope-regression-r2','scope-context-probe-r2']:
 for p in (root/stem).iterdir():
  if p.suffix in ('.stdout','.stderr'):copy(p,'evidence/commands/'+stem+'/'+p.name)
put('README.md',README.encode());put('REPRODUCE.py',REPRODUCER.encode())
android=pathlib.Path(json.loads((root/'candidate-probe-r1/RESULT.json').read_text())['android_jar']['path'])
jdk=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk')
bundle_inputs=[]
for rel in ['source/PublicDormantRecentRead.java','source/MergeScopeDiscovery.java','tests/ScopeContextProbe.java','tests/ScopeDiscoveryRegression.java','fixtures/target-wire.txt']+[v+'-'+str(n)+'.txt'for n in range(1,4)for v in ['fixtures/recents','fixtures/activities']]:
 row=ref(out/rel);row['relative_path']=rel;bundle_inputs.append(row)
jdk_inputs=[]
for rel in ['bin/java','bin/javac','lib/modules','release']:
 row=ref(jdk/rel);row['relative_path']=rel;jdk_inputs.append(row)
spec={'parent_jar':ref(parent),'android_jar':ref(android),'jdk_root':str(jdk),'jdk_inputs':jdk_inputs,'bundle_inputs':bundle_inputs,
 'merged_class':{'bytes':len(classdata),'sha256':hashlib.sha256(classdata).hexdigest()},'donor_jar':ref(donor)}
put('REPRODUCTION-INPUTS.json',(json.dumps(spec,indent=2)+'\n').encode())
repro=root/'reproduction033-r1'
p=subprocess.run(['python3',str(out/'REPRODUCE.py'),'--out',str(repro)],stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
put('evidence/reproduce.stdout',p.stdout);put('evidence/reproduce.stderr',p.stderr)
assert p.returncode==0,p.stderr.decode()
rr=json.loads((repro/'RESULT.json').read_text());assert rr['passed'] and rr['summary']['checks']==29
for f in repro.iterdir():
 if f.suffix in ('.json','.stdout','.stderr'):copy(f,'evidence/reproduction/'+f.name)
delivery={'schema':'hepta.functional033.selected-history-scope-donor.v1','passed':True,'phone_operations':0,'phone_qualification':False,'installed':False,
 'candidate_version_code':568766033,'candidate_version_name':'0.568766033.0-hcsn-local-bg','scope':'FUNCTIONAL_SELECTED_HISTORY_SCOPE_DISCOVERY',
 'parent_jar':ref(parent),'candidate_jar':ref(candidate),'donor_jar':ref(donor),'class_entry':name,'class_pin':spec['merged_class'],
 'changed_entries':changed,'unchanged_jar_entries':preserved,'modified_existing_methods':2,'unchanged_existing_methods':39,'added_private_methods':1,
 'method_proof':ref(out/'evidence/METHOD-PROOF.json'),'host_regression':ref(qualification),'caller_binding':ref(root/'scope-regression-r2/CALLER-BINDING.json'),
 'source_patch':ref(out/'source/scope-discovery.patch'),'helper_source':ref(out/'source/ScopeDiscoveryHelper.java.inc'),'reproduction_result':ref(repro/'RESULT.json'),
 'strict_home_history_and_final_fence_unchanged':True,'new_owner_or_action_or_cleanup_authority':False,
 'complete_retained_reader_inputs_fabricated':False,'original_deadlines_preserved':True,
 'dependencies':ref(out/'REPRODUCTION-INPUTS.json'),'limitations':q['limitations'],
 'old_failed_fixture_preserved':{'path':str(root/'scope-regression-r1/RESULT.json'),'note':'HOST empty-root fixture rejected by original Snapshot constructor; r2 uses a nonempty tree with the target leaf absent.'}}
put('DELIVERY.json',(json.dumps(delivery,ensure_ascii=False,indent=2)+'\n').encode())
files=[]
for f in sorted(out.rglob('*')):
 if f.is_file():
  row=ref(f);row['relative_path']=str(f.relative_to(out));files.append(row)
manifest={'schema':'hepta.functional033.scope-source-evidence-manifest.v1','files':files,'file_count':len(files),'phone_operations':0}
put('MANIFEST.json',(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
archive=root/'hepta033-scope-discovery-source-evidence-r1.tar.xz'
with tarfile.open(archive,'w:xz')as tf:tf.add(out,arcname='hepta033-scope-discovery',recursive=True)
final={'schema':'hepta.functional033.scope-publication-delivery.v1','passed':True,'archive':ref(archive),'manifest':ref(out/'MANIFEST.json'),
 'delivery':ref(out/'DELIVERY.json'),'donor_jar':ref(donor),'reproduction_result':ref(repro/'RESULT.json'),'file_count':len(files)+1,
 'phone_operations':0,'phone_qualification':False,'installed':False}
path=root/'FINAL033-DELIVERY.json';path.write_text(json.dumps(final,indent=2)+'\n')
print(json.dumps({'final_ref':ref(path),'delivery':final},ensure_ascii=False))
