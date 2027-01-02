package org.trillionnium.hepta.background;
import java.io.*;import java.lang.reflect.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.util.concurrent.atomic.AtomicBoolean;import org.json.*;
/** Actual census/checker over synthetic /proc fixtures. No Android I/O or signal. */
public final class RecoveryIdentityDiagnosticRegression {
 static final List<String> checks=new ArrayList<String>();
 static void yes(boolean b,String n){if(!b)throw new AssertionError(n);checks.add(n);}
 static final String GEN="11111111-2222-4333-8444-555555555555";static final int SELF=100,OTHER=200;
 static byte[] bytes(String s){return s.getBytes(StandardCharsets.UTF_8);}
 static byte[] stat(int pid,long ticks,int parent,boolean zombie){
  String[] f=new String[22];Arrays.fill(f,"0");f[0]=zombie?"Z":"S";f[1]=""+parent;f[6]=zombie?"4":"0";f[17]="1";f[19]=""+ticks;
  return bytes(pid+" (host-fixture) "+String.join(" ",f)+"\n");
 }
 static byte[] status(int pid,int uid,int parent,boolean zombie){return bytes("Name:\thost-fixture\nState:\t"+(zombie?"Z (zombie)":"S (sleeping)")+"\nTgid:\t"+pid+"\nPid:\t"+pid+"\nPPid:\t"+parent+"\nUid:\t"+uid+"\t"+uid+"\t"+uid+"\t"+uid+"\nThreads:\t1\nKthread:\t0\nTracerPid:\t0\nFDSize:\t0\n");}
 static class Proc implements ProfileRecoveryProcesses.Proc {
  final String mode;final Map<Integer,Integer> dirs=new HashMap<>(),stats=new HashMap<>();int lists,reads,commands;
  Proc(String mode){this.mode=mode;}
  public long now(){return 1000;}
  public String[] entries(){
   lists++;
   if(mode.equals("WAVE")){if(lists==1)return new String[]{"100","200"};if(lists==2)return new String[]{"100","201"};return new String[]{"100","200"};}
   if(mode.equals("GONE"))return lists==1?new String[]{"100","200"}:new String[]{"100"};
   return new String[]{"100","200"};
  }
  public ProfileRecoveryProcesses.Directory directory(int pid)throws Exception{
   int n=dirs.getOrDefault(pid,0)+1;dirs.put(pid,n);
   if((mode.equals("WAVE")&&(pid==200||pid==201))||(mode.equals("CLOSING")&&pid==200)||(mode.equals("GONE")&&pid==200))
    throw new ProfileRecoveryProcesses.ProcessGone(pid,new IOException("synthetic native-confirmed ENOENT"));
   int uid=pid==SELF||mode.startsWith("RETRY")||mode.equals("POSITIVE")||mode.equals("DEFUNCT")?0:10001;long inode=pid+1000;
   if(pid==OTHER&&((mode.equals("ROW_DIRECTORY")&&n>=2)||(mode.equals("RETRY_DIRECTORY")&&n>=3)||(mode.equals("FINAL_DIRECTORY")&&n>=3)))inode++;
   return new ProfileRecoveryProcesses.Directory(uid,1,inode);
  }
  public byte[] read(int pid,String leaf,int maximum)throws Exception{
   reads++;int uid=pid==SELF||mode.startsWith("RETRY")||mode.equals("POSITIVE")||mode.equals("DEFUNCT")?0:10001;
   int count=stats.getOrDefault(pid,0),parent=1;boolean zombie=mode.equals("DEFUNCT")&&pid==OTHER;
   if(leaf.equals("stat")){count++;stats.put(pid,count);}if(zombie&&count>=2)parent=2;
   long ticks=pid;if(pid==OTHER&&((mode.equals("ROW_IDENTITY")&&count>=2)||(mode.equals("RETRY_IDENTITY")&&count>=3)))ticks++;
   if(leaf.equals("stat"))return stat(pid,ticks,parent,zombie);
   if(leaf.equals("status"))return status(pid,uid,parent,zombie);
   if(leaf.equals("cmdline")){commands++;if(pid==OTHER&&(mode.startsWith("RETRY")||mode.equals("DEFUNCT")))return new byte[0];
    if(pid==OTHER&&mode.equals("POSITIVE"))return bytes(ProfileRecoveryProcesses.BROKER+"\0"+GEN+"\0");return bytes("host-fixture\0");}
   throw new AssertionError("unexpected read");
  }
 }
 static JSONObject capture(Proc p)throws Exception{return ProfileRecoveryProcesses.captureBusiness(p,SELF,10481,GEN,1000,1000+ProfilePrelaunchRecovery.LIMIT_MS);}
 static ProfileRecoveryIdentityConflict conflict(String mode,String stage)throws Exception{
  Proc p=new Proc(mode);try{capture(p);}catch(ProfileRecoveryIdentityConflict e){
   yes(ProfileRecoveryIdentityConflict.CODE.equals(e.getMessage()),"unchanged refusal "+mode);JSONObject d=e.diagnostic();
   yes(stage.equals(d.getString("stage"))&&d.getInt("pid")==OTHER,"exact phase/PID "+mode);
   yes(!d.getBoolean("process_absence_verified")&&!d.getBoolean("conflict_is_absence")&&!d.getBoolean("retry_attempted")&&!d.getBoolean("prior_conflict_discarded")&&d.getInt("additional_proc_reads")==0&&!d.getBoolean("grants_action_authority"),"failure not absence "+mode);
   yes(!d.has("cmdline")&&!d.has("uids")&&!d.has("start_ticks")&&!d.has("inode"),"no raw identity/command "+mode);return e;
  }throw new AssertionError("accepted "+mode);
 }
 static String failure(Throwable e,String code,AtomicBoolean emitted)throws Exception{
  Method m=GeneralAppRecoveryMain.class.getDeclaredMethod("failure",AtomicBoolean.class,String.class,String.class,Throwable.class);m.setAccessible(true);
  PrintStream before=System.out;ByteArrayOutputStream b=new ByteArrayOutputStream();
  try{System.setOut(new PrintStream(b,true,"UTF-8"));m.invoke(null,emitted,"aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",code,e);}finally{System.setOut(before);}return b.toString("UTF-8");
 }
 public static void main(String[]args)throws Exception{
  JSONObject clean=capture(new Proc("STABLE"));yes(clean.getBoolean("complete")&&clean.getBoolean("old_creator_absent"),"stable full census unchanged");
  JSONObject gone=capture(new Proc("GONE"));yes(gone.getBoolean("complete")&&gone.getInt("process_count")==1,"native-confirmed exit handling unchanged");
  conflict("RETRY_DIRECTORY","RETRY_DIRECTORY_CHANGED");conflict("RETRY_IDENTITY","RETRY_KERNEL_IDENTITY_CHANGED");
  ProfileRecoveryIdentityConflict example=conflict("ROW_IDENTITY","ROW_KERNEL_IDENTITY_CHANGED");conflict("ROW_DIRECTORY","ROW_DIRECTORY_CHANGED");
  conflict("WAVE","VANISHED_PID_PRESENT_AT_WAVE");conflict("CLOSING","VANISHED_PID_PRESENT_AT_CLOSING_LIST");
  conflict("FINAL_DIRECTORY","CLOSING_DIRECTORY_CHANGED");conflict("DEFUNCT","DEFUNCT_ROW_CHANGED");
  Proc positive=new Proc("POSITIVE");try{capture(positive);throw new AssertionError("positive broker accepted");}
  catch(IOException e){yes(!(e instanceof ProfileRecoveryIdentityConflict)&&"RECOVERY_BROKER_OR_CREATOR_STILL_VISIBLE".equals(e.getMessage()),"positive broker original hard refusal");yes(positive.lists==1,"no resample after positive broker");}
  AtomicBoolean emitted=new AtomicBoolean();String out=failure(example,example.getMessage(),emitted);JSONObject row=new JSONObject(out.trim());
  yes(!row.getBoolean("cleanup_known")&&ProfileRecoveryIdentityConflict.CODE.equals(row.getString("error")),"checker failure remains unchanged");
  yes("ROW_KERNEL_IDENTITY_CHANGED".equals(row.getJSONObject("process_census_diagnostic").getString("stage")),"actual checker emits classified failure");
  yes(failure(example,example.getMessage(),emitted).isEmpty(),"atomic single emission unchanged");
  String generic=failure(new IOException(ProfileRecoveryIdentityConflict.CODE),ProfileRecoveryIdentityConflict.CODE,new AtomicBoolean());
  yes(!new JSONObject(generic).has("process_census_diagnostic"),"old generic error is not assigned a guessed phase");
  for(String stage:new String[]{"RETRY_DIRECTORY_CHANGED","RETRY_KERNEL_IDENTITY_CHANGED","ROW_KERNEL_IDENTITY_CHANGED","ROW_DIRECTORY_CHANGED","VANISHED_PID_PRESENT_AT_WAVE","VANISHED_PID_PRESENT_AT_CLOSING_LIST","VANISHED_PID_PRESENT_AT_CLOSING_READ","CLOSING_DIRECTORY_CHANGED","DEFUNCT_ROW_CHANGED"}){
   ProfileRecoveryIdentityConflict.require(true,ProfileRecoveryIdentityConflict.CODE,OTHER,stage);checks.add("true predicate no-op / "+stage);
   try{ProfileRecoveryIdentityConflict.require(false,ProfileRecoveryIdentityConflict.CODE,OTHER,stage);throw new AssertionError("accepted false predicate");}
   catch(ProfileRecoveryIdentityConflict e){yes(stage.equals(e.diagnostic().getString("stage")),"exact classified constant / "+stage);}
  }
  for(String stage:new String[]{"UNKNOWN",""}){
   try{ProfileRecoveryIdentityConflict.require(false,ProfileRecoveryIdentityConflict.CODE,OTHER,stage);throw new AssertionError("bad phase accepted");}
   catch(IOException e){yes(!(e instanceof ProfileRecoveryIdentityConflict)&&ProfileRecoveryIdentityConflict.CODE.equals(e.getMessage()),"unknown phase keeps original refusal");}
  }
  yes(Modifier.isPrivate(ProfileRecoveryIdentityConflict.class.getDeclaredConstructors()[0].getModifiers()),"private diagnostic constructor");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks)
   .put("actual_process_class_source",ProfileRecoveryProcesses.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("actual_checker_class_source",GeneralAppRecoveryMain.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("synthetic_proc_fixture",true).put("observed020_phase_known",false).put("observed020_failure_unchanged",true)
   .put("nine_guard_structural_mapping_checked_separately",true).put("phone_operations",0).put("signals_sent",0));
 }
}
