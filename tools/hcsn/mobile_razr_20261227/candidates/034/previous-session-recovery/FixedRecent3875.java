package org.trillionnium.hepta.tools;

import android.content.ComponentName;
import android.content.Intent;
import android.os.IBinder;
import android.os.ParcelFileDescriptor;
import android.os.Process;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileDescriptor;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

/** Root may call only after the separate complete HOST admission has passed.
 * removeTask also permits Android's ordinary task-related service/process cleanup. */
public final class FixedRecent3875 {
 static final String DIR="/data/local/tmp/hepta-calculator032-dormant3875-r8-r1";
 static final String DEX="/data/local/tmp/hepta-calculator032-dormant3875-7981e29f-r3/probe.dex",CLAIM=DIR+"/REMOVE-ATTEMPT.json";
 static void need(boolean ok,String why){FixedRecent3875Contract.need(ok,why);}
 static byte[] read(File file,int max)throws Exception{
  try(FileInputStream in=new FileInputStream(file);ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[] buf=new byte[4096];int n;while((n=in.read(buf))!=-1){need(out.size()+n<=max,"FILE_BOUND");out.write(buf,0,n);}return out.toByteArray();
  }
 }
 static String sha(byte[] bytes)throws Exception{
  StringBuilder out=new StringBuilder(64);
  for(byte b:MessageDigest.getInstance("SHA-256").digest(bytes)){out.append(Character.forDigit((b>>>4)&15,16));out.append(Character.forDigit(b&15,16));}
  return out.toString();
 }
 static String json(Object value){
  if(value==null)return "null";
  if(value instanceof Number||value instanceof Boolean)return value.toString();
  if(value instanceof Map<?,?>){StringBuilder out=new StringBuilder("{");boolean first=true;
   for(Map.Entry<?,?> e:((Map<?,?>)value).entrySet()){if(!first)out.append(',');first=false;out.append(json(e.getKey())).append(':').append(json(e.getValue()));}return out.append('}').toString();
  }
  if(value instanceof List<?>){StringBuilder out=new StringBuilder("[");boolean first=true;
   for(Object e:(List<?>)value){if(!first)out.append(',');first=false;out.append(json(e));}return out.append(']').toString();
  }
  String s=value.toString();StringBuilder out=new StringBuilder("\"");
  for(int i=0;i<s.length();i++){char c=s.charAt(i);if(c=='"'||c=='\\')out.append('\\').append(c);
   else if(c<32){out.append("\\u");for(int n=12;n>=0;n-=4)out.append(Character.forDigit((c>>>n)&15,16));}else out.append(c);}
  return out.append('"').toString();
 }
 static IBinder service(String name)throws Exception{
  Object value=Class.forName("android.os.ServiceManager").getMethod("checkService",String.class).invoke(null,name);
  need(value instanceof IBinder,"EXISTING_SERVICE_"+name);return (IBinder)value;
 }
 static class FrameworkReads implements FixedRecent3875Contract.Reads {
  final Class<?> tasksApi=Class.forName("android.app.IActivityTaskManager");
  final Class<?> displayApi=Class.forName("android.hardware.display.IDisplayManager");
  final Object tasks=Class.forName("android.app.IActivityTaskManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,service("activity_task"));
  final Object display=Class.forName("android.hardware.display.IDisplayManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,service("display"));
  final IBinder activity=service("activity");
  final long deadline;
  FrameworkReads(long end)throws Exception{deadline=end;need(tasks!=null&&display!=null,"EXISTING_TYPED_INTERFACES");}
  public long now(){return SystemClock.elapsedRealtime();}
  public Map<String,Object> identity()throws Exception{
   Map<String,Object> out=new LinkedHashMap<String,Object>();
   out.put("serial",Class.forName("android.os.SystemProperties").getMethod("get",String.class,String.class).invoke(null,"ro.serialno",""));
   out.put("boot_id",new String(read(new File("/proc/sys/kernel/random/boot_id"),64),StandardCharsets.US_ASCII).trim());
   out.put("uid",Process.myUid());out.put("pid",Process.myPid());out.put("tid",Process.myTid());
   String stat=new String(read(new File("/proc/self/stat"),4096),StandardCharsets.US_ASCII);int close=stat.lastIndexOf(')');
   need(close>0,"SELF_STAT");String[] fields=stat.substring(close+1).trim().split("\\s+");need(fields.length>19,"SELF_START_FIELD");
   out.put("start_ticks",Long.parseLong(fields[19]));return out;
  }
  public List<Map<String,Object>> displays()throws Exception{
   Object ids=displayApi.getMethod("getDisplayIds",boolean.class).invoke(display,true);
   need(ids instanceof int[]&&((int[])ids).length==2,"COMPLETE_DISPLAY_ID_INVENTORY");
   int[] order=((int[])ids).clone();java.util.Arrays.sort(order);need(order[0]==0&&order[1]==1,"ONLY_PHYSICAL_DISPLAY_IDS");
   Class<?> info=Class.forName("android.view.DisplayInfo");Method get=displayApi.getMethod("getDisplayInfo",int.class);
   List<Map<String,Object>> out=new ArrayList<Map<String,Object>>();
   for(int id:order){Object row=get.invoke(display,id);need(info.isInstance(row),"DISPLAY_INFO");Map<String,Object> record=new LinkedHashMap<String,Object>();
    for(String field:FixedRecent3875Contract.DISPLAY_FIELDS)record.put(field,info.getField(field).get(row));out.add(record);}
   return out;
  }
  static String component(Object value){need(value==null||value instanceof ComponentName,"COMPONENT_TYPE");return value==null?null:((ComponentName)value).flattenToString();}
  public List<Map<String,Object>> running()throws Exception{
   Object value=tasksApi.getMethod("getTasks",int.class,boolean.class,boolean.class,int.class).invoke(tasks,4096,false,false,-1);
   need(value instanceof List<?>,"RUNNING_LIST");List<Map<String,Object>> out=new ArrayList<Map<String,Object>>();
   Class<?> info=Class.forName("android.app.ActivityManager$RunningTaskInfo");
   for(Object row:(List<?>)value){need(info.isInstance(row),"RUNNING_INFO_TYPE");Map<String,Object> record=new LinkedHashMap<String,Object>();
    for(String field:new String[]{"taskId","userId","effectiveUid","displayId","numActivities","isRunning"})record.put(field,info.getField(field).get(row));
    for(String field:new String[]{"baseActivity","realActivity","topActivity"})record.put(field,component(info.getField(field).get(row)));
    Object intent=info.getField("baseIntent").get(row);need(intent instanceof Intent,"RUNNING_BASE_INTENT");
    record.put("baseComponent",component(((Intent)intent).getComponent()));out.add(record);
   }
   Collections.sort(out,new Comparator<Map<String,Object>>(){public int compare(Map<String,Object>a,Map<String,Object>b){return Integer.compare(((Integer)a.get("taskId")).intValue(),((Integer)b.get("taskId")).intValue());}});
   return out;
  }
  public String recents()throws Exception{
   final ParcelFileDescriptor[] pipe=ParcelFileDescriptor.createPipe();final AtomicReference<Throwable> failure=new AtomicReference<Throwable>();
   Thread writer=new Thread(new Runnable(){public void run(){try{activity.dump(pipe[1].getFileDescriptor(),new String[]{"recents"});}
    catch(Throwable e){failure.set(e);}finally{try{pipe[1].close();}catch(Exception e){failure.compareAndSet(null,e);}}}},"fixed3875-read-recents");
   writer.setDaemon(true);writer.start();byte[] result;
   try(ParcelFileDescriptor.AutoCloseInputStream in=new ParcelFileDescriptor.AutoCloseInputStream(pipe[0]);ByteArrayOutputStream out=new ByteArrayOutputStream()){
    byte[] buf=new byte[4096];int n;while((n=in.read(buf))!=-1){need(out.size()+n<=262144&&now()<deadline,"BOUNDED_RECENT_DUMP");out.write(buf,0,n);}result=out.toByteArray();
   }
   long left=deadline-now();need(left>0,"RECENT_DUMP_DEADLINE");writer.join(left);need(!writer.isAlive()&&failure.get()==null,"RECENT_DUMP_COMPLETED");
   return StandardCharsets.UTF_8.newDecoder().decode(java.nio.ByteBuffer.wrap(result)).toString();
  }
 }
 static final class FrameworkWrites extends FrameworkReads implements FixedRecent3875Contract.Writes {
  final String artifact;
  FrameworkWrites(long end,String digest)throws Exception{super(end);artifact=digest;}
  public void claim(String admission,long end)throws Exception{
   StructStat directory=Os.lstat(DIR);need(OsConstants.S_ISDIR(directory.st_mode)&&directory.st_uid==0&&(directory.st_mode&0777)==0700,"PRIVATE_FIXED_STAGE_DIRECTORY");
   Map<String,Object> value=new LinkedHashMap<String,Object>();value.put("schema","hepta.calculator032.dormant3875.once-attempt.v1");
   value.put("admission_sha256",admission);value.put("artifact_sha256",artifact);value.put("deadline_elapsed_ms",end);value.put("claimed_elapsed_ms",now());
   value.put("task_id",3875);value.put("user_id",10);value.put("uid",1010383);value.put("boot_id",FixedRecent3875Contract.BOOT);
   FileDescriptor fd=Os.open(CLAIM,OsConstants.O_CREAT|OsConstants.O_EXCL|OsConstants.O_WRONLY|OsConstants.O_NOFOLLOW,0600);
   try(FileOutputStream out=new FileOutputStream(fd)){out.write((json(value)+"\n").getBytes(StandardCharsets.UTF_8));out.flush();Os.fsync(fd);}
   FileDescriptor parent=Os.open(DIR,OsConstants.O_RDONLY|OsConstants.O_NOFOLLOW,0);
   try{StructStat checked=Os.fstat(parent);
    need(OsConstants.S_ISDIR(checked.st_mode)&&checked.st_dev==directory.st_dev&&checked.st_ino==directory.st_ino
     &&checked.st_uid==directory.st_uid&&checked.st_mode==directory.st_mode,"SAME_PRIVATE_PARENT_FD");
    Os.fsync(parent);
   }finally{Os.close(parent);}
  }
  public boolean removeFixed()throws Exception{
   Object value=tasksApi.getMethod("removeTask",int.class).invoke(tasks,3875);
   need(value instanceof Boolean,"TYPED_REMOVE_RESULT");return ((Boolean)value).booleanValue();
  }
 }
 public static void main(String[] args){
  Map<String,Object> out=new LinkedHashMap<String,Object>();out.put("schema","hepta.calculator032.dormant3875.framework.v1");out.put("passed",false);
  out.put("cleanup_known",false);out.put("release_proof",false);out.put("journal_retired",false);out.put("UI_inputs",0);out.put("signals",0);
  out.put("settings_writes",0);out.put("app_launches",0);out.put("display_actions",0);out.put("claim_attempted",false);out.put("claim_durable",false);
  out.put("remove_attempted",false);out.put("remove_returned",false);out.put("remove_result",false);out.put("automatic_retry",false);int exit=70;
  try{
   need((args.length==5||args.length==7)&&"--deadline-elapsed-ms".equals(args[1])&&"--artifact-sha256".equals(args[3]),"EXACT_CLI");
   final boolean apply="--remove-fixed3875-once".equals(args[0]);
   need((!apply&&args.length==5&&"--preflight-readonly".equals(args[0]))||(apply&&args.length==7&&"--admission-sha256".equals(args[5])),"EXACT_MODE");
   need(args[2].matches("[0-9]{1,13}")&&args[4].matches("[0-9a-f]{64}"),"TYPED_ARGUMENTS");
   final long deadline=Long.parseLong(args[2]);need(deadline>SystemClock.elapsedRealtime()&&deadline-SystemClock.elapsedRealtime()<=5000,"ABSOLUTE_BUDGET");
   Thread watchdog=new Thread(new Runnable(){public void run(){for(;;){if(SystemClock.elapsedRealtime()>=deadline)Runtime.getRuntime().halt(124);
    try{Thread.sleep(10);}catch(InterruptedException ignored){}}}},"fixed3875-deadline");watchdog.setDaemon(true);watchdog.start();
   File dex=new File(DEX);StructStat st=Os.lstat(DEX);
   need(DEX.equals(System.getenv("CLASSPATH"))&&DEX.equals(dex.getCanonicalPath())&&OsConstants.S_ISREG(st.st_mode)&&st.st_nlink==1&&st.st_uid==0,"PINNED_SINGLE_DEX");
   byte[] bytes=read(dex,262144);need(sha(bytes).equals(args[4]),"DEX_SHA256");
   out.put("mode",args[0]);out.put("dex_path",DEX);out.put("dex_bytes",bytes.length);out.put("dex_sha256",args[4]);
   out.put("framework_process_and_service_cleanup_possible",apply);
   if(apply){out.put("admission_sha256",args[6]);FixedRecent3875Contract.removeOnce(new FrameworkWrites(deadline,args[4]),deadline,args[6],out);}
   else FixedRecent3875Contract.readOnly(new FrameworkReads(deadline),deadline,out);
   exit=0;
  }catch(Throwable error){out.put("passed",false);out.put("error",error.getClass().getName()+": "+error.getMessage());}
  finally{out.put("finished_elapsed_ms",SystemClock.elapsedRealtime());out.put("exit_code_requested",exit);
   System.out.println(json(out));System.out.flush();}
  System.exit(exit);
 }
 private FixedRecent3875(){}
}
