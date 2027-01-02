package android.opengl;
import java.util.*;
public final class EGL14 {
 public static final EGLDisplay EGL_NO_DISPLAY=new EGLDisplay(0);
 public static final EGLContext EGL_NO_CONTEXT=new EGLContext(0);
 public static final EGLSurface EGL_NO_SURFACE=new EGLSurface(0);
 public static final int EGL_DEFAULT_DISPLAY=0,EGL_OPENGL_ES_API=12448,EGL_SURFACE_TYPE=12339,EGL_PBUFFER_BIT=1,EGL_RENDERABLE_TYPE=12352,EGL_RED_SIZE=12324,EGL_GREEN_SIZE=12323,EGL_BLUE_SIZE=12322,EGL_ALPHA_SIZE=12321,EGL_NONE=12344,EGL_CONTEXT_CLIENT_VERSION=12440,EGL_WIDTH=12375,EGL_HEIGHT=12374,EGL_DRAW=12377,EGL_READ=12378;
 public static final EGLDisplay DISPLAY=new EGLDisplay(1);
 public static int initializations,terminations,releases,destroyContexts,destroySurfaces,contextNext=1,surfaceNext=1;
 public static boolean initialized;public static String fault="";
 public static final Set<EGLContext> contexts=Collections.newSetFromMap(new IdentityHashMap<EGLContext,Boolean>());
 public static final Set<EGLSurface> surfaces=Collections.newSetFromMap(new IdentityHashMap<EGLSurface,Boolean>());
 static final class Current {int api=EGL_OPENGL_ES_API;EGLDisplay d=EGL_NO_DISPLAY;EGLContext c=EGL_NO_CONTEXT;EGLSurface draw=EGL_NO_SURFACE,read=EGL_NO_SURFACE;}
 static final ThreadLocal<Current> current=ThreadLocal.withInitial(Current::new);
 public static EGLDisplay eglGetDisplay(int id){return DISPLAY;}
 public static boolean eglInitialize(EGLDisplay d,int[] major,int mo,int[] minor,int mi){
  if(fault.equals("initialize"))return false;if(d!=DISPLAY)return false;
  initializations++;initialized=true;major[mo]=1;minor[mi]=4;return true;
 }
 public static boolean eglTerminate(EGLDisplay d){if(d!=DISPLAY)return false;terminations++;initialized=false;contexts.clear();surfaces.clear();return true;}
 public static boolean eglBindAPI(int api){current.get().api=api;return true;}
 public static int eglQueryAPI(){return current.get().api;}
 public static boolean eglChooseConfig(EGLDisplay d,int[] a,int ao,EGLConfig[] out,int oo,int n,int[] count,int co){
  if(!initialized||fault.equals("config"))return false;out[oo]=new EGLConfig(1);count[co]=1;return true;
 }
 public static EGLContext eglCreateContext(EGLDisplay d,EGLConfig cfg,EGLContext share,int[] a,int ao){
  if(!initialized||fault.equals("context"))return EGL_NO_CONTEXT;EGLContext c=new EGLContext(contextNext++);contexts.add(c);return c;
 }
 public static EGLSurface eglCreatePbufferSurface(EGLDisplay d,EGLConfig cfg,int[] a,int ao){
  if(!initialized||fault.equals("surface"))return EGL_NO_SURFACE;EGLSurface s=new EGLSurface(surfaceNext++);surfaces.add(s);return s;
 }
 public static boolean eglMakeCurrent(EGLDisplay d,EGLSurface draw,EGLSurface read,EGLContext ctx){
  if(!initialized||d!=DISPLAY)return false;
  Current c=current.get();
  if(ctx==EGL_NO_CONTEXT){c.d=EGL_NO_DISPLAY;c.c=EGL_NO_CONTEXT;c.draw=EGL_NO_SURFACE;c.read=EGL_NO_SURFACE;return true;}
  if(!contexts.contains(ctx)||!surfaces.contains(draw)||!surfaces.contains(read))return false;
  c.d=d;c.c=ctx;c.draw=draw;c.read=read;return true;
 }
 public static EGLDisplay eglGetCurrentDisplay(){return current.get().d;}
 public static EGLContext eglGetCurrentContext(){return current.get().c;}
 public static EGLSurface eglGetCurrentSurface(int mode){return mode==EGL_DRAW?current.get().draw:current.get().read;}
 public static boolean eglDestroyContext(EGLDisplay d,EGLContext ctx){destroyContexts++;return contexts.remove(ctx);}
 public static boolean eglDestroySurface(EGLDisplay d,EGLSurface s){destroySurfaces++;return surfaces.remove(s);}
 public static boolean eglReleaseThread(){releases++;current.remove();return true;}
 public static int eglGetError(){return 0x3000;}
}
