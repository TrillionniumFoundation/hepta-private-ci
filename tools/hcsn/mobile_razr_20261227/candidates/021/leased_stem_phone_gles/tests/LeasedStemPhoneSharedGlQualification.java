package org.trillionnium.hepta.hcsn.renewal;
import android.opengl.*;import java.lang.reflect.*;import java.nio.*;import java.nio.file.*;import java.util.*;
/** Actual production mixed/driver/old lease classes; HOST mock EGL/GLES only. */
public final class LeasedStemPhoneSharedGlQualification {
 static int checks;static byte[] bytes;static String sha,phoneSha;static byte[] phone;static Class<?> legacy;static Method take,give;static Field users;
 static void ok(boolean b,String n){if(!b)throw new AssertionError(n);checks++;}
 interface Work {void run()throws Exception;}
 static void reject(Work w,String n)throws Exception{try{w.run();}catch(RuntimeException e){checks++;return;}throw new AssertionError("accepted "+n);}
 static long deadline(){return System.nanoTime()+60_000_000_000L;}
 static int users()throws Exception{return users.getInt(null);}
 static LeasedStemPhoneGlesMixed open()throws Exception{return LeasedStemPhoneGlesMixed.loadShared(bytes,sha,phone,phoneSha,legacy,deadline());}
 static void resetFaults(){EGL14.fault="";GLES31.fault="";GLES31.finishHook=null;}
 public static void main(String[] args)throws Exception{
  bytes=Files.readAllBytes(Paths.get(args[0]));sha=args[1];phone=Files.readAllBytes(Paths.get(args[5]));phoneSha=args[6];legacy=Class.forName("org.trillionnium.hepta.hcsn.HcsnGpuForward");
  take=legacy.getDeclaredMethod("acquireDisplay");give=legacy.getDeclaredMethod("releaseDisplay",EGLDisplay.class);users=legacy.getDeclaredField("displayUsers");take.setAccessible(true);give.setAccessible(true);users.setAccessible(true);
  ok(legacy.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[3]),"actual parent019 legacy GPU class");
  ok(LeasedStemPhoneGlesMixed.class.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[2]),"actual compiled mixed producer");
  ok(EGL14.class.getProtectionDomain().getCodeSource().getLocation().toString().equals(args[4]),"explicit HOST EGL mock precedence");
  ok(users()==0,"initial old users zero");
  EGLDisplay display=(EGLDisplay)take.invoke(null);
  EGLContext foreign=EGL14.eglCreateContext(display,new EGLConfig(1),EGL14.EGL_NO_CONTEXT,new int[]{EGL14.EGL_NONE},0);
  EGLSurface surface=EGL14.eglCreatePbufferSurface(display,new EGLConfig(1),new int[]{EGL14.EGL_NONE},0);
  ok(EGL14.eglMakeCurrent(display,surface,surface,foreign),"foreign legacy fixture current");
  int[] keep=new int[1];GLES31.glGenBuffers(1,keep,0);GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,keep[0]);
  ByteBuffer marker=ByteBuffer.allocateDirect(4).order(ByteOrder.nativeOrder());marker.putFloat(777f).flip();
  GLES31.glBufferData(GLES31.GL_SHADER_STORAGE_BUFFER,4,marker,GLES31.GL_STATIC_DRAW);
  byte[] original=GLES31.bufferBytes(foreign,keep[0]);
  int init=EGL14.initializations,term=EGL14.terminations;
  reject(()->LeasedStemPhoneGlesMixed.loadShared(bytes,sha,phone,phoneSha,null,deadline()),"unbound shared mode");
  reject(()->LeasedStemPhoneGlesMixed.loadShared(bytes,sha,phone,phoneSha,String.class,deadline()),"foreign shared class");
  reject(()->LeasedStemPhoneGlesMixed.loadStandalone(bytes,sha,phone,phoneSha,deadline()),"legacy classpath forbids standalone");
  ok(users()==1&&EGL14.initializations==init&&EGL14.terminations==term,"shared rejection has no silent independent lease");
  java.lang.reflect.Method read=LeasedStemPhoneGlesMixed.class.getDeclaredMethod("readPhone",byte[].class,String.class);read.setAccessible(true);
  for(int variant=0;variant<5;variant++){
   byte[] wrong=phone.clone();String h=phoneSha;
   if(variant==0)wrong=Arrays.copyOf(wrong,wrong.length-4);
   if(variant==1)ByteBuffer.wrap(wrong).order(ByteOrder.LITTLE_ENDIAN).putFloat(0,1);
   if(variant==2)ByteBuffer.wrap(wrong).order(ByteOrder.LITTLE_ENDIAN).putFloat((21*71+68)*4,1);
   if(variant==3)ByteBuffer.wrap(wrong).order(ByteOrder.LITTLE_ENDIAN).putFloat((21*71)*4,Float.NaN);
   if(variant!=4){StringBuilder hs=new StringBuilder();for(byte b:java.security.MessageDigest.getInstance("SHA-256").digest(wrong))hs.append(String.format(java.util.Locale.ROOT,"%02x",b&255));h=hs.toString();}
   else h=String.join("",Collections.nCopies(64,"0"));
   final byte[] bad=wrong;final String hash=h;
   reject(()->LeasedStemPhoneGlesMixed.loadShared(bytes,sha,bad,hash,legacy,deadline()),"invalid separate phone readout "+variant);
   ok(users()==1&&EGL14.terminations==term,"invalid phone weights before EGL acquisition");
  }
  LeasedStemPhoneGlesMixed one=open(),two=open();
  ok(users()==3&&EGL14.initializations==init,"both new models borrow same old display lease");
  ok(EGL14.eglGetCurrentContext()==foreign,"initialization restores foreign context");
  double[] x=new double[32];x[0]=1;x[7]=.25;
  long before=GLES31.dispatches;LeasedStemPhoneGlesMixed.Result r=one.step(x,null,.125,deadline());
  ok(GLES31.dispatches-before==11,"actual driver eleven GL dispatches");
  ok(r.state().cursor()==1&&r.state().receipt()==1&&r.state().receiptCursor()==0,"actual mixed event frontend");
  ok(EGL14.eglGetCurrentContext()==foreign,"all dense calls restore foreign context");
  ok(Arrays.equals(original,GLES31.bufferBytes(foreign,keep[0])),"foreign context-local buffer untouched");
  LeasedStemF64 reference=LeasedStemF64.load(bytes,sha);double[] y=reference.step(x,null,.125).output();
  for(int i=0;i<y.length;i++)ok(Math.abs(y[i]-r.output()[i])<3e-5,"mock GL matrix layout output "+i);
  one.close();one.close();
  ok(users()==2&&EGL14.terminations==term&&one.cleanupKnown(),"close one new owner preserves old and second context");
  ok(EGL14.contexts.contains(foreign)&&EGL14.eglGetCurrentContext()==foreign,"legacy current context still alive after close");
  for(String fault:new String[]{"renderer","capacity","compile","link"}){
   GLES31.fault=fault;int u=users(),contexts=EGL14.contexts.size(),surfaces=EGL14.surfaces.size();
   reject(()->open(),"initialization failure "+fault);resetFaults();
   ok(users()==u&&EGL14.contexts.size()==contexts&&EGL14.surfaces.size()==surfaces,"initialization partial resources drained "+fault);
   ok(EGL14.terminations==term&&EGL14.eglGetCurrentContext()==foreign,"failed init preserves legacy context "+fault);
  }
  for(String fault:new String[]{"context","surface"}){
   EGL14.fault=fault;int u=users(),contexts=EGL14.contexts.size(),surfaces=EGL14.surfaces.size();
   reject(()->open(),"EGL initialization failure "+fault);resetFaults();
   ok(users()==u&&EGL14.contexts.size()==contexts&&EGL14.surfaces.size()==surfaces,"EGL partial resources drained "+fault);
   ok(EGL14.eglGetCurrentContext()==foreign,"EGL failure never steals legacy context "+fault);
  }
  for(String fault:new String[]{"no-write","map","unmap"}){
   LeasedStemPhoneGlesMixed m=open();GLES31.fault=fault;int u=users();long n=GLES31.dispatches;LeasedStemPhoneGlesMixed.State initial=m.initial();
   reject(()->m.step(x,initial,0,deadline()),"GL read failure "+fault);resetFaults();
   ok(m.closed()&&m.cleanupKnown()&&users()==u-1,"failed GL read owner drains once "+fault);
   ok(GLES31.dispatches==n+1&&initial.cursor()==0,"failed GL read no retry or returned state "+fault);
   ok(EGL14.eglGetCurrentContext()==foreign&&EGL14.terminations==term,"read failure preserves foreign "+fault);
  }
  for(int at:new int[]{1,5,10,11}){
   LeasedStemPhoneGlesMixed m=open();long first=GLES31.dispatches;
   GLES31.finishHook=()->{if(GLES31.dispatches==first+at)m.requestRetirement();};
   reject(()->m.step(x,null,.1,deadline()),"GL completion retirement "+at);resetFaults();
   ok(m.closed()&&m.cleanupKnown()&&GLES31.dispatches==first+at,"retire discards original completed dispatch then drains "+at);
   ok(EGL14.eglGetCurrentContext()==foreign&&EGL14.terminations==term,"retirement preserves foreign "+at);
  }
  LeasedStemPhoneGlesMixed late=open();long lateDeadline=System.nanoTime()+50_000_000L,dispatchBefore=GLES31.dispatches;
  GLES31.finishHook=()->{while(lateDeadline-System.nanoTime()>0)Thread.yield();};
  reject(()->late.step(x,null,.1,lateDeadline),"GL return after original deadline");resetFaults();
  ok(late.closed()&&late.cleanupKnown()&&GLES31.dispatches==dispatchBefore+1,"late original driver no per-layer renewed deadline");
  ok(EGL14.terminations==term&&users()==2,"all rejected owners released exactly once");
  ok(EGL14.eglMakeCurrent(display,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_CONTEXT),"retire old context binding");
  ok(EGL14.eglDestroySurface(display,surface)&&EGL14.eglDestroyContext(display,foreign),"old fixture releases own resources");
  give.invoke(null,display);ok(users()==1&&EGL14.terminations==term,"old owner release cannot terminate new live owner");
  two.step(x,null,.1,deadline());two.close();
  ok(users()==0&&EGL14.terminations==term+1&&two.cleanupKnown(),"last unified display owner releases exactly once");
  ok(EGL14.contexts.isEmpty()&&EGL14.surfaces.isEmpty(),"all explicitly owned contexts/surfaces removed");
  ok(EGL14.releases==0,"new backend never calls eglReleaseThread on a foreign context");
  System.out.println("{\"pass\":true,\"checks\":"+checks+",\"actual_production_driver_with_mock_gl\":true,\"actual_legacy_019_class\":true,\"phone_calls\":0,\"gpu_calls\":0,\"mock_gl_dispatches\":"+GLES31.dispatches+",\"hardware_numeric_claim\":false}");
 }
}
