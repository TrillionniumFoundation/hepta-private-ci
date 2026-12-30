package org.trillionnium.hepta.hcsn;

import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES31;
import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** Full fixed HCSNRZR1 forward on an Adreno GLES compute context with no window. */
public final class HcsnGpuForward implements AutoCloseable {
    /** Retains observed GL evidence when initialization fails. */
    public static final class InitializationFailure extends IllegalStateException {
        public final String vendor, renderer, version, shadingLanguage;
        public final int major, minor, maxSsboBytes, maxSsboBindings;
        public final String transitionShaderSha256, headShaderSha256;
        private InitializationFailure(HcsnGpuForward g, Throwable cause) {
            super("GPU initialization failed: " + cause, cause);
            vendor=g.vendor; renderer=g.renderer; version=g.version; shadingLanguage=g.shadingLanguage;
            major=g.major; minor=g.minor; maxSsboBytes=g.maxSsboBytes; maxSsboBindings=g.maxSsboBindings;
            transitionShaderSha256=g.transitionShaderSha256; headShaderSha256=g.headShaderSha256;
        }
    }
    private static final int EGL_OPENGL_ES3_BIT = 0x40;
    // EGL's general contract does not reference-count repeated eglInitialize
    // calls. All live instances in this class share one initialization lease.
    private static EGLDisplay sharedDisplay = EGL14.EGL_NO_DISPLAY;
    private static int displayUsers;
    private EGLDisplay display = EGL14.EGL_NO_DISPLAY;
    private EGLContext context = EGL14.EGL_NO_CONTEXT;
    private EGLSurface surface = EGL14.EGL_NO_SURFACE;
    private final int[] buffers = new int[5];
    private int transitionProgram, headProgram;
    private boolean closed, initialized;
    private final Thread owner = Thread.currentThread();
    public final String modelSha256;
    public String vendor, renderer, version, shadingLanguage;
    public int major, minor, maxSsboBytes, maxSsboBindings;
    public final String transitionShaderSha256 = HcsnModel.hash(TRANSITION.getBytes(StandardCharsets.UTF_8));
    public final String headShaderSha256 = HcsnModel.hash(HEAD.getBytes(StandardCharsets.UTF_8));

    private static final String TRANSITION =
        "#version 310 es\n" +
        "precision highp float; precision highp int;\n" +
        "layout(local_size_x=32) in;\n" +
        "layout(std430,binding=0) readonly buffer W { float w[]; };\n" +
        "layout(std430,binding=1) readonly buffer X { float x[]; };\n" +
        "layout(std430,binding=2) readonly buffer S { float s0[]; };\n" +
        "layout(std430,binding=3) writeonly buffer N { float s1[]; };\n" +
        "float sig(float x) { if(x>=0.0) return 1.0/(1.0+exp(-x)); float e=exp(x);return e/(1.0+e); }\n" +
        "float em1(float x) { if(abs(x)<0.001) return x*(1.0+x*(0.5+x*(0.16666666666666667+x*(0.04166666666666667+x*0.008333333333333333))));return exp(x)-1.0; }\n" +
        "void main(){ uint i=gl_GlobalInvocationID.x; if(i>=32u)return;\n" +
        "float drive=w[1024u+i],time=w[2080u+i],gate=w[3136u+i];\n" +
        "for(uint j=0u;j<32u;j++){drive+=w[i*32u+j]*x[j];time+=w[1056u+i*32u+j]*x[j];gate+=w[2112u+i*32u+j]*x[j];}\n" +
        "float distance=0.825-drive,y=max(distance,0.0),z=exp(-y),zz=z*z,gap=-em1(-y);\n" +
        "float call=clamp(gap*gap*((469.0/2474.0)*(2.0+z)+(2944.0/11133.0)*(3.0+2.0*z+zz))+(640.0/3711.0)*(y*zz*zz-gap),0.0,1.0);\n" +
        "float put=clamp((1.0+3.0*y)*exp(-3.0*y),0.0,1.0);\n" +
        "float hit=clamp(distance>=0.0 ? (0.625+0.5*y)*zz : 1.0-0.375*exp(2.0*min(distance,0.0)),0.0,1.0);\n" +
        "float dt=0.05+0.95*sig(time),rate=0.5+hit,e=0.5/rate;\n" +
        "float db=exp(-0.75*dt),da=exp(-rate*dt),rg=(rate-0.75)*dt;\n" +
        "float blend=abs(rg)<0.0001 ? 1.0+rg*(-0.5+rg*(1.0/6.0-rg/24.0)) : -em1(-rg)/rg;\n" +
        "float g=0.75*0.25*hit*dt*db*blend;\n" +
        "float equilibrium=(3.0*call+9.0*put+4.0*e*hit)/16.0;\n" +
        "float rb=-em1(-0.75*dt)*equilibrium-g*e,ra=-em1(-rate*dt)*e;\n" +
        "float bn=db*s0[i]+g*s0[32u+i]+rb,an=da*s0[32u+i]+ra;\n" +
        "s1[i]=bn;s1[32u+i]=an;s1[64u+i]=6.0*(bn-0.375)*sig(gate);}\n";

