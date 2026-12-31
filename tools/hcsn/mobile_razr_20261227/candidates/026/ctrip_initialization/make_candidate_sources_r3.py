#!/usr/bin/env python3
"""Isolated source delta from hash-pinned actual025 declarations; no phone calls."""
from pathlib import Path
import os
import difflib,hashlib,json,subprocess
A=Path(__file__).resolve().parent
O=Path(os.environ['HEPTA_026_ARCHIVE_ROOT'])
J=A.parent/'leased316-host-consumer-r1/composed025-r2/compiled-app.jar'
assert hashlib.sha256(J.read_bytes()).hexdigest()=='067e332f88f82a3ffaa82ec5825c52c7453fb03d41a50392f27a4614054395f0'
B=A/'baseline-source/org/trillionnium/hepta/background';S=A/'source-r3/org/trillionnium/hepta/background'
S.mkdir(parents=True,exist_ok=True)
src=(B/'ProfileOwnedTask.java').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='e19261e55ddf58776ac0932746efb82efe119da05013b97e1d471bf3d31e716d'

# Reconcile exactly the three inherited EarlyLaunchCookieBridge invocations
# independently observed in the actual025 methods. The assembler still requires
# every selected normalized method, including both bridged readers, to match.
original_owned=src
def inherited_once(a,b):
 global src
 assert src.count(a)==1,(a,src.count(a))
 src=src.replace(a,b)
inherited_once('''    private BackgroundOwnedSingleTask.Task observeTreeSample(boolean visible,ProfilePermissionTransient.ReadChanged pinned)throws Exception{
        ProfileTaskPolicy.Snapshot global''','''    private BackgroundOwnedSingleTask.Task observeTreeSample(boolean visible,ProfilePermissionTransient.ReadChanged pinned)throws Exception{
        EarlyLaunchCookieBridge.capture(platform,dispatchMarked,startAccepted,retiring);
        ProfileTaskPolicy.Snapshot global''')
inherited_once('checks.put("first_claim_launch_cookie",retained||cookiePresent);',
 'checks.put("first_claim_launch_cookie",EarlyLaunchCookieBridge.firstClaim(retained||cookiePresent,platform,current,root,launchCookie));')
inherited_once('''        lastLeafValidation=Collections.unmodifiableMap(detail);
        need(refusal==null,refusal);''','''        lastLeafValidation=Collections.unmodifiableMap(EarlyLaunchCookieBridge.annotate(detail,platform,current,root,launchCookie));
        need(refusal==null,refusal);''')
inherited_owned=src
(A/'INHERITED-BRIDGE-SOURCE.diff').write_text(''.join(difflib.unified_diff(original_owned.splitlines(True),src.splitlines(True),
 fromfile='recovered/ProfileOwnedTask.java',tofile='actual025-declared/ProfileOwnedTask.java')))
originalB=B
B=A/'baseline-reconciled-source/org/trillionnium/hepta/background';B.mkdir(parents=True,exist_ok=True)
(B/'ProfileOwnedTask.java').write_text(src)
(B/'BackgroundDisplayBroker.java').write_bytes((originalB/'BackgroundDisplayBroker.java').read_bytes())
baseline=A/'baseline-compile-r2';baseline.mkdir(exist_ok=True);(baseline/'classes').mkdir(exist_ok=True)
baseline_argv=[str(O/'app-candidate013/toolchain/jdk/bin/javac'),'-source','8','-target','8','-encoding','UTF-8','-proc:none',
 '-sourcepath',str(A/'empty-sourcepath'),'-classpath',str(J)+':'+str(O/'app-candidate013/deps/compiler/android.jar'),
 '-d',str(baseline/'classes'),str(B/'ProfileOwnedTask.java')]
bp=subprocess.run(baseline_argv,capture_output=True,text=True,timeout=90)
(baseline/'javac.stdout.txt').write_text(bp.stdout);(baseline/'javac.stderr.txt').write_text(bp.stderr)
(baseline/'RESULT.json').write_text(json.dumps({'pass':bp.returncode==0,'argv':baseline_argv,'returncode':bp.returncode,
 'recovered_source_sha256':'e19261e55ddf58776ac0932746efb82efe119da05013b97e1d471bf3d31e716d',
 'reconciled_source_sha256':hashlib.sha256(src.encode()).hexdigest(),'phone_operations':0},indent=2)+'\n')
if bp.returncode:print(bp.stderr);raise SystemExit(bp.returncode)

