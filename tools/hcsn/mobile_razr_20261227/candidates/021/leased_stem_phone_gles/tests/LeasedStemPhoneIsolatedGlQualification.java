package org.trillionnium.hepta.hcsn.renewal;
import android.opengl.*;import android.os.Process;import java.nio.file.*;
/** Explicit argv0 shell fixture; still HOST fake EGL/GLES, never real hardware. */
public final class LeasedStemPhoneIsolatedGlQualification {
 static int checks;static void ok(boolean b,String n){if(!b)throw new AssertionError(n);checks++;}
 interface Work{void run()throws Exception;}
 static void reject(Work w,String n)throws Exception{try{w.run();}catch(RuntimeException e){checks++;return;}throw new AssertionError("accepted "+n);}
 static long deadline(){return System.nanoTime()+60_000_000_000L;}
 public static void main(String[] args)throws Exception{
  byte[] raw=Files.readAllBytes(Paths.get(args[0]));String sha=args[1];
  byte[] phone=Files.readAllBytes(Paths.get(args[5]));String phoneSha=args[6];
  ok(LeasedStemPhoneGlesMixed.class.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[2]),"actual producer");
  ok(EGL14.class.getProtectionDomain().getCodeSource().getLocation().toString().equals(args[3]),"explicit mock EGL");
  if(args[4].equals("wrong-name")){
   reject(()->LeasedStemPhoneGlesMixed.loadStandalone(raw,sha,phone,phoneSha,deadline()),"ordinary host process cannot select standalone");
   ok(EGL14.initializations==0,"process guard before EGL initialize");
  }else{
   Process.uid=10123;reject(()->LeasedStemPhoneGlesMixed.loadStandalone(raw,sha,phone,phoneSha,deadline()),"App UID cannot select standalone");Process.uid=2000;
   ok(EGL14.initializations==0,"UID guard before EGL initialize");
   LeasedStemPhoneGlesMixed a=LeasedStemPhoneGlesMixed.loadStandalone(raw,sha,phone,phoneSha,deadline()),b=LeasedStemPhoneGlesMixed.loadStandalone(raw,sha,phone,phoneSha,deadline());
   ok(EGL14.initializations==1&&EGL14.terminations==0,"explicit standalone instances share own lease");
   ok(EGL14.eglGetCurrentContext()==EGL14.EGL_NO_CONTEXT,"standalone construction clears current binding");
   double[] x=new double[32];x[0]=-1;
   LeasedStemPhoneGlesMixed.Result result=a.step(x,null,.01,deadline());ok(result.state().receipt()==-1,"standalone actual driver event");
   a.close();ok(EGL14.terminations==0&&EGL14.contexts.size()==1,"first close preserves other isolated context");
   b.step(x,null,.01,deadline());b.close();
   ok(EGL14.terminations==1&&EGL14.contexts.isEmpty()&&EGL14.surfaces.isEmpty(),"last standalone lease closes");
   ok(a.cleanupKnown()&&b.cleanupKnown()&&EGL14.releases==0,"known isolated cleanup without thread release");
  }
  System.out.println("{\"pass\":true,\"checks\":"+checks+",\"mode\":\""+args[4]+"\",\"mock_shell_uid\":true,\"mock_gl_dispatches\":"+GLES31.dispatches+",\"phone_calls\":0,\"gpu_calls\":0,\"hardware_numeric_claim\":false}");
 }
}
