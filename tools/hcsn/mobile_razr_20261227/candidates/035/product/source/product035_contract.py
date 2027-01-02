"""Actual034 successor: framework window identity, pre-native HCSN recovery, and typed nullable foreign activity observation."""
import copy,hashlib,json,types,base64,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
TASK=ROOT/'product035-r1'
LAUNCH=ROOT/'launch035-r1'
REC=Path('/home/qq/hepta-razr-7981e29f-production035-r1/recovery-r1')
FENCE=REC.parent/'nullable-fence035-r2'
VERSION=568766035
VERSION_NAME='0.568766035.0-hcsn-local-bg'
SCOPE='ACTUAL034_FRAMEWORK_WINDOW_PRE_NATIVE_HCSN_RECOVERY_AND_TYPED_NULLABLE_FOREIGN_ACTIVITY'
REPLACEMENTS={'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}
PARENT_CONTRACT=ROOT/'source-r1/product034_contract.py'
PARENT_CONTRACT_SHA='f60ee9c8be4dcd84d697857802839cb03151383cf53578c65fb73c09fb70d35e'
PARENT_GATE=ROOT/'source-gate-r1/controller_factory_functional_gate034.py'
PARENT_GATE_SHA='89e7bb9be0540c42108ca95d568f393a6157d92e99e14a0b3a5961a37235a1c6'
COMPOSITION=LAUNCH/'composition-r2/RESULT.json'
COMPOSITION_SHA='f767f5ec763d9a683714742275d424956f0fa3747c4e70cf8c5451d2176883e6'
CANDIDATE_JAR=LAUNCH/'composition-r2/hepta-035-classes.jar'
CANDIDATE_SHA='45699b1ccb7c2e313391f63f94c217a54fa7422367b71c079456cf95e538f582'
METHOD_SHA='e1cec7aca7f5122ee422a59e8c080f01a101335285557061602bbf1054547943'
DONORS=json.loads("[{\"name\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence.class\",\"sha256\":\"42ce723479d66ecd257ecceaa8e6b8ec102d70a881c453f239a7d8bbfbf8bf23\",\"old_sha256\":null},{\"name\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$1.class\",\"sha256\":\"d68a0060325c1cbc1edf4295bf12d613fa14460f1511b4c074fdade2044303f7\",\"old_sha256\":\"d68a0060325c1cbc1edf4295bf12d613fa14460f1511b4c074fdade2044303f7\"},{\"name\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$Originals.class\",\"sha256\":\"165b9db55b23f4a814210814a0bf1872394c4a1078dc90712820912001080a99\",\"old_sha256\":\"165b9db55b23f4a814210814a0bf1872394c4a1078dc90712820912001080a99\"},{\"name\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$Recognition.class\",\"sha256\":\"45b4707045f0ba7161f00afd3cdbc40fd50385c015f161197cf4f48fb144fab7\",\"old_sha256\":\"f08880746a0016108bd6c4a5dfeb5c49cf93fceb20ff2c1bca04dd0b0b6a3d45\"},{\"name\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin.class\",\"sha256\":\"2c6d6e66fe0eda1fc6525ab2c93e6c2fb807a20e22c4bc0da197fca60e5575e6\",\"old_sha256\":\"62336569b42a8e81a014d8654821a22b03c1ef31faeaf440a69b364cfd7ffe94\"},{\"name\":\"org/trillionnium/hepta/background/GeneralAppRecoveryMain.class\",\"sha256\":\"164b0e4ec124d94859a2532c70774252410f45de2915dfd9f4a13a9c058e7675\",\"old_sha256\":\"2ddf1406e37879f94a05893ef00f6fbbf949202ad27b140bf8d81b6a7910b12f\"},{\"name\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity$PersonalWindow.class\",\"sha256\":\"3de2d7dcc338274aee9a6f4017c590777f861e90c11ff118c133e4767aa02273\",\"old_sha256\":null},{\"name\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity$SnapshotReference.class\",\"sha256\":\"6292ebf3389fe3fd84593d6f229007c0fac6b99c92b913746fac5c300c2b1dc0\",\"old_sha256\":null},{\"name\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity.class\",\"sha256\":\"de737863b21487c3eca95f4503cb658b29d030ecdc37b10e3d5b9a97a52ce35b\",\"old_sha256\":null},{\"name\":\"org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence.class\",\"sha256\":\"993a31a933ecca1082b9a12394d7d4509207737681f0bf811a6322769d2cf327\",\"old_sha256\":\"1398b4cab78c15ca8b7334bcc3092171dd64c146868ce0319f1ac6aaf027ff36\"},{\"name\":\"org/trillionnium/hepta/background/PublicRetiredForeignWindows.class\",\"sha256\":\"52d404d61ed7db8dfb28fbea1d940c0ac46b7c6ded3055325356d2ea5459a175\",\"old_sha256\":\"1f8ff206e9bad97c628ac82bb28e0179df408cbe8bdc10368dd7161cd1a851d7\"},{\"name\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient$Capture.class\",\"sha256\":\"acc1d79413e5c9b51d00b500a27fc9f1900d95f4764f57b4d3ec5968aa0fc6f1\",\"old_sha256\":\"d29544a000f2ea86c9ca6a167f5edf8f08d7c03078039ebe672593a2731625ca\"},{\"name\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient.class\",\"sha256\":\"0f85399e9fb4fbbc8ebb6616a6f13c62ef0151b181bcf914c3480b628367e279\",\"old_sha256\":\"d0937aabd831fa52627bc8333156a8eac256f6ddc2b12f7e3d4ea838f660b385\"}]")
APPROVED_METHODS=json.loads("{\"changed\":[{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"<clinit>()V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"bound(Ljava/lang/String;)I\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"capture(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;IJLorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$Originals;)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin;\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"read([BLorg/trillionnium/hepta/background/GeneralAppContract$Lease;IJLorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$Originals;)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin;\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"recognize(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;[B)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin$Recognition;\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"requireBroker([BLorg/trillionnium/hepta/background/GeneralAppContract$Lease;J)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"requireModel(Lorg/json/JSONObject;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppRecoveryMain\",\"method\":\"neverOrigin(Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Ljava/lang/String;Ljava/lang/String;IIJ)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence\",\"method\":\"requireOmittedProfileActivityProcesses(Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentRecord;Ljava/lang/String;Ljava/lang/String;Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentCensus;Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$Hierarchy;)V\"},{\"owner\":\"org/trillionnium/hepta/background/PublicRetiredForeignWindows\",\"method\":\"windows(Ljava/lang/String;Ljava/util/Set;)Lorg/trillionnium/hepta/background/PublicRetiredForeignWindows$Windows;\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"recover(Landroid/content/Context;Lorg/trillionnium/hepta/local/GeneralAppSession$RecoveryPermit;)Z\"}],\"added\":[{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"<init>()V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"candidate(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;)Z\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"eq(Lorg/json/JSONObject;Ljava/lang/String;Ljava/lang/String;)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"require(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Lorg/json/JSONObject;Lorg/json/JSONObject;[B[BJ)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"requireConfiguration(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;[B[B)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"requireTuple(Lorg/json/JSONObject;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;)V\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppHcsnPreNativeEvidence\",\"method\":\"workerGeneration(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;)Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin\",\"method\":\"originalNames(Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;)[Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppRecoveryMain\",\"method\":\"lambda$neverOrigin$6(Ljava/io/File;Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;IJLjava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/background/GeneralAppRecoveryMain\",\"method\":\"neverOriginal(Ljava/io/File;Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Ljava/lang/String;IIJ)[B\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"<init>(Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentRecord;Lorg/trillionnium/hepta/background/ProfileTargetForeground$Activity;Ljava/lang/String;Ljava/util/List;Ljava/util/List;)V\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"activityBody(Ljava/lang/String;Lorg/trillionnium/hepta/background/ProfileTargetForeground$Activity;)[Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"checked(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"componentOf(Ljava/lang/String;)Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"displayAt(Ljava/lang/String;IZ)I\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"field(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"matches(Ljava/lang/String;Ljava/lang/String;)Ljava/util/List;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"need(ZLjava/lang/String;)V\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"number(Ljava/lang/String;)I\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"observe(Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentRecord;Lorg/trillionnium/hepta/background/ProfileTargetForeground$Activity;Ljava/util/Map;Ljava/lang/String;[Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Lorg/trillionnium/hepta/background/PublicForeignNullableActivity;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"one(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)Ljava/util/regex/Matcher;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"packageOf(Ljava/lang/String;)Ljava/lang/String;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"snapshots(Ljava/lang/String;Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentRecord;Ljava/lang/String;)Ljava/util/List;\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity\",\"method\":\"taskHeader(Lorg/trillionnium/hepta/background/PublicOwnGroupPhysicalFence$RecentRecord;Ljava/lang/String;IZ)V\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity$PersonalWindow\",\"method\":\"<init>(ILjava/lang/String;)V\"},{\"owner\":\"org/trillionnium/hepta/background/PublicForeignNullableActivity$SnapshotReference\",\"method\":\"<init>(IILjava/lang/String;)V\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"lambda$neverOrigin$3(Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Ljava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"lambda$recover$2(Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Ljava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"neverOrigin(Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;I)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin;\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"neverOriginal(Ljava/io/File;Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;Ljava/lang/String;I)[B\"}],\"removed\":[{\"owner\":\"org/trillionnium/hepta/background/GeneralAppRecoveryMain\",\"method\":\"lambda$neverOrigin$6(Ljava/io/File;IJLjava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"lambda$neverOrigin$3(Ljava/io/File;Ljava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"lambda$recover$2(Ljava/io/File;Ljava/lang/String;I)[B\"},{\"owner\":\"org/trillionnium/hepta/local/GeneralAppRecoveryClient\",\"method\":\"neverOrigin(Ljava/io/File;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;I)Lorg/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin;\"}],\"unchanged\":188}")
TARGETS={r['name']for r in DONORS if r['old_sha256']is not None and r['old_sha256']!=r['sha256']}
ADDED={r['name']for r in DONORS if r['old_sha256']is None}
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def ref(row):return {k:row[k]for k in ('path','bytes','sha256')}
def load(path,digest,name):
 raw=path.read_bytes();need(path.resolve(strict=True)==path and sha(raw)==digest,'SOURCE_PIN '+str(path))
 m=types.ModuleType(name);m.__file__=str(path);exec(compile(raw,str(path),'exec'),m.__dict__)
 need(path.read_bytes()==raw,'SOURCE_CHANGED');return m
q034=load(PARENT_CONTRACT,PARENT_CONTRACT_SHA,'unchanged034_contract')
BUILDER027=q034.BUILDER027
BUILDER027_SHA=q034.BUILDER027_SHA
CERT=q034.CERT
normalize_manifest_tree=q034.normalize_manifest_tree
def method_inventory(raw):
 classes={};methods={};metadata={}
 for line in raw.decode().splitlines():
  p=line.split('\t')
  if p[0]=='CLASS':
   need(len(p)==3 and p[1]not in classes,'CLASS_RECORD');classes[p[1]]=p[2]
  elif p[0]=='CLASSMETA':
   need(len(p)==4 and p[1]not in metadata,'CLASSMETA_RECORD');b=base64.b64decode(p[3],validate=True);need(sha(b)==p[2],'META_DIGEST');metadata[p[1]]=b
  elif p[0]=='METHOD':
   need(len(p)==5,'METHOD_RECORD');key=(p[1],p[2]);need(key not in methods,'METHOD_UNIQUE');b=base64.b64decode(p[4],validate=True);need(sha(b)==p[3],'METHOD_DIGEST');methods[key]=b
  else:raise RuntimeError('UNEXPECTED_INSPECTOR_RECORD')
 return classes,methods,metadata
def qualify_methods(before_raw,after_raw,parent,candidate):
 bc,bm,bmeta=method_inventory(before_raw);ac,am,ameta=method_inventory(after_raw)
 all_names={r['name']for r in DONORS}
 need(bc=={n[:-6]:sha(parent[n])for n in all_names if n in parent}
      and ac=={n[:-6]:sha(candidate[n])for n in all_names},'EXACT_INSPECTED_CLASS_IDENTITIES')
 sets={}
 sets['changed']={(c,m)for c,m in bm.keys()&am.keys()if bm[c,m]!=am[c,m]}
 sets['added']=set(am)-set(bm);sets['removed']=set(bm)-set(am)
 for name,actual in sets.items():
  expected={(r['owner'],r['method'])for r in APPROVED_METHODS[name]}
  need(actual==expected,'EXACT_METHOD_DELTA_'+name)
 unchanged=sum(k in am and am[k]==v for k,v in bm.items())
 need(unchanged==188 and len(sets['changed'])==11 and len(sets['added'])==30 and len(sets['removed'])==4,'FIXED_METHOD_COUNTS')
 for k in sets['changed']:need(bm[k].split(b'\n',2)[:2]==am[k].split(b'\n',2)[:2],'EXISTING_METHOD_ACCESS_AND_DESCRIPTOR')
 for k in sets['removed']:
  need(int(bm[k].split(b'\n',1)[0])&15==10,'ONLY_PRIVATE_STATIC_SIGNATURE_MIGRATIONS')
  replacements=[x for x in sets['added']if x[0]==k[0]and x[1].split('(',1)[0]==k[1].split('(',1)[0]]
  need(len(replacements)==1 and int(am[replacements[0]].split(b'\n',1)[0])&15==10,'EXACT_PRIVATE_STATIC_REPLACEMENT')
 changed_meta={k for k in bmeta if bmeta[k]!=ameta[k]}
 owner='org/trillionnium/hepta/background/GeneralAppNeverEffectiveOrigin'
 need(changed_meta=={owner},'EXISTING_CLASS_METADATA_PRESERVED')
 before=bmeta[owner].decode();after=ameta[owner].decode()
 additions=[
  '  // access flags 0x19\n  public final static Ljava/lang/String; HCSN_SCHEMA = "hepta.general-app-hcsn-pre-native-wm-failure-origin.v1"\n\n',
  '  // access flags 0x1A\n  private final static [Ljava/lang/String; HCSN_FILES\n\n']
 for addition in additions:
  need(after.count(addition)==1,'EXACT_RECOVERY_METADATA_ADDITION');after=after.replace(addition,'')
 need(after==before,'NO_OTHER_CLASS_METADATA_DELTA')
 return {'schema':'hepta035.exact-method-and-metadata-qualification.v1','passed':True,
  'unchanged_existing_methods':unchanged,'modified_existing_methods':11,'added_methods':30,
  'new_class_methods':23,'added_methods_existing_classes':7,'removed_private_static_migrated_signatures':4,
  'public_or_protected_methods_removed':0,'class_metadata_additions':['HCSN_SCHEMA','HCSN_FILES'],
  'method_delta':APPROVED_METHODS,'all_other_class_metadata_preserved':True,'phone_operations':0}

def manifest035(raw):
 old=ET.fromstring(raw);ns='{http://schemas.android.com/apk/res/android}'
 need(old.get(ns+'versionCode')=='568766034'and old.get(ns+'versionName')=='0.568766034.0-hcsn-local-bg','ACTUAL034_MANIFEST')
 text=raw.decode()
 for a,b in [('android:versionCode="568766034"','android:versionCode="568766035"'),('android:versionName="0.568766034.0-hcsn-local-bg"','android:versionName="'+VERSION_NAME+'"')]:
  need(text.count(a)==1,'ONE_MANIFEST_VERSION_LITERAL');text=text.replace(a,b)
 fresh=ET.fromstring(text)
 for key in ('versionCode','versionName'):fresh.set(ns+key,old.get(ns+key))
 need(ET.tostring(fresh)==ET.tostring(old),'MANIFEST_ONLY_TWO_VERSION_CHANGES')
 return text.encode()
def preflight(p,inputs):
 inputs.check(p.file_id(Path(__file__).resolve()))
 inputs.read({'path':str(PARENT_CONTRACT),'sha256':PARENT_CONTRACT_SHA})
 inputs.read({'path':str(PARENT_GATE),'sha256':PARENT_GATE_SHA})
 gate=load(PARENT_GATE,PARENT_GATE_SHA,'unchanged034_signed_parent_gate')
 proof=gate.verify_actual034(copy.deepcopy(gate.EXPECTED))
 need(proof['passed']is True and proof['product']['version_code']==568766034,'ACTUAL034_PARENT_PROOF')
 f=q034.preflight(p,inputs)
 parent=p.parse(inputs.read(gate.EXPECTED['build_result']))
 signed=inputs.read(gate.EXPECTED['signed_apk'],512*1024*1024)
 all_payloads=p.zip_items(signed)
 signatures=sorted(n for n in all_payloads if q034.original.signature_member(n))
 base={n:b for n,b in all_payloads.items()if n not in signatures}
 need(len(base)==54 and base==p.zip_items(inputs.read(parent['apk'],512*1024*1024)),'PARENT034_SIGNED_UNSIGNED_PAYLOAD_EQUALITY')
 classes=p.zip_items(inputs.read(parent['compiled_jar'],32*1024*1024))
 need(len(classes)==2850 and parent['compiled_jar']['sha256']=='d2328b8ec6014b6e0eb4236f419c7c7837f3831e352e5cf0e2c7f246036ebaba','PARENT034_CLASS_IDENTITY')
 composition=p.parse(inputs.read({'path':str(COMPOSITION),'sha256':COMPOSITION_SHA}))
 need(composition['passed']is True and composition['phone_calls']==0 and composition['signed']is False
      and composition['installed']is False and composition['parent']==ref(parent['compiled_jar']),'QUALIFIED_DISJOINT_COMPOSITION')
 jar_ref=ref(composition['compiled_jar'])
 need(jar_ref['path']==str(CANDIDATE_JAR)and jar_ref['sha256']==CANDIDATE_SHA,'FIXED_COMPOSED_JAR')
 candidate=p.zip_items(inputs.read(jar_ref,32*1024*1024))
 need(set(candidate)==set(classes)|ADDED and len(candidate)==2854
      and {n for n in classes if classes[n]!=candidate[n]}==TARGETS
      and len(TARGETS)==7 and len(ADDED)==4,'EXACT_SEVEN_REPLACEMENTS_FOUR_ADDITIONS')
 for row in DONORS:
  name=row['name'];need(sha(candidate[name])==row['sha256'],'DONOR_CLASS')
  need((sha(classes[name])if name in classes else None)==row['old_sha256'],'DONOR_PARENT_CLASS')
 need(sha(candidate[q034.MAIN])==q034.HIA_MAIN_SHA,'ORIGINAL034_HIA_MAIN_PRESERVED')
 for name in q034.ADDED:need(candidate[name]==classes[name],'ORIGINAL_HIA_CLASS_PRESERVED')
 refs={'composition':ref(p.file_id(COMPOSITION))}
 for name in ('recovery_product_result','recovery_host_result','launch_result','nullable_build_result','nullable_host_result'):
  refs[name]=ref(composition[name]);inputs.check(refs[name])
 recovery=p.parse(inputs.read(refs['recovery_product_result']))
 launch=p.parse(inputs.read(refs['launch_result']))
 need(recovery['passed']is True and launch['passed']is True,'SUCCESSFUL_DONOR_RECEIPTS')
 sources=[]
 for row in recovery['sources']+[launch['source'],launch['test_source']]:
  inputs.check(row);sources.append(ref(row))
 nullable=p.parse(inputs.read(refs['nullable_build_result']))
 nullable_host=p.parse(inputs.read(refs['nullable_host_result']))
 need(nullable['passed']is True and nullable_host['passed']is True
      and nullable['phone_calls']==0 and nullable_host['phone_calls']==0,'QUALIFIED_NULLABLE_HOST_DONOR')
 inputs.check(nullable['jar'])
 for row in nullable['sources']+[nullable_host['inputs'][0]]:
  inputs.check(row);sources.append(ref(row))
 for row in nullable['inputs']+nullable_host['inputs']:inputs.check(row)
 source_pins=[
  (LAUNCH/'code-r2/compose035.py','6fd9e017936a07860f9286e77532e89887840f794e27fc62874cc9eb808a76e0'),
  (LAUNCH/'code-r2/LifecycleBytecodeAudit035.java','6b63c422214d2b6914cd7f63a72c00a7edf0c947454a1236a241dcad0ccc9c83'),
  (LAUNCH/'code/prepare_launch035.py','62c7600ea859ce14e7496c891de9f3bbeefcaedf0a3cfc086c550fca91ae172f'),
  (FENCE/'tools/NullableFence035Overlay.java','d8b199405688b443c7a1963ef6628780bf0a90da0e7120221579e2e4f4bb0185')]
 for path,digest in source_pins:
  inputs.read({'path':str(path),'sha256':digest});sources.append(ref(p.file_id(path)))
 commands=composition['commands']
 need([c['label']for c in commands]==['compile-inspector','inspect-before','inspect-after','merged-launch-replay','merged-recovery-replay','merged-nullable-baseline','merged-nullable-candidate'],'SEVEN_COMPOSITION_COMMANDS')
 streams={}
 for c in commands:
  need(c['exit_code']==0,'SUCCESSFUL_COMPOSITION_COMMAND')
  for which in ('stdout','stderr'):
   raw=inputs.read(c[which],16*1024*1024)
   if which=='stdout':streams[c['label']]=raw
 method=qualify_methods(streams['inspect-before'],streams['inspect-after'],classes,candidate)
 raw=inputs.read(composition['method_delta'])
 need(sha(raw)==METHOD_SHA,'INDEPENDENT_METHOD_DELTA_REF')
 recorded=p.parse(raw)
 need(all(recorded[k]==APPROVED_METHODS[k]for k in ('changed','added','removed','unchanged')),'RECORDED_METHOD_DELTA_REPLAY')
 need(b'RESULT|21|17|phone_operations=0|fixture_authority=false' in streams['merged-launch-replay'],'COMBINED_LAUNCH_REPLAY')
 rr=p.parse(streams['merged-recovery-replay'])
 need(rr['passed']is True and rr['actual_n1_origin_accepted']is True
      and len(rr['negative_cases'])==16 and all(v['rejected']is True for v in rr['negative_cases'])
      and rr['phone_calls']==0 and rr['current_absence_proved']is False
      and rr['historical_business_success_claimed']is False,'COMBINED_RECOVERY_REPLAY')
 for mode in ('baseline','candidate'):
  original_command=next(row for row in nullable_host['commands']if row['label']==mode)
  actual=p.parse(streams['merged-nullable-'+mode])
  need(actual==p.parse(original_command['stdout'].encode())and actual['passed']is True
       and actual['phone_calls']==0 and actual['raw_private_uri_printed']is False,'COMBINED_NULLABLE_REPLAY_'+mode.upper())
  need(actual['checks']==(1 if mode=='baseline'else 28),'NULLABLE_EXACT_CHECK_COUNT')
 identity=p.parse(base['assets/hepta-build-identity.json'])
 need(identity['version_code']==568766034 and identity['incremental034']['model_weights_and_native_payloads_unchanged']is True,'PARENT034_BUILD_IDENTITY')
 manifest=manifest035(inputs.read(parent['manifest_source']))
 f.update(parent=parent,parent_proof=proof,parent_request=copy.deepcopy(gate.EXPECTED),signed_parent=gate.EXPECTED['signed_apk'],
  classes=classes,candidate_classes=candidate,candidate_jar=jar_ref,base=base,identity=identity,manifest=manifest,signatures=signatures,
  method_qualification=method,delivery={'schema':'hepta035.disjoint-qualified-donors.v1','scope':SCOPE,'refs':refs,
  'sources':sources,'class_changes':sorted(TARGETS),'class_additions':sorted(ADDED),'parent_jar':ref(parent['compiled_jar']),
  'candidate_jar':jar_ref,'native_and_model_payloads_unchanged':True,'phone_operations':0,'phone_qualified':False})
 return f