entry="\n    /** Authenticated original prepare request only. The changed sample itself\n     * supplies no permission, window, input, or cleanup authority. */\n    public synchronized String initializationLaunchState(long deadline,BrokerProtocol.Config config,\n            BrokerProtocol.Request request)throws Exception{\n        need(config!=null,\"PROFILE_INITIALIZATION_LAUNCH_CONFIG_REQUIRED\");\n        if(!config.generalAppLease||!(target instanceof ProfileTarget)||!ProfileTarget.CTRIP.equals(target.packageName))\n            return initializationState(deadline);\n        need(config.publicOwnGroupScope!=null&&config.profileTarget!=null&&config.profileTarget.same(target)\n                &&generation.equals(config.generation)&&request!=null&&requestId.equals(request.requestId)\n                &&generation.equals(request.generation)&&\"prepare\".equals(request.operation)\n                &&target.packageName.equals(request.packageName)&&target.sha256.equals(request.profileTargetSha256)\n                &&config.publicOwnGroupScope.sha256.equals(request.displayScopeSha256)\n                &&request.generalPermission!=null&&publicHistory!=null&&display>1\n                &&prepared&&dispatchMarked&&startAccepted&&!retiring&&!identityUnknown\n                &&!leafRemoveAttempted&&!leafRemoved&&!rootDeleteAttempted&&!rootRemoved,\n                \"PROFILE_INITIALIZATION_LAUNCH_SCOPE\");\n        need(deadline==Math.min(request.deadline,config.expiresElapsedMs)\n                &&deadline==platform.publicHistoryDeadline()&&platform.now()>=config.publicOwnGroupScope.createdElapsedMs\n                &&platform.now()<deadline,\"PROFILE_INITIALIZATION_LAUNCH_DEADLINE\");\n        if(leaf!=null)return initializationState(deadline);\n        need(!generalLaunchPermissionRead&&generalLaunchPermissionBinding==null,\n                \"PROFILE_INITIALIZATION_LAUNCH_READ_REENTERED\");\n        if(generalLaunchPermissionDeadline<0)generalLaunchPermissionDeadline=deadline;\n        need(generalLaunchPermissionDeadline==deadline,\"PROFILE_INITIALIZATION_LAUNCH_DEADLINE\");\n        generalLaunchPermissionRead=true;\n        try{return initializationState(deadline);}\n        finally{generalLaunchPermissionRead=false;}\n    }\n\n    /** One complete replacement only, after the existing retainer has proved\n     * both actual cookie objects and the complete before/after task identity.\n     * The replacement reads global/root/leaf/history again without catching\n     * any new refusal. Ordinary and retired reads never enter this branch. */\n    private BackgroundOwnedSingleTask.Task replaceInitializationLaunchPermissionRead(boolean visible,long deadline,\n            String deadlineCode,ProfilePermissionTransient.ReadChanged changed)throws Exception{\n        GeneralLaunchPermissionBinding binding=generalLaunchPermissionBinding;\n        need(visible&&\"PROFILE_PERMISSION_READ_DEADLINE\".equals(deadlineCode)\n                &&binding!=null&&binding.changed==changed&&generalLaunchPermissionRead\n                &&deadline==binding.deadline&&deadline==platform.publicHistoryDeadline(),\n                \"PROFILE_INITIALIZATION_LAUNCH_REPLACEMENT_SCOPE\");\n        binding.require(this,changed,platform.now());\n        need(!initializationRecentResampleUsed,\"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED\");\n        initializationRecentResampleUsed=true;\n        final long rejectedAt=platform.now();\n        recordInitializationLaunchPermissionRead(changed,deadline,rejectedAt,\"REJECTED_SAMPLE_DISCARDED\",false);\n        boolean complete=false;\n        try{\n            platform.guard();actual(true);long now=platform.now();\n            need(now>=rejectedAt&&now<deadline&&deadline-now>20,deadlineCode);\n            platform.pause();platform.guard();actual(true);\n            need(platform.now()>=now&&platform.now()<deadline,deadlineCode);\n            binding.require(this,changed,platform.now());\n            BackgroundOwnedSingleTask.Task current=observeTreeSample(visible,changed);\n            binding.require(this,changed,platform.now());platform.guard();actual(true);\n            need(platform.now()>=now&&platform.now()<deadline,deadlineCode);\n            complete=true;\n            recordInitializationLaunchPermissionRead(changed,deadline,rejectedAt,\"REPLACEMENT_COMPLETE\",true);\n            return current;\n        }finally{\n            if(!complete)recordInitializationLaunchPermissionRead(changed,deadline,rejectedAt,\"REPLACEMENT_REFUSED\",false);\n        }\n    }\n    private void recordInitializationLaunchPermissionRead(ProfilePermissionTransient.ReadChanged changed,\n            long deadline,long rejectedAt,String stage,boolean complete){\n        Map<String,Object> out=new LinkedHashMap<String,Object>();\n        out.put(\"schema\",\"hepta.profile-initialization-launch-permission-read.v1\");\n        out.put(\"target_sha256\",target.sha256);out.put(\"original_read_change_code\",changed.code);\n        out.put(\"first_rejected_elapsed_ms\",rejectedAt);out.put(\"observed_elapsed_ms\",platform.now());\n        out.put(\"original_deadline_elapsed_ms\",deadline);out.put(\"stage\",stage);\n        out.put(\"maximum_complete_read_replacements\",1);out.put(\"lifetime_resample_budget_used\",initializationRecentResampleUsed);\n        out.put(\"replacement_complete\",complete);out.put(\"deadline_extended\",false);\n        out.put(\"discarded_sample_accepted\",false);out.put(\"permissions_changed_proven\",false);\n        out.put(\"input_replayed\",false);out.put(\"allows_input_or_cleanup\",false);\n        out.put(\"serialized_evidence_is_authority\",false);\n        initializationLaunchPermissionReadDiagnostics=Collections.unmodifiableMap(out);\n    }\n"
def replace_once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
anchor='    public synchronized String initializationState(long deadline)throws Exception{'
src=replace_once(src,anchor,entry+'\n'+anchor)
anchor='    private volatile Map<String,Object> permissionReadRefusal=Collections.emptyMap();'
src=replace_once(src,anchor,anchor+'\n    private volatile Map<String,Object> initializationLaunchPermissionReadDiagnostics;')
anchor='''            catch(ProfilePermissionTransient.ReadChanged changed){
                if(changed.exitedRoot!=null){'''
