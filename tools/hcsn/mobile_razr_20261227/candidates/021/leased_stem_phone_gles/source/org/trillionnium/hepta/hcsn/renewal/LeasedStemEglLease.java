package org.trillionnium.hepta.hcsn.renewal;

import android.opengl.EGL14;
import android.opengl.EGLDisplay;
import android.os.Process;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.charset.StandardCharsets;

/** Explicit mode selection. No shared-mode failure can fall back to a new display lease. */
final class LeasedStemEglLease implements AutoCloseable {
    private static final String LEGACY="org.trillionnium.hepta.hcsn.HcsnGpuForward";
    private static EGLDisplay isolatedDisplay=EGL14.EGL_NO_DISPLAY;
    private static int isolatedUsers;
    final EGLDisplay display;
    final String profile;
    private final Method legacyRelease;
    private boolean released;

    private LeasedStemEglLease(EGLDisplay value,String mode,Method release) {
        display=value;profile=mode;legacyRelease=release;
    }
    static LeasedStemEglLease shared(Class<?> bound) {
        try {
            if(bound==null||bound.getClassLoader()==null||!LEGACY.equals(bound.getName())
                    ||bound!=Class.forName(LEGACY,false,LeasedStemEglLease.class.getClassLoader()))
                throw new IllegalArgumentException("explicit resolved legacy GPU class/loader required");
            synchronized(LeasedStemEglLease.class) {
                if(isolatedUsers!=0)throw new IllegalStateException("isolated and shared leases cannot mix");
            }
            Method take=bound.getDeclaredMethod("acquireDisplay");
            Method give=bound.getDeclaredMethod("releaseDisplay",EGLDisplay.class);
            int mask=Modifier.PRIVATE|Modifier.STATIC|Modifier.SYNCHRONIZED;
            if(take.getDeclaringClass()!=bound||give.getDeclaringClass()!=bound
                    ||take.getModifiers()!=mask||give.getModifiers()!=mask
                    ||take.getReturnType()!=EGLDisplay.class||give.getReturnType()!=void.class)
                throw new IllegalStateException("bound legacy display lease ABI differs");
            take.setAccessible(true);give.setAccessible(true);
            EGLDisplay d=(EGLDisplay)invoke(take,null);
            if(d==null||d.equals(EGL14.EGL_NO_DISPLAY))
                throw new IllegalStateException("legacy display acquisition returned no display");
            return new LeasedStemEglLease(d,"explicit-shared-legacy-lease-v1;class="+bound.getName()
                    +";loader="+bound.getClassLoader().getClass().getName(),give);
        } catch(ReflectiveOperationException|SecurityException e) {
            throw new IllegalStateException("explicit shared GPU lease unavailable; no fallback",e);
        }
    }
    static synchronized LeasedStemEglLease standalone() {
        // A missing legacy class alone never grants standalone use.
        requireStandaloneProcess();
        try {
            Class.forName(LEGACY,false,LeasedStemEglLease.class.getClassLoader());
            throw new IllegalStateException("standalone classpath contains legacy GPU; select shared explicitly");
        } catch(ClassNotFoundException expected) { /* separate numerical classpath */ }
        if(isolatedUsers==0) {
            EGLDisplay d=EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            require(d!=null&&!d.equals(EGL14.EGL_NO_DISPLAY),"isolated eglGetDisplay");
            int[] versions=new int[2];
            require(EGL14.eglInitialize(d,versions,0,versions,1),"isolated eglInitialize");
            isolatedDisplay=d;
        }
        isolatedUsers++;
        return new LeasedStemEglLease(isolatedDisplay,"explicit-isolated-shell-numeric-process-v1",null);
    }
    private static void requireStandaloneProcess() {
        if(Process.myUid()!=2000)throw new IllegalStateException("standalone numeric mode requires shell UID");
        try(FileInputStream in=new FileInputStream("/proc/self/cmdline")) {
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            for(int i=0;i<512;i++) {
                int v=in.read();if(v<0||v==0)break;out.write(v);
            }
            String name=new String(out.toByteArray(),StandardCharsets.US_ASCII);
            if(!name.matches("hepta-renewal-gles-[0-9a-f]{32}"))
                throw new IllegalStateException("explicit isolated numerical process name required");
        } catch(java.io.IOException e) { throw new IllegalStateException("standalone process identity unavailable",e); }
    }
    private static Object invoke(Method method,Object value) {
        try {return value==null?method.invoke(null):method.invoke(null,value);}
        catch(InvocationTargetException e) {
            Throwable c=e.getCause();
            if(c instanceof RuntimeException)throw (RuntimeException)c;
            if(c instanceof Error)throw (Error)c;
            throw new IllegalStateException("legacy display lease invocation",c);
        } catch(IllegalAccessException e) {throw new IllegalStateException("legacy display lease access",e);}
    }
    @Override public synchronized void close() {
        if(released)return;
        released=true;
        if(legacyRelease!=null) {invoke(legacyRelease,display);return;}
        synchronized(LeasedStemEglLease.class) {
            if(isolatedUsers<1||!display.equals(isolatedDisplay))
                throw new IllegalStateException("isolated display lease ownership mismatch");
            if(--isolatedUsers==0) {
                EGLDisplay last=isolatedDisplay;isolatedDisplay=EGL14.EGL_NO_DISPLAY;
                require(EGL14.eglTerminate(last),"isolated final display release");
            }
        }
    }
    private static void require(boolean ok,String label) {
        if(!ok)throw new IllegalStateException(label+"; EGL="+Integer.toHexString(EGL14.eglGetError()));
    }
}
