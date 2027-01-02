package org.trillionnium.hepta.tools;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Fixed retired task only. A read result is not a deletion or release grant. */
final class FixedRecent3875Contract {
 static final int TASK=3875,USER=10,UID=1010383;
 static final long MAX_MS=5000;
 static final String BOOT="bb5a93d4-42c9-4b5c-98fa-b56646967ade",SERIAL="ZY22LS7WZT";
 static final String PKG="com.motorola.cn.calculator",COMPONENT=PKG+"/"+PKG+".Calculator";
 static final String[] DISPLAY_FIELDS={"displayId","displayGroupId","type","uniqueId","name","ownerUid","ownerPackageName","flags","removeMode"};
 static final String PREFIX="ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\nmRecentsUid=10282\nmRecentsComponent=ComponentInfo{com.motorola.launcher3/com.android.quickstep.RecentsActivity}\nmFreezeTaskListReordering=false\nmFreezeTaskListReorderingPendingTimeout=false\nmHiddenTasks=[Task{36dbf1 #1224 type=standard A=1010408:com.ss.android.lark}]\n  Recent tasks:\n";
 static final Pattern HEADER=Pattern.compile("(?m)^  \\* Recent #([0-9]+): Task\\{([0-9a-f]+) #([0-9]+) [^\\r\\n]+\\}\\n");
 interface Reads {
  long now();
  Map<String,Object> identity() throws Exception;
  List<Map<String,Object>> displays() throws Exception;
  List<Map<String,Object>> running() throws Exception;
  String recents() throws Exception;
 }
 interface Writes extends Reads {
  void claim(String admission,long deadline) throws Exception;
  boolean removeFixed() throws Exception;
 }
 static void need(boolean ok,String code){if(!ok)throw new IllegalStateException("DORMANT3875_"+code);}
 static int integer(Map<String,Object> x,String key){
  Object value=x.get(key);need(value instanceof Integer,"INTEGER_"+key);return ((Integer)value).intValue();
 }
 static String hash(String value)throws Exception{
  StringBuilder out=new StringBuilder(64);
  for(byte b:MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8))){
   out.append(Character.forDigit((b>>>4)&15,16));out.append(Character.forDigit(b&15,16));
  }return out.toString();
 }
 static String single(String block,String regex,String code){
  Matcher m=Pattern.compile(regex,Pattern.MULTILINE).matcher(block);
  need(m.find(),code);String found=m.group();need(!m.find(),code+"_DUPLICATE");return found;
 }
 static Map<String,Object> recent(String raw,boolean requireTarget)throws Exception{
  // Binder EOF is complete after the unchanged reader has joined its writer.
  // Motorola's visible-task printer ends with lastDisplayId, without a final LF.
  boolean binderEof=raw!=null
   &&raw.contains("\n\n  Visible recent tasks (most recent first):\n  * RecentTaskInfo #0: \n")
   &&Pattern.compile("\\n    taskDescription \\{[^\\r\\n]+ \\}\\n    lastDisplayId=[01]\\z").matcher(raw).find();
  need(raw!=null&&raw.startsWith("ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\n")
   &&(raw.endsWith("\n")||binderEof)&&raw.indexOf('\r')<0&&raw.getBytes(StandardCharsets.UTF_8).length<=262144,"COMPLETE_RECENTS");
  Matcher scan=HEADER.matcher(raw);List<Integer> starts=new ArrayList<Integer>(),ends=new ArrayList<Integer>();
  List<Integer> ids=new ArrayList<Integer>();List<String> tokens=new ArrayList<String>();TreeSet<Integer> seen=new TreeSet<Integer>();
  int index=0;
  while(scan.find()){
   int id=Integer.parseInt(scan.group(3));
   need(Integer.parseInt(scan.group(1))==index++&&id>0&&seen.add(id),"RECENT_ORDER_AND_DISTINCT_IDS");
   starts.add(scan.start());ends.add(scan.end());ids.add(id);tokens.add(scan.group(2));
  }
  need(!ids.isEmpty()&&ids.size()<=1024,"BOUNDED_RECENT_TABLE");
  need(raw.substring(0,starts.get(0)).equals(PREFIX),"EXACT_HIDDEN_TASK_PREFIX");
  Matcher malformed=Pattern.compile("(?m)^.*\\* Recent #.*$").matcher(raw);int headerCount=0;
  while(malformed.find())headerCount++;
  need(headerCount==ids.size(),"ALL_RECENT_HEADERS_PARSED");
  need(!seen.contains(1345)&&!seen.contains(1344)&&!seen.contains(1346),"OLD_ROOTS_ABSENT");
  StringBuilder outside=new StringBuilder(raw.substring(0,starts.get(0)));String target=null;
  for(int i=0;i<ids.size();i++){
   String block=raw.substring(starts.get(i),i+1<ids.size()?starts.get(i+1):raw.length());
   if(ids.get(i)==TASK){need(target==null&&"d97d2d3".equals(tokens.get(i)),"ORIGINAL_RECENT_TOKEN");target=block;}
   else{
    need(!(block.contains("userId=10 ")&&(block.contains(PKG)||block.contains("effectiveUid=u10a383"))),"NO_OTHER_TARGET_RECENT");
    need(!Pattern.compile("(?m)^    lastDisplayId=105[89]$|^    lastDisplayId=1060$").matcher(block).find(),"NO_OTHER_RELEASED_DISPLAY_RECENT");
    outside.append(block);
   }
  }
  need((target!=null)==requireTarget,requireTarget?"EXACT_TARGET_PRESENT":"EXACT_TARGET_ABSENT");
  if(target!=null){
   single(target,"^  \\* Recent #[0-9]+: Task\\{d97d2d3 #3875 type=undefined A=1010383:com\\.motorola\\.cn\\.calculator\\}$","TARGET_HEADER");
   single(target,"^    userId=10 effectiveUid=u10a383 mCallingUid=0 mUserSetupComplete=false mCallingPackage=com\\.android\\.shell mCallingFeatureId=null$","TARGET_USER_UID_CALLER");
   single(target,"^    affinity=1010383:com\\.motorola\\.cn\\.calculator$","TARGET_AFFINITY");
   single(target,"^    intent=\\{act=android\\.intent\\.action\\.MAIN cat=\\[android\\.intent\\.category\\.LAUNCHER\\] flg=0x18000000 pkg=com\\.motorola\\.cn\\.calculator cmp=com\\.motorola\\.cn\\.calculator/\\.Calculator\\}$","TARGET_INTENT");
   single(target,"^    mActivityComponent=com\\.motorola\\.cn\\.calculator/\\.Calculator$","TARGET_COMPONENT");
   single(target,"^    autoRemoveRecents=false isPersistable=true activityType=1$","TARGET_PERSISTENCE");
   single(target,"^    Activities=\\[\\]$","TARGET_NO_ACTIVITIES");
   single(target,"^    mRootProcess=ProcessRecord\\{8f69b3b 17726:com\\.motorola\\.cn\\.calculator/u10a383\\}$","TARGET_ROOT_PROCESS");
   single(target,"^    taskId=3875 rootTaskId=3875$","TARGET_ROOT_ID");
   single(target,"^    isPerceptible=false$","TARGET_NOT_PERCEPTIBLE");
   single(target,"^    lastActiveTime=953531488 \\(inactive for [0-9]+s\\)$","TARGET_LAST_ACTIVE");
   single(target,"^    lastDisplayId=1059$","TARGET_LAST_DISPLAY");
   String[] labels={"userId=","affinity=","intent=","mActivityComponent=","autoRemoveRecents=","Activities=","mRootProcess=","taskId=","isPerceptible=","lastActiveTime=","lastDisplayId="};
   for(String label:labels){
    Matcher count=Pattern.compile("(?m)^    "+Pattern.quote(label)+".*$").matcher(target);int n=0;while(count.find())n++;
    need(n==1,"ONE_TARGET_FIELD_"+label);
   }
  }
  String normalized=outside.toString().replaceAll("(?m)^(  \\* Recent #)[0-9]+(: )","$1INDEX$2")
   .replaceAll("\\(inactive for [0-9]+s\\)","(inactive for AGE)");
  Map<String,Object> out=new LinkedHashMap<String,Object>();
  out.put("bytes",raw.getBytes(StandardCharsets.UTF_8).length);out.put("sha256",hash(raw));
  out.put("target_present",target!=null);out.put("target_task_id",TASK);
  out.put("target_token",target==null?null:"d97d2d3");out.put("target_user_id",USER);out.put("target_uid",UID);
  out.put("target_last_display_id",1059);out.put("target_root_task_id",TASK);
  out.put("target_component",COMPONENT);out.put("target_last_active_time",953531488L);
  out.put("target_root_process_pid",target==null?null:17726);out.put("target_activities_empty",target!=null);
  out.put("outside_sha256",hash(normalized));return out;
 }
 static void identity(Map<String,Object> x){
  need(SERIAL.equals(x.get("serial"))&&BOOT.equals(x.get("boot_id")),"SAME_HARDWARE_BOOT");
  need(integer(x,"uid")==0&&integer(x,"pid")>1&&integer(x,"tid")>1
   &&x.get("start_ticks") instanceof Long&&((Long)x.get("start_ticks"))>0,"PRIVILEGED_READER_IDENTITY");
 }
 static void displays(List<Map<String,Object>> rows){
  need(rows!=null&&rows.size()==2,"ONLY_TWO_PHYSICAL_DISPLAYS");
  for(int i=0;i<2;i++){
   Map<String,Object> r=rows.get(i);need(r.keySet().equals(new TreeSet<String>(Arrays.asList(DISPLAY_FIELDS))),"ALL_DISPLAY_FIELDS");
   need(integer(r,"displayId")==i&&integer(r,"displayGroupId")==i&&integer(r,"type")==1
    &&new String[]{"local:4630947043778501779","local:4630947043778501780"}[i].equals(r.get("uniqueId")),"PHYSICAL_DISPLAY_IDENTITY");
  }
 }
 static void running(List<Map<String,Object>> rows){
  need(rows!=null&&!rows.isEmpty()&&rows.size()<4096,"COMPLETE_BOUNDED_RUNNING_TASKS");
  TreeSet<Integer> seen=new TreeSet<Integer>();
  for(Map<String,Object> r:rows){
   int id=integer(r,"taskId"),user=integer(r,"userId"),uid=integer(r,"effectiveUid"),display=integer(r,"displayId");
   need(id>0&&seen.add(id)&&integer(r,"numActivities")>=0&&r.get("isRunning") instanceof Boolean,"TYPED_DISTINCT_RUNNING_TASKS");
   need(id!=3875&&id!=1345&&id!=1344&&id!=1346&&display!=1058&&display!=1059&&display!=1060,"RETIRED_TASKS_NOT_RUNNING");
   boolean target=uid==UID;
   for(String key:new String[]{"baseComponent","baseActivity","realActivity","topActivity"}){
    Object c=r.get(key);need(c==null||c instanceof String,"TYPED_COMPONENT");
    if(c instanceof String&&((String)c).startsWith(PKG+"/"))target=true;
   }
   need(!(user==USER&&target),"NO_LIVE_TARGET_PROFILE_ACTIVITY");
  }
 }
 static Map<String,Object> snapshot(Reads s,boolean target)throws Exception{
  Map<String,Object> out=new LinkedHashMap<String,Object>();
  Map<String,Object> id=s.identity();identity(id);out.put("identity",id);
  List<Map<String,Object>> d=s.displays();displays(d);out.put("displays",d);
  List<Map<String,Object>> running=s.running();running(running);out.put("running",running);
  out.put("recents",recent(s.recents(),target));out.put("finished_elapsed_ms",s.now());return out;
 }
 @SuppressWarnings("unchecked")
 static void sameOutside(Map<String,Object> a,Map<String,Object> b){
  need(a.get("identity").equals(b.get("identity")),"READER_IDENTITY_UNCHANGED");
  need(a.get("displays").equals(b.get("displays")),"PHYSICAL_DISPLAYS_UNCHANGED");
  need(a.get("running").equals(b.get("running")),"OTHER_RUNNING_TASKS_UNCHANGED");
  Map<String,Object> ar=(Map<String,Object>)a.get("recents"),br=(Map<String,Object>)b.get("recents");
  need(ar.get("outside_sha256").equals(br.get("outside_sha256")),"OTHER_RECENTS_UNCHANGED");
 }
 static Map<String,Object> before(Reads s,long deadline,Map<String,Object> out)throws Exception{
  long began=s.now();need(deadline>began&&deadline-began<=MAX_MS,"ABSOLUTE_5000MS_BUDGET");
  out.put("started_elapsed_ms",began);out.put("deadline_elapsed_ms",deadline);
  Map<String,Object> first=snapshot(s,true);out.put("first",first);need(s.now()<deadline,"DEADLINE_AFTER_FIRST_READ");
  Map<String,Object> last=snapshot(s,true);out.put("before",last);sameOutside(first,last);
  need(s.now()<deadline,"DEADLINE_AFTER_FINAL_READ");return last;
 }
 static void readOnly(Reads s,long deadline,Map<String,Object> out)throws Exception{
  before(s,deadline,out);out.put("phase","fresh_exact_dormant_readonly");out.put("passed",true);
 }
 static void removeOnce(Writes s,long deadline,String admission,Map<String,Object> out)throws Exception{
  need(admission!=null&&admission.matches("[0-9a-f]{64}"),"ADMISSION_DIGEST");
  Map<String,Object> last=before(s,deadline,out);
  long finished=((Long)last.get("finished_elapsed_ms")).longValue();
  need(s.now()>=finished&&s.now()-finished<=1500&&s.now()<deadline,"FINAL_READ_1500MS");
  out.put("claim_attempted",true);s.claim(admission,deadline);out.put("claim_durable",true);
  long dispatch=s.now();out.put("claim_finished_elapsed_ms",dispatch);
  need(dispatch>=finished&&dispatch-finished<=1500&&dispatch<deadline,"FINAL_READ_1500MS_AFTER_DURABLE_CLAIM");
  out.put("remove_dispatch_elapsed_ms",dispatch);out.put("remove_attempted",true);boolean removed=s.removeFixed();
  out.put("remove_returned",true);out.put("remove_result",removed);need(removed,"FRAMEWORK_REMOVE_RETURNED_TRUE");
  Map<String,Object> after=snapshot(s,false);out.put("after",after);sameOutside(last,after);
  need(s.now()<deadline,"DEADLINE_AFTER_REMOVE");
  out.put("phase","fixed_recent_removed_full_host_absence_still_required");out.put("passed",true);
 }
 private FixedRecent3875Contract(){}
}
