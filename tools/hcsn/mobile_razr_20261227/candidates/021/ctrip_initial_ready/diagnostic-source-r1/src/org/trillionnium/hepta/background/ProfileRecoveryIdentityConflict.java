package org.trillionnium.hepta.background;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;
/**
 * Failure-only classification of the unchanged nine identity conflict guards.
 * No retry, new process read, absence inference, cleanup or action authority.
 * Raw command lines, app names, UIDs, inode values and start ticks are not emitted.
 */
final class ProfileRecoveryIdentityConflict extends IOException {
 private static final long serialVersionUID=1L;
 static final String CODE="RECOVERY_PROC_IDENTITY_CHANGED";
 private final int pid;private final String stage;
 private ProfileRecoveryIdentityConflict(int pid,String stage){
  super(CODE);this.pid=pid;this.stage=stage;
 }
 static void require(boolean originalPredicate,String originalCode,int pid,String stage)throws IOException{
  if(originalPredicate)return;
  if(!CODE.equals(originalCode)||pid<=0||!valid(stage))throw new IOException(originalCode);
  throw new ProfileRecoveryIdentityConflict(pid,stage);
 }
 private static boolean valid(String s){
  return "RETRY_DIRECTORY_CHANGED".equals(s)||"RETRY_KERNEL_IDENTITY_CHANGED".equals(s)
   ||"ROW_KERNEL_IDENTITY_CHANGED".equals(s)||"ROW_DIRECTORY_CHANGED".equals(s)
   ||"VANISHED_PID_PRESENT_AT_WAVE".equals(s)||"VANISHED_PID_PRESENT_AT_CLOSING_LIST".equals(s)
   ||"VANISHED_PID_PRESENT_AT_CLOSING_READ".equals(s)||"CLOSING_DIRECTORY_CHANGED".equals(s)
   ||"DEFUNCT_ROW_CHANGED".equals(s);
 }
 JSONObject diagnostic()throws Exception{
  return new JSONObject().put("schema","hepta.recovery.proc-identity-conflict.v1")
   .put("error",CODE).put("stage",stage).put("pid",pid)
   .put("additional_proc_reads",0).put("retry_attempted",false)
   .put("conflict_is_absence",false).put("process_absence_verified",false)
   .put("prior_conflict_discarded",false).put("grants_action_authority",false);
 }
 /** Exact checker failure overload only; its original atomic single-emission
  * discipline and cleanup_known=false remain. Failure to format falls back. */
 static boolean emitIfExact(AtomicBoolean emitted,String request,String code,Throwable cause){
  if(!(cause instanceof ProfileRecoveryIdentityConflict)||!CODE.equals(code))return false;
  try{
   JSONObject d=((ProfileRecoveryIdentityConflict)cause).diagnostic();
   if(d.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8).length>2048)return false;
   JSONObject out=new JSONObject().put("schema",GeneralAppContract.RECOVERY_SCHEMA)
    .put("request_id",request==null?JSONObject.NULL:request).put("cleanup_known",false)
    .put("error",code).put("process_census_diagnostic",d);
   if(emitted.compareAndSet(false,true)){System.out.println(out);System.out.flush();}
   return true;
  }catch(Throwable unavailable){return false;}
 }
}
