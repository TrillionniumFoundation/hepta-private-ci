from pathlib import Path
import hashlib,json,subprocess,traceback
root=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/flight-g1-history-read-r1')
source=Path('/home/qq/hepta-razr-final-e20-20261229/source-coldbuild020-r1/source/src/org/trillionnium/hepta/background')
pfx=Path('org/trillionnium/hepta/background')
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,s):
 p.parent.mkdir(parents=True,exist_ok=True)
 b=s.encode()
 if p.exists():assert p.read_bytes()==b
 else:p.write_bytes(b)
helper="package org.trillionnium.hepta.background;\n\n/**\n * One lexical current-history census. Its Binder prefix and first raw Recents\n * belong to the same existing 1500 ms interval. This object contains no cached\n * history, input capability, cleanup authority, or replacement deadline.\n */\nfinal class PublicCurrentHistoryRead implements AutoCloseable {\n    private final BackgroundTaskOrganizer.PublicTaskRead read;\n    private final ProfileTaskPolicy.Snapshot value;\n    private final Thread owner=Thread.currentThread();\n    private boolean claimed,closed;\n    PublicCurrentHistoryRead(BackgroundTaskOrganizer.PublicTaskRead read,\n            ProfileTaskPolicy.Snapshot value,long began,long deadline)throws Exception{\n        ProfileTaskPolicy.need(read!=null&&value!=null&&read.started==began\n                &&read.monitorScope()==null&&read.deadline()<=deadline,\n                \"PROFILE_CURRENT_HISTORY_PREFIX_BINDING\");\n        read.locations();\n        this.read=read;this.value=value;\n    }\n    static PublicCurrentHistoryRead open(ProfileOwnedTask.Platform platform,\n            long began,long deadline)throws Exception{\n        if(!(platform instanceof ProfileTaskPlatform))return null;\n        return ((ProfileTaskPlatform)platform).openCurrentHistoryRead(began,deadline);\n    }\n    ProfileTaskPolicy.Snapshot snapshot()throws Exception{\n        ProfileTaskPolicy.need(Thread.currentThread()==owner&&!closed&&!claimed,\n                \"PROFILE_CURRENT_HISTORY_PREFIX_REPLAY\");\n        read.locations();\n        claimed=true;\n        return value;\n    }\n    @Override public void close(){\n        if(Thread.currentThread()!=owner||closed)\n            throw new IllegalStateException(\"PROFILE_CURRENT_HISTORY_PREFIX_RETIRED\");\n        closed=true;read.close();\n    }\n}\n"
platform="\n    /** Reuse only this new raw Binder read as its own retained-before prefix.\n     * The original caller begins the 1500 ms interval before PM and Binder I/O. */\n    PublicCurrentHistoryRead openCurrentHistoryRead(long began,long originalDeadline)throws Exception{\n        if(!publicForeground)return null;\n        long now=SystemClock.elapsedRealtime();\n        ProfileTaskPolicy.need(began>=0&&began<=Long.MAX_VALUE-1500\n                &&now>=began&&now-began<1500&&now<originalDeadline,\n                \"PROFILE_CURRENT_HISTORY_SNAPSHOT_DEADLINE\");\n        recheck(false);ProfilePackages.Readback current=last;\n        BackgroundTaskOrganizer.PublicTaskRead read=BackgroundTaskOrganizer.currentHistoryTaskRead(\n                activityTasks,began,originalDeadline,deadline);\n        boolean returned=false;\n        try{\n            ProfileTaskPolicy.Snapshot live=read.snapshot(true).withResolvedActivity(current.target,current.activity);\n            PublicCurrentHistoryRead result=new PublicCurrentHistoryRead(read,live,began,originalDeadline);\n            returned=true;return result;\n        }finally{if(!returned)read.close();}\n    }\n"
organizer="\n    /** The caller's existing current-history interval is never rebased here. */\n    static PublicTaskRead currentHistoryTaskRead(Object activityTasks,long began,\n            long originalDeadline,LongSupplier deadline)throws Exception{\n        if(deadline==null||began<0||began>Long.MAX_VALUE-1500||originalDeadline<=began)\n            throw new IOException(\"PROFILE_CURRENT_HISTORY_PREFIX_BINDING\");\n        long now=SystemClock.elapsedRealtime();\n        long until=Math.min(Math.min(originalDeadline,began+1500),deadline.getAsLong());\n        if(now<began||now>=until)throw new IOException(\"PROFILE_FOREGROUND_READ_DEADLINE\");\n        Object raw=Class.forName(\"android.app.IActivityTaskManager\")\n                .getMethod(\"getAllRootTaskInfos\").invoke(activityTasks);\n        return new PublicTaskRead(raw,began,until,deadline,SystemClock::elapsedRealtime,null);\n    }\n"
old="        ProfileTaskPolicy.Snapshot current=platform.currentHistorySnapshot();String raw=platform.publicRecentsDump();\n        try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){\n            publicHistory.observeCurrentParsed(raw,parsed,target,currentRoot,currentLeaf,current,permission,display,\n                    began,deadline,platform::now,initialization);return parsed.result();\n        }"
new="        try(PublicCurrentHistoryRead sameRead=PublicCurrentHistoryRead.open(platform,began,deadline)){\n            ProfileTaskPolicy.Snapshot current=sameRead==null?platform.currentHistorySnapshot():sameRead.snapshot();\n            String raw=platform.publicRecentsDump();\n            try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){\n                publicHistory.observeCurrentParsed(raw,parsed,target,currentRoot,currentLeaf,current,permission,display,\n                        began,deadline,platform::now,initialization);return parsed.result();\n            }\n        }"
rows=[]
for name in ['ProfileOwnedTask','ProfileTaskPlatform','BackgroundTaskOrganizer']:
 text=(source/(name+'.java')).read_text()
 put(root/'baseline'/pfx/(name+'.java'),text)
 changed=text
 if name=='ProfileOwnedTask':
  assert text.count(old)==1;changed=text.replace(old,new)
 elif name=='ProfileTaskPlatform':
  anchor='    @Override public ProfileTaskPolicy.Snapshot currentHistorySnapshot()throws Exception{'
  assert text.count(anchor)==1;changed=text.replace(anchor,platform+'\n'+anchor)
 else:
  anchor='    static PublicTaskRead publicTaskRead(Object activityTasks,LongSupplier deadline)throws Exception{'
  assert text.count(anchor)==1;changed=text.replace(anchor,organizer+'\n'+anchor)
 put(root/'candidate'/pfx/(name+'.java'),changed)
 rows.append({'name':name,'baseline':pin(root/'baseline'/pfx/(name+'.java')),'candidate':pin(root/'candidate'/pfx/(name+'.java'))})
