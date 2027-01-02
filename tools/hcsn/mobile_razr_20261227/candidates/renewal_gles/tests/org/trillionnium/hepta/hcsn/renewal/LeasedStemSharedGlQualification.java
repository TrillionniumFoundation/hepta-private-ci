package org.trillionnium.hepta.hcsn.renewal;
import android.opengl.*;import java.lang.reflect.*;import java.nio.*;import java.nio.file.*;import java.util.*;
/** Actual production mixed/driver/old lease classes; HOST mock EGL/GLES only. */
public final class LeasedStemSharedGlQualification {
 static int checks;static byte[] bytes;static String sha;static Class<?> legacy;static Method take,give;static Field users;
 static void ok(boolean b,String n){if(!b)throw new AssertionError(n);checks++;}
 interface Work {void run()throws Exception;}
 static void reject(Work w,String n)throws Exception{try{w.run();}catch(RuntimeException e){checks++;return;}throw new AssertionError("accepted "+n);}
 static long deadline(){return System.nanoTime()+60_000_000_000L;}
 static int users()throws Exception{return users.getInt(null);}
 static LeasedStemGlesMixed open()throws Exception{return LeasedStemGlesMixed.loadShared(bytes,sha,legacy,deadline());}
 static void resetFaults(){EGL14.fault="";GLES31.fault="";GLES31.finishHook=null;}
 public static void main(String[] args)throws Exception{
  bytes=Files.readAllBytes(Paths.get(args[0]));sha=args[1];legacy=Class.forName("org.trillionnium.hepta.hcsn.HcsnGpuForward");
  take=legacy.getDeclaredMethod("acquireDisplay");give=legacy.getDeclaredMethod("releaseDisplay",EGLDisplay.class);users=legacy.getDeclaredField("displayUsers");take.setAccessible(true);give.setAccessible(true);users.setAccessible(true);
  ok(legacy.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[3]),"actual parent019 legacy GPU class");
  ok(LeasedStemGlesMixed.class.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[2]),"actual compiled mixed producer");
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
  reject(()->LeasedStemGlesMixed.loadShared(bytes,sha,null,deadline()),"unbound shared mode");
  reject(()->LeasedStemGlesMixed.loadShared(bytes,sha,String.class,deadline()),"foreign shared class");
  reject(()->LeasedStemGlesMixed.loadStandalone(bytes,sha,deadline()),"legacy classpath forbids standalone");
  ok(users()==1&&EGL14.initializations==init&&EGL14.terminations==term,"shared rejection has no silent independent lease");
  LeasedStemGlesMixed one=open(),two=open();
  ok(users()==3&&EGL14.initializations==init,"both new models borrow same old display lease");
  ok(EGL14.eglGetCurrentContext()==foreign,"initialization restores foreign context");
  double[] x=new double[32];x[0]=1;x[7]=.25;
  long before=GLES31.dispatches;LeasedStemGlesMixed.Result r=one.step(x,null,.125,deadline());
  ok(GLES31.dispatches-before==10,"actual driver ten GL dispatches");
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
   LeasedStemGlesMixed m=open();GLES31.fault=fault;int u=users();long n=GLES31.dispatches;LeasedStemGlesMixed.State initial=m.initial();
   reject(()->m.step(x,initial,0,deadline()),"GL read failure "+fault);resetFaults();
   ok(m.closed()&&m.cleanupKnown()&&users()==u-1,"failed GL read owner drains once "+fault);
   ok(GLES31.dispatches==n+1&&initial.cursor()==0,"failed GL read no retry or returned state "+fault);
   ok(EGL14.eglGetCurrentContext()==foreign&&EGL14.terminations==term,"read failure preserves foreign "+fault);
  }
  for(int at:new int[]{1,5,10}){
   LeasedStemGlesMixed m=open();long first=GLES31.dispatches;
   GLES31.finishHook=()->{if(GLES31.dispatches==first+at)m.requestRetirement();};
   reject(()->m.step(x,null,.1,deadline()),"GL completion retirement "+at);resetFaults();
   ok(m.closed()&&m.cleanupKnown()&&GLES31.dispatches==first+at,"retire discards original completed dispatch then drains "+at);
   ok(EGL14.eglGetCurrentContext()==foreign&&EGL14.terminations==term,"retirement preserves foreign "+at);
  }
  LeasedStemGlesMixed late=open();long lateDeadline=System.nanoTime()+50_000_000L,dispatchBefore=GLES31.dispatches;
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