src=replace_once(src,anchor,'''            catch(ProfilePermissionTransient.ReadChanged changed){
                if(generalLaunchPermissionRead&&generalLaunchPermissionBinding!=null
                        &&generalLaunchPermissionBinding.changed==changed)
                    return replaceInitializationLaunchPermissionRead(visible,deadline,deadlineCode,changed);
                if(changed.exitedRoot!=null){''')
anchor='        out.put("permission_first_read_mismatch",firstPermissionReadMismatch());'
src=replace_once(src,anchor,anchor+'''
        if(initializationLaunchPermissionReadDiagnostics!=null)
            out.put("initialization_launch_permission_read",initializationLaunchPermissionReadDiagnostics);''')
(S/'ProfileOwnedTask.java').write_text(src)
broker=(B/'BackgroundDisplayBroker.java').read_text()
assert hashlib.sha256(broker.encode()).hexdigest()=='d46fc3d72a33d33d192b1474278779bfc48acf2ad42baed0ca4f58d4c77e78f0'
anchor='''                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_INITIALIZATION_READ);
                profilePreparationState=profileOwnedTask.initializationState(Math.min(r.deadline,expires));'''
broker=replace_once(broker,anchor,'''                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_INITIALIZATION_READ);
                profilePreparationState=profileOwnedTask.initializationLaunchState(Math.min(r.deadline,expires),config,r);''')
(S/'BackgroundDisplayBroker.java').write_text(broker)
diff=[]
for fn in ['ProfileOwnedTask.java','BackgroundDisplayBroker.java']:
 diff.extend(difflib.unified_diff((B/fn).read_text().splitlines(True),(S/fn).read_text().splitlines(True),fromfile='baseline/'+fn,tofile='candidate/'+fn))
(A/'SOURCE-r3.diff').write_text(''.join(diff))
D=A/'candidate-compile-r3';D.mkdir(exist_ok=True);(D/'classes').mkdir(exist_ok=True)
cmd=[str(O/'app-candidate013/toolchain/jdk/bin/javac'),'-source','8','-target','8','-encoding','UTF-8','-proc:none',
 '-sourcepath',str(A/'empty-sourcepath'),'-classpath',str(J)+':'+str(O/'app-candidate013/deps/compiler/android.jar'),
 '-d',str(D/'classes'),str(S/'ProfileOwnedTask.java')]
p=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
(D/'javac.stdout.txt').write_text(p.stdout);(D/'javac.stderr.txt').write_text(p.stderr)
files=[]
for q in [S/'ProfileOwnedTask.java',S/'BackgroundDisplayBroker.java',A/'SOURCE-r3.diff',Path(__file__)]:
 data=q.read_bytes();files.append({'path':str(q),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
report={'schema':'hepta.ctrip026.candidate-source-compile.v1','pass':p.returncode==0,'sources':files,'argv':cmd,'returncode':p.returncode,'phone_operations':0}
(D/'RESULT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2));print('JAVAC_STDERR',p.stderr[-12000:])
raise SystemExit(p.returncode)