put(root/'candidate'/pfx/'PublicCurrentHistoryRead.java',helper)
manifest={'schema':'hepta.031.current-history-source.v1','scope':'same-original-1500ms-lexical-prefix','actual030':{'path':'/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/build-r1/hepta-030-classes.jar','bytes':8343878,'sha256':'6e454673249d4dbf7fb0550e3b848a18b614c722b9846ce7fc913cbc68737dc4'},'sources':rows,'helper':pin(root/'candidate'/pfx/'PublicCurrentHistoryRead.java'),'phone_operations':0,'git_operations':0}
put(root/'SOURCE-INPUTS.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
out=root/'compile-r1';out.mkdir(exist_ok=True)
tool=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
cp=manifest['actual030']['path']+':'+str(tool/'deps/compiler/android.jar')
result={'schema':'hepta.031.current-history-compile.v1','passed':False,'commands':[],'phone_operations':0}
try:
 for kind in ['baseline','candidate']:
  files=sorted((root/kind/pfx).glob('*.java'))
  argv=[str(tool/'toolchain/jdk/bin/javac'),'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-classpath',cp,'-d',str(out/(kind+'-classes'))]+[str(x) for x in files]
  p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
  (out/(kind+'.stdout')).write_bytes(p.stdout);(out/(kind+'.stderr')).write_bytes(p.stderr)
  result['commands'].append({'name':kind,'argv':argv,'exit_code':p.returncode,'stdout':p.stdout.decode(),'stderr':p.stderr.decode()})
  assert p.returncode==0,kind+' compile failed'
 result['passed']=True
except Exception as e:result['error']=str(e)
put(out/'RESULT.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'passed':result['passed'],'source':pin(root/'SOURCE-INPUTS.json'),'result':pin(out/'RESULT.json'),'error':result.get('error'),'stderr':[x['stderr'] for x in result['commands']]}))
raise SystemExit(0 if result['passed'] else 1)
