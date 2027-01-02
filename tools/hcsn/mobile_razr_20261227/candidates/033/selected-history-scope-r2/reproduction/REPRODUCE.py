#!/usr/bin/env python3
"""Rebuild the one-class scope donor and repeat its bounded HOST regression.
No adb, device, signing, network, installation or repository mutation.
Inputs called Binder, clock and retained-reader in tests are explicitly HOST fixtures.
"""
import argparse,hashlib,json,pathlib,subprocess,zipfile
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def checked(p,expected):
 actual=pin(p)
 if any(actual[k]!=expected[k]for k in ('bytes','sha256')):raise ValueError('Input identity mismatch: '+str(p))
 return actual
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',type=pathlib.Path,required=True)
 ap.add_argument('--parent-jar',type=pathlib.Path);ap.add_argument('--android-jar',type=pathlib.Path);ap.add_argument('--jdk',type=pathlib.Path)
 a=ap.parse_args();bundle=pathlib.Path(__file__).resolve().parent
 spec=json.loads((bundle/'REPRODUCTION-INPUTS.json').read_text())
 for row in spec['bundle_inputs']:checked(bundle/row['relative_path'],row)
 parent=a.parent_jar or pathlib.Path(spec['parent_jar']['path']);android=a.android_jar or pathlib.Path(spec['android_jar']['path'])
 jdk=a.jdk or pathlib.Path(spec['jdk_root'])
 checked(parent,spec['parent_jar']);checked(android,spec['android_jar'])
 for row in spec['jdk_inputs']:checked(jdk/row['relative_path'],row)
 out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
 classes=out/'compiled';tools=out/'tools';fixture=out/'fixtures';empty=out/'empty-sourcepath';overlay=out/'overlay'
 for d in (classes,tools,fixture,empty,overlay):d.mkdir()
 commands=[]
 def run(label,argv):
  p=subprocess.run([str(x)for x in argv],stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  stdout=out/(label+'.stdout');stderr=out/(label+'.stderr');stdout.write_bytes(p.stdout);stderr.write_bytes(p.stderr)
  commands.append({'argv':[str(x)for x in argv],'exit_code':p.returncode,'stdout':pin(stdout),'stderr':pin(stderr)})
  if p.returncode:raise RuntimeError(label+' failed; see '+str(stderr))
  return p.stdout
 source=bundle/'source';cp=str(parent)+':'+str(android)
 exports=['--add-exports=java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports=java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED','--add-exports=java.base/jdk.internal.org.objectweb.asm.util=ALL-UNNAMED']
 run('compile-production',[jdk/'bin/javac','-source','8','-target','8','-Xlint:-options','-Werror','-implicit:none','-sourcepath',empty,'-cp',cp,'-d',classes,source/'PublicDormantRecentRead.java'])
 run('compile-merge',[jdk/'bin/javac',*exports,'-d',tools,source/'MergeScopeDiscovery.java'])
 name='org/trillionnium/hepta/background/PublicDormantRecentRead.class'
 with zipfile.ZipFile(parent)as z:original=z.read(name)
 old=out/'actual032-PublicDormantRecentRead.class';old.write_bytes(original)
 merged=overlay/name;merged.parent.mkdir(parents=True)
 proof=json.loads(run('merge',[jdk/'bin/java',*exports,'-cp',tools,'MergeScopeDiscovery',old,classes/name,merged]))
 checked(merged,spec['merged_class'])
 if proof['unchanged_old_methods']!=39 or len(proof['changed_methods'])!=2 or not proof['exact_reverse_of_two_call_redirects']:raise ValueError('Method preservation')
 donor=out/'hepta033-scope-discovery-donor.jar'
 info=zipfile.ZipInfo(name,(2027,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
 with zipfile.ZipFile(donor,'w')as z:z.writestr(info,merged.read_bytes())
 checked(donor,spec['donor_jar'])
 fixturecp=str(overlay)+':'+cp
 run('compile-fixtures',[jdk/'bin/javac','-source','8','-target','8','-Xlint:-options','-Werror','-cp',fixturecp,'-d',fixture,
   bundle/'tests/ScopeContextProbe.java',bundle/'tests/ScopeDiscoveryRegression.java'])
 arguments=[bundle/'fixtures/target-wire.txt']
 for n in range(1,4):arguments.extend([bundle/('fixtures/recents-'+str(n)+'.txt'),bundle/('fixtures/activities-'+str(n)+'.txt')])
 data=run('regression',[jdk/'bin/java','-Xverify:all','-cp',str(fixture)+':'+fixturecp,'org.trillionnium.hepta.background.ScopeDiscoveryRegression',*arguments])
 summary=json.loads(data)
 if summary['checks']!=29 or summary['expected_refusals']!=20 or summary['complete_phone_or_retained_reader_qualification']is not False:raise ValueError('Regression contract')
 result={'schema':'hepta.selected-history-scope-reproduction.v1','passed':True,'phone_operations':0,
 'parent_jar':pin(parent),'merged_class':pin(merged),'donor_jar':pin(donor),'method_proof':proof,'summary':summary,
 'commands':commands,'limitations':['HOST fixtures do not supply a real retained-reader observation or phone authority.','Complete live end-to-end qualification remains required.']}
 p=out/'RESULT.json';p.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'result':pin(p),'summary':summary,'donor_jar':pin(donor)},ensure_ascii=False))
if __name__=='__main__':main()