    private static final String HEAD =
        "#version 310 es\n" +
        "precision highp float; precision highp int;\n" +
        "layout(local_size_x=32) in;\n" +
        "layout(std430,binding=0) readonly buffer W { float w[]; };\n" +
        "layout(std430,binding=1) readonly buffer N { float s1[]; };\n" +
        "layout(std430,binding=2) writeonly buffer Y { float y[]; };\n" +
        "void main(){uint h=gl_GlobalInvocationID.x;if(h>=28u)return;float v=w[4064u+h];\n" +
        "for(uint i=0u;i<32u;i++)v+=w[3168u+h*32u+i]*s1[64u+i];y[h]=v;}\n";

    public HcsnGpuForward(HcsnModel model) {
        modelSha256 = model.sha256;
        try {
            display = acquireDisplay();
            initialized = true;
            requireEgl(EGL14.eglBindAPI(EGL14.EGL_OPENGL_ES_API), "eglBindAPI");
            int[] attrs = {EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT,
                           EGL14.EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT,
                           EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8,
                           EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8, EGL14.EGL_NONE};
            EGLConfig[] configs = new EGLConfig[1];
            int[] count = new int[1];
            requireEgl(EGL14.eglChooseConfig(display, attrs, 0, configs, 0, 1, count, 0)
                    && count[0] > 0, "eglChooseConfig ES3 pbuffer");
            context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT,
                    new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION, 3, EGL14.EGL_NONE}, 0);
            requireEgl(context != EGL14.EGL_NO_CONTEXT, "eglCreateContext ES3");
            surface = EGL14.eglCreatePbufferSurface(display, configs[0],
                    new int[]{EGL14.EGL_WIDTH, 1, EGL14.EGL_HEIGHT, 1, EGL14.EGL_NONE}, 0);
            requireEgl(surface != EGL14.EGL_NO_SURFACE, "eglCreatePbufferSurface");
            requireEgl(EGL14.eglMakeCurrent(display, surface, surface, context), "eglMakeCurrent");
            vendor = GLES31.glGetString(GLES31.GL_VENDOR);
            renderer = GLES31.glGetString(GLES31.GL_RENDERER);
            version = GLES31.glGetString(GLES31.GL_VERSION);
            shadingLanguage = GLES31.glGetString(GLES31.GL_SHADING_LANGUAGE_VERSION);
            int[] value = new int[1];
            GLES31.glGetIntegerv(GLES31.GL_MAJOR_VERSION, value, 0); major = value[0];
            GLES31.glGetIntegerv(GLES31.GL_MINOR_VERSION, value, 0); minor = value[0];
            GLES31.glGetIntegerv(GLES31.GL_MAX_SHADER_STORAGE_BLOCK_SIZE, value, 0); maxSsboBytes = value[0];
            GLES31.glGetIntegerv(GLES31.GL_MAX_SHADER_STORAGE_BUFFER_BINDINGS, value, 0); maxSsboBindings = value[0];
            checkGl("capability observation");
            if (major < 3 || (major == 3 && minor < 1) || maxSsboBytes < HcsnModel.FLOATS * 4
                    || maxSsboBindings < 4 || renderer == null
                    || !renderer.toLowerCase(Locale.ROOT).contains("adreno")) {
                throw new UnsupportedOperationException("Adreno GLES 3.1 / SSBO requirements unmet: " + renderer + " " + version);
            }
            transitionProgram = program(TRANSITION);
            headProgram = program(HEAD);
            GLES31.glGenBuffers(buffers.length, buffers, 0);
            checkGl("allocate buffer names");
            for (int b : buffers) if (b == 0) throw new IllegalStateException("zero buffer name");
            upload(buffers[0], model.weightsCopy(), GLES31.GL_STATIC_DRAW);
            upload(buffers[1], new float[HcsnModel.INPUTS], GLES31.GL_DYNAMIC_DRAW);
            upload(buffers[2], new float[HcsnModel.STATE], GLES31.GL_DYNAMIC_DRAW);
            upload(buffers[3], new float[96], GLES31.GL_DYNAMIC_COPY);
            upload(buffers[4], new float[HcsnModel.HEADS], GLES31.GL_DYNAMIC_COPY);
        } catch (RuntimeException | Error error) {
            InitializationFailure failure = new InitializationFailure(this, error);
            try { close(); } catch (RuntimeException cleanup) { failure.addSuppressed(cleanup); }
            throw failure;
        }
    }

    private static synchronized EGLDisplay acquireDisplay() {
        if (displayUsers == 0) {
            EGLDisplay candidate = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            requireEgl(candidate != EGL14.EGL_NO_DISPLAY, "eglGetDisplay");
            int[] versions = new int[2];
            requireEgl(EGL14.eglInitialize(candidate, versions, 0, versions, 1), "eglInitialize");
            sharedDisplay = candidate;
        }
        displayUsers++;
        return sharedDisplay;
    }

    private static synchronized void releaseDisplay(EGLDisplay ownedDisplay) {
        if (displayUsers < 1 || !ownedDisplay.equals(sharedDisplay)) {
            throw new IllegalStateException("GPU display lease ownership mismatch");
        }
        if (--displayUsers == 0) {
            EGLDisplay last = sharedDisplay;
            sharedDisplay = EGL14.EGL_NO_DISPLAY;
            requireEgl(EGL14.eglTerminate(last), "eglTerminate final GPU display lease");
        }
    }

    private static void requireEgl(boolean ok, String operation) {
        if (!ok) throw new IllegalStateException(operation + " failed, EGL=" + Integer.toHexString(EGL14.eglGetError()));
    }

    private static void checkGl(String operation) {
        int error = GLES31.glGetError();
        if (error != GLES31.GL_NO_ERROR) {
            throw new IllegalStateException(operation + " failed, GL=" + Integer.toHexString(error));
        }
    }

    private static int program(String source) {
        int shader = GLES31.glCreateShader(GLES31.GL_COMPUTE_SHADER);
        if (shader == 0) throw new IllegalStateException("cannot allocate compute shader");
        int result = 0;
        try {
            GLES31.glShaderSource(shader, source);
            GLES31.glCompileShader(shader);
            int[] ok = new int[1];
            GLES31.glGetShaderiv(shader, GLES31.GL_COMPILE_STATUS, ok, 0);
            if (ok[0] != GLES31.GL_TRUE) throw new IllegalStateException("compute compilation: " + GLES31.glGetShaderInfoLog(shader));
            result = GLES31.glCreateProgram();
            if (result == 0) throw new IllegalStateException("cannot allocate compute program");
            GLES31.glAttachShader(result, shader);
            GLES31.glLinkProgram(result);
            GLES31.glGetProgramiv(result, GLES31.GL_LINK_STATUS, ok, 0);
            if (ok[0] != GLES31.GL_TRUE) throw new IllegalStateException("compute link: " + GLES31.glGetProgramInfoLog(result));
            checkGl("compute program build");
            return result;
        } catch (RuntimeException | Error e) {
            if (result != 0) GLES31.glDeleteProgram(result);
            throw e;
        } finally {
            GLES31.glDeleteShader(shader);
        }
    }

    private static ByteBuffer direct(float[] data) {
        ByteBuffer bytes = ByteBuffer.allocateDirect(data.length * 4).order(ByteOrder.nativeOrder());
        for (float f : data) bytes.putFloat(f);
        bytes.flip();
        return bytes;
    }

    private static void upload(int buffer, float[] data, int usage) {
        GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER, buffer);
        GLES31.glBufferData(GLES31.GL_SHADER_STORAGE_BUFFER, data.length * 4, direct(data), usage);
        checkGl("SSBO data upload");
    }

    private static float[] read(int buffer, int count) {
        GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER, buffer);
        Buffer mapped = GLES31.glMapBufferRange(GLES31.GL_SHADER_STORAGE_BUFFER, 0,
                count * 4, GLES31.GL_MAP_READ_BIT);
        if (!(mapped instanceof ByteBuffer)) throw new IllegalStateException("SSBO readback mapping unavailable");
        float[] values = new float[count];
        RuntimeException failure = null;
        try {
            ByteBuffer bytes = ((ByteBuffer) mapped).order(ByteOrder.nativeOrder());
            bytes.position(0);
            for (int i = 0; i < count; i++) {
                values[i] = bytes.getFloat();
                if (!HcsnModel.finite(values[i])) throw new ArithmeticException("nonfinite GPU output or untouched sentinel");
            }
        } catch (RuntimeException e) { failure = e; }
        boolean unmapped = GLES31.glUnmapBuffer(GLES31.GL_SHADER_STORAGE_BUFFER);
        if (failure != null) throw failure;
        if (!unmapped) throw new IllegalStateException("SSBO readback became invalid");
        checkGl("SSBO readback");
        return values;
    }

    private static void remaining(long deadlineNanos) {
        if (System.nanoTime() >= deadlineNanos) throw new IllegalStateException("original numeric deadline expired");
    }

    /** The deadline is caller-owned. A blocked driver is not an interruptible timeout. */
    public HcsnStep step(float[] input, float[] state, long deadlineNanos) {
        if (Thread.currentThread() != owner || closed) throw new IllegalStateException("wrong thread or closed GPU owner");
        HcsnModel.validateInput(input);
        HcsnModel.validateState(state);
        remaining(deadlineNanos);
        // Another checkpoint or GLES client may have changed this thread's
        // current context since construction. GL object names are context-local:
        // never issue this model's commands against whichever context is current.
        requireEgl(EGL14.eglMakeCurrent(display, surface, surface, context),
                "eglMakeCurrent for HCSN forward");
        long started = System.nanoTime();
        upload(buffers[1], input, GLES31.GL_DYNAMIC_DRAW);
        upload(buffers[2], state, GLES31.GL_DYNAMIC_DRAW);
        float[] sentinelState = new float[96], sentinelHeads = new float[HcsnModel.HEADS];
        java.util.Arrays.fill(sentinelState, Float.NaN);
        java.util.Arrays.fill(sentinelHeads, Float.NaN);
        upload(buffers[3], sentinelState, GLES31.GL_DYNAMIC_COPY);
        upload(buffers[4], sentinelHeads, GLES31.GL_DYNAMIC_COPY);
        remaining(deadlineNanos);
        for (int i = 0; i < 4; i++) GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER, i, buffers[i]);
        GLES31.glUseProgram(transitionProgram);
        GLES31.glDispatchCompute(1, 1, 1);
        GLES31.glMemoryBarrier(GLES31.GL_SHADER_STORAGE_BARRIER_BIT);
        checkGl("HCSN transition dispatch");
        GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER, 0, buffers[0]);
        GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER, 1, buffers[3]);
        GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER, 2, buffers[4]);
        GLES31.glUseProgram(headProgram);
        GLES31.glDispatchCompute(1, 1, 1);
        GLES31.glMemoryBarrier(GLES31.GL_SHADER_STORAGE_BARRIER_BIT | GLES31.GL_BUFFER_UPDATE_BARRIER_BIT);
        GLES31.glFinish();
        checkGl("HCSN head dispatch and completion");
        remaining(deadlineNanos);
        float[] complete = read(buffers[3], 96);
        float[] next = java.util.Arrays.copyOf(complete, HcsnModel.STATE);
        float[] heads = read(buffers[4], HcsnModel.HEADS);
        HcsnModel.validateState(next);
        remaining(deadlineNanos);
        return new HcsnStep(next, heads, System.nanoTime() - started);
    }

    @Override public void close() {
        if (closed) return;
        if (Thread.currentThread() != owner) throw new IllegalStateException("GPU cleanup requires original thread");
        closed = true;
        if (!initialized) return;
        boolean ok = true;
        if (context != EGL14.EGL_NO_CONTEXT && surface != EGL14.EGL_NO_SURFACE
                && EGL14.eglMakeCurrent(display, surface, surface, context)) {
            if (transitionProgram != 0) GLES31.glDeleteProgram(transitionProgram);
            if (headProgram != 0) GLES31.glDeleteProgram(headProgram);
            GLES31.glDeleteBuffers(buffers.length, buffers, 0);
            ok = GLES31.glGetError() == GLES31.GL_NO_ERROR;
        }
        ok &= EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
        if (surface != EGL14.EGL_NO_SURFACE) ok &= EGL14.eglDestroySurface(display, surface);
        if (context != EGL14.EGL_NO_CONTEXT) ok &= EGL14.eglDestroyContext(display, context);
        RuntimeException releaseFailure = null;
        try { releaseDisplay(display); }
        catch (RuntimeException failure) { releaseFailure = failure; ok = false; }
        initialized = false;
        ok &= EGL14.eglReleaseThread();
        display = EGL14.EGL_NO_DISPLAY;
        context = EGL14.EGL_NO_CONTEXT;
        surface = EGL14.EGL_NO_SURFACE;
        if (!ok) {
            IllegalStateException failure = new IllegalStateException("GPU cleanup returned an unsuccessful EGL or GL result");
            if (releaseFailure != null) failure.addSuppressed(releaseFailure);
            throw failure;
        }
    }
}
