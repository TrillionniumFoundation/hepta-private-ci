package org.trillionnium.hepta.tools;

import android.os.IBinder;
import android.os.Process;
import android.os.SystemClock;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Getter-only app_process. No Context, Activity, setter, task, display creation,
 * nonce read, or other-process signal. Result is not a resource-release proof. */
public final class Vd1059RemoveModeRead {
 private static final String DEX="/data/local/tmp/hepta-vd1059-remove-mode-r1/probe.dex";
 private Vd1059RemoveModeRead(){}
 private static final class AndroidSource implements Vd1059Contract.Source {
  private final Class<?> displayApi,windowApi;
  private final Object display,window;
  AndroidSource()throws Exception{
   Method check=Class.forName("android.os.ServiceManager").getMethod("checkService",String.class);
   IBinder db=(IBinder)check.invoke(null,"display"),wb=(IBinder)check.invoke(null,"window");
   Vd1059Contract.need(db!=null&&wb!=null,"existing framework services unavailable");
   displayApi=Class.forName("android.hardware.display.IDisplayManager");windowApi=Class.forName("android.view.IWindowManager");
   display=Class.forName("android.hardware.display.IDisplayManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,db);
   window=Class.forName("android.view.IWindowManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,wb);
   Vd1059Contract.need(display!=null&&window!=null,"existing framework interfaces unavailable");
  }
  public long now(){return SystemClock.elapsedRealtime();}
  public Map<String,Object>identity()throws Exception{
   Map<String,Object>d=new LinkedHashMap<String,Object>();
   d.put("serial",Class.forName("android.os.SystemProperties").getMethod("get",String.class,String.class).invoke(null,"ro.serialno",""));
   d.put("boot_id",new String(read(new File("/proc/sys/kernel/random/boot_id"),64),StandardCharsets.US_ASCII).trim());
   d.put("uid",Process.myUid());d.put("pid",Process.myPid());d.put("tid",Process.myTid());
   String stat=new String(read(new File("/proc/self/stat"),4096),StandardCharsets.US_ASCII);
   int end=stat.lastIndexOf(')');Vd1059Contract.need(end>0,"complete self proc stat");
   String[]fields=stat.substring(end+1).trim().split("\\s+");Vd1059Contract.need(fields.length>19,"self start tick field");
   d.put("start_ticks",Long.parseLong(fields[19]));return d;
  }
  public List<Map<String,Object>>displays()throws Exception{
   List<Map<String,Object>>rows=new ArrayList<Map<String,Object>>();
   Method get=displayApi.getMethod("getDisplayInfo",int.class);Class<?>infoType=Class.forName("android.view.DisplayInfo");
   for(int id:new int[]{0,1,1059}){
    Object info=get.invoke(display,id);Vd1059Contract.need(infoType.isInstance(info),"display info missing");
    Map<String,Object>row=new LinkedHashMap<String,Object>();
    for(String field:Vd1059Contract.FIELDS)row.put(field,infoType.getField(field).get(info));
    rows.add(row);
   }return rows;
  }
  public int destroy()throws Exception{return Class.forName("android.view.WindowManager").getField("REMOVE_CONTENT_MODE_DESTROY").getInt(null);}
  public int move()throws Exception{return Class.forName("android.view.WindowManager").getField("REMOVE_CONTENT_MODE_MOVE_TO_PRIMARY").getInt(null);}
  public int mode()throws Exception{
   Object v=windowApi.getMethod("getRemoveContentMode",int.class).invoke(window,1059);
   Vd1059Contract.need(v instanceof Integer,"typed effective mode");return ((Integer)v).intValue();
  }
 }
 private static byte[]read(File f,int limit)throws Exception{
  try(FileInputStream in=new FileInputStream(f);ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[]buf=new byte[4096];int n;while((n=in.read(buf))!=-1){Vd1059Contract.need(out.size()+n<=limit,"bounded readonly file "+f);out.write(buf,0,n);}
   return out.toByteArray();
  }
 }
 private static String sha(byte[]b)throws Exception{
  StringBuilder s=new StringBuilder(64);
  for(byte v:MessageDigest.getInstance("SHA-256").digest(b)){s.append(Character.forDigit((v>>>4)&15,16));s.append(Character.forDigit(v&15,16));}
  return s.toString();
 }
 private static String json(Object v){
  if(v==null)return "null";if(v instanceof Number||v instanceof Boolean)return v.toString();
  if(v instanceof Map<?,?>){StringBuilder s=new StringBuilder("{");boolean first=true;
   for(Map.Entry<?,?>e:((Map<?,?>)v).entrySet()){if(!first)s.append(',');first=false;s.append(json(e.getKey().toString())).append(':').append(json(e.getValue()));}
   return s.append('}').toString();}
  if(v instanceof List<?>){StringBuilder s=new StringBuilder("[");boolean first=true;for(Object e:(List<?>)v){if(!first)s.append(',');first=false;s.append(json(e));}return s.append(']').toString();}
  String text=v.toString();StringBuilder s=new StringBuilder("\"");
  for(int i=0;i<text.length();i++){char c=text.charAt(i);if(c=='"'||c=='\\')s.append('\\').append(c);
   else if(c<32){s.append("\\u");for(int shift=12;shift>=0;shift-=4)s.append(Character.forDigit((c>>>shift)&15,16));}else s.append(c);}
  return s.append('"').toString();
 }
 public static void main(String[]args){
  Map<String,Object>out=new LinkedHashMap<String,Object>();
  out.put("schema","hepta.calculator032.vd1059-effective-remove-mode-readonly.v1");out.put("passed",false);
  out.put("release_proof",false);out.put("settings_writes",0);out.put("task_actions",0);out.put("signal_actions",0);out.put("virtual_displays_created",0);
  out.put("effective_query_attempted",false);out.put("effective_query_returned",false);int exit=70;
  try{
   Vd1059Contract.need(args.length==4&&"--deadline-elapsed-ms".equals(args[0])&&"--artifact-sha256".equals(args[2]),"exact readonly CLI");
   Vd1059Contract.need(args[1].matches("[0-9]{1,13}")&&args[3].matches("[0-9a-f]{64}"),"typed deadline and artifact SHA256");
   final long deadline=Long.parseLong(args[1]);long now=SystemClock.elapsedRealtime();
   Vd1059Contract.need(deadline>now&&deadline-now<=Vd1059Contract.MAX_MS,"bounded absolute read deadline");
   Thread watchdog=new Thread(new Runnable(){public void run(){for(;;){
    if(SystemClock.elapsedRealtime()>=deadline)Runtime.getRuntime().halt(124);
    try{Thread.sleep(20);}catch(InterruptedException ignored){}
   }}},"vd1059-readonly-deadline");
   // Remains armed until process exit, including any blocked framework getter.
   watchdog.setDaemon(true);watchdog.start();out.put("phase","pinned_dex");
   File dex=new File(DEX);
   Vd1059Contract.need(DEX.equals(System.getenv("CLASSPATH"))&&dex.isFile()&&DEX.equals(dex.getCanonicalPath()),"single original pinned DEX classpath");
   byte[]raw=read(dex,262144);Vd1059Contract.need(sha(raw).equals(args[3]),"actual staged DEX SHA256 differs");
   out.put("dex_path",DEX);out.put("dex_bytes",raw.length);out.put("dex_sha256",args[3]);
   Vd1059Contract.run(new AndroidSource(),deadline,out);exit=0;
  }catch(Throwable error){out.put("passed",false);out.put("error",error.getClass().getName()+": "+error.getMessage());}
  finally{out.put("finished_elapsed_ms",SystemClock.elapsedRealtime());out.put("exit_code_requested",exit);System.out.println(json(out));System.out.flush();}
  System.exit(exit);
 }
}
