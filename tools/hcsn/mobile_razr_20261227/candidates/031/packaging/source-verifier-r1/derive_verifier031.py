#!/usr/bin/env python3
from pathlib import Path
import json,hashlib,subprocess,sys
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
PARENT=ROOT/'product030-monitor-completion-r1'
TASK=ROOT/'product031-current-history-r1'
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def need(v,s):
 if not v:raise RuntimeError(s)
def put(p,s):
 p.parent.mkdir(parents=True,exist_ok=True);b=s.encode()
 if p.exists():need(p.read_bytes()==b,'source differs '+str(p))
 else:p.write_bytes(b)
old=json.loads((PARENT/'verify-r1/VERIFICATION.json').read_bytes())
before=Path(old['verifier']['path']);need(pin(before)['sha256']==old['verifier']['sha256'],'passed030 verifier source pin')
audit=PARENT/'source-verifier-r1/MonitorBytecodeAudit030.java';need(pin(audit)['sha256']=='a5a8bb65ab01ec2bcc53f783aeb944bf877f8e6bffd78b42d96b59673b585e9b','independent inspector input pin')
inspector=audit.read_text().replace('MonitorBytecodeAudit030','CurrentHistoryBytecodeAudit031')
classes='    static final String[] CLASSES={P+"ProfileTaskPolicy$MonitorRead",P+"BackgroundDisplayBroker$PublicPolicyFailureAudit",\n        P+"BackgroundDisplayBroker",P+"GeneralMonitorRequestCompletion"};'
need(inspector.count(classes)==1,'inspector class cohort')
inspector=inspector.replace(classes,'    static final String[] CLASSES={P+"ProfileOwnedTask",P+"ProfileTaskPlatform",P+"BackgroundTaskOrganizer",P+"PublicCurrentHistoryRead"};')
dest=TASK/'source-verifier-r1';put(dest/'CurrentHistoryBytecodeAudit031.java',inspector)
source=before.read_text()
source=source.replace("CONTRACT_SHA='224449f3b8572943a0ed497b1d47243ec74318bdda9d05a8453afa79be3b736e'","CONTRACT_SHA="+repr(pin(TASK/'source-r2/product031_contract.py')['sha256']))
source=source.replace("PACKAGER_SHA='1fe97ad774ef1436d1f1b436e763b50119c6e91559c89721438bf2012bbe1ced'","PACKAGER_SHA="+repr(pin(TASK/'source-r2/package031.py')['sha256']))
source=source.replace(str(PARENT/'source-r1/product030_contract.py'),str(TASK/'source-r2/product031_contract.py'))
source=source.replace("BUILD=q.TASK/'build-r1'","BUILD=q.TASK/'build-r2'")
source=source.replace('MonitorBytecodeAudit030.java','CurrentHistoryBytecodeAudit031.java')
source=source.replace("INSPECTOR_SHA='a5a8bb65ab01ec2bcc53f783aeb944bf877f8e6bffd78b42d96b59673b585e9b'","INSPECTOR_SHA="+repr(sha(inspector.encode())))
source=source.replace('INSPECTOR_BYTES=2276','INSPECTOR_BYTES='+str(len(inspector.encode())))
a=source.index('def inspect_methods(');b=source.index('def artifacts(',a)
source=source[:a]+(dest/'inspect_methods.py.inc').read_text()+source[b:]
for old,new in [
 ('q.SIGNED029','q.SIGNED030'),('q.BUILD029','q.BUILD030'),('parent029_proof','parent030_proof'),
 ('parent029_signature','parent030_signature'),("'parent029'","'parent030'"),
 ('hepta-030-classes.jar','hepta-031-classes.jar'),('hepta.030.','hepta.031.'),
 ('hepta030_independent_inputs','hepta031_independent_inputs'),
 ("source_mode='actual029_exact_completed_rpc_monitor_overlay'","source_mode='actual030_same_census_history_prefix_overlay'"),
 ("'incremental030'","'incremental031'"),("'incremental030/method-overlay/'","'incremental031/method-overlay/'"),
 ("'exact_original_request_completion_required':True","'original_read_begin_not_rebased':True"),
 ("'discarded_monitor_is_not_policy_success':True","'same_original_binder_and_raw_recents_only':True"),
 ("==2825","==2826"),('unchanged_class_entries=2825','unchanged_class_entries=2826'),
 ('modified_existing_methods=5,added_methods=3,unchanged_existing_methods=316','modified_existing_methods=1,added_methods=2,unchanged_existing_methods=322'),
 ('new_class_method_count=7','new_class_method_count=4'),
 ('functional-monitor-completion-build','functional-current-history-build'),
 ('monitor-completion-independent-verification','current-history-independent-verification'),
 ("q.TASK/'source-r1/package030.py'","q.TASK/'source-r2/package031.py'")]:
 need(old in source,'expected verifier anchor '+old);source=source.replace(old,new)
source=source.replace('actual030 against signed029','actual031 against signed030').replace('exact tested completion donor','exact tested same-census donor').replace('exact030 contract','exact031 contract')
source=source.replace('actual complete030 JAR not exact029','actual complete031 JAR not exact030')
source=source.replace('bound to actual030','bound to actual031').replace('actual030 build identity','actual031 build identity').replace('actual030 completion','actual031 completion')
source=source.replace('fresh independent030','fresh independent031').replace('functional030 HOST','functional031 HOST').replace('actual030 functional delivery','actual031 functional delivery')
put(dest/'verify_package031.py',source)
report={'schema':'hepta.031.independent-verifier-derivation.v1','passed':True,'parent_verifier':pin(before),'parent_inspector':pin(audit),
 'new_verifier':pin(dest/'verify_package031.py'),'new_inspector':pin(dest/'CurrentHistoryBytecodeAudit031.java'),'functional_scope':'FUNCTIONAL_SAME_CENSUS_HISTORY_PREFIX','phone_operations':0}
put(dest/'DERIVATION.json',json.dumps(report,indent=2)+'\n')
print(json.dumps(report),flush=True)
build=TASK/'build-r2/BUILD-RESULT.json';data=json.loads(build.read_bytes());need(data['passed'] is True,'new031 build not passed')
raise SystemExit(subprocess.run([sys.executable,'-I','-B',str(dest/'verify_package031.py'),'--build-sha256',pin(build)['sha256'],'--out',str(TASK/'verify-r1')],timeout=300).returncode)
