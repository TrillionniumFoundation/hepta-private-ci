package org.trillionnium.hepta.hcsn.renewal;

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
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Locale;

/** All production matrix arithmetic is this one GLES compute kernel; no CPU dot fallback. */
final class LeasedStemPhoneAdrenoDense implements LeasedStemDenseKernel {
    static final String SHADER =
        "#version 310 es\n"+
        "precision highp float; precision highp int;\n"+
        "layout(local_size_x=32) in;\n"+
        "layout(std430,binding=0) readonly buffer W { float w[]; };\n"+
        "layout(std430,binding=1) readonly buffer X { float x[]; };\n"+
        "layout(std430,binding=2) writeonly buffer Y { float y[]; };\n"+
        "uniform highp int rows,cols,weightOffset,biasOffset;\n"+
        "void main(){ uint r=gl_GlobalInvocationID.x;if(r>=uint(rows))return;\n"+
        "highp float v=0.0;for(int j=0;j<cols;j++){ v+=w[weightOffset+int(r)*cols+j]*x[j]; }\n"+
        "y[r]=v+(biasOffset<0?0.0:w[biasOffset+int(r)]); }\n";
    private final Thread owner=Thread.currentThread();
    private LeasedStemEglLease lease;
    private EGLDisplay display=EGL14.EGL_NO_DISPLAY;
    private EGLContext context=EGL14.EGL_NO_CONTEXT;
    private EGLSurface surface=EGL14.EGL_NO_SURFACE;
    private final int[] buffers=new int[3],offsets=new int[21];
    private int program,rowsUniform,colsUniform,weightUniform,biasUniform;
    private String profile="",vendor="",renderer="",version="",language="";
    private final String shaderSha=sha(SHADER.getBytes(StandardCharsets.UTF_8));
    private String weightsSha="";
    private boolean closed,cleanupKnown;
    private long dispatchAttempts,completedDense;
    private int major,minor,maxSsboBytes,maxSsboBindings;

    static LeasedStemPhoneAdrenoDense shared(double[][] arrays,double[] phone,long deadline,Class<?> legacy) {
        return new LeasedStemPhoneAdrenoDense(arrays,phone,deadline,legacy,false);
    }
    static LeasedStemPhoneAdrenoDense standalone(double[][] arrays,double[] phone,long deadline) {
        return new LeasedStemPhoneAdrenoDense(arrays,phone,deadline,null,true);
    }
    private LeasedStemPhoneAdrenoDense(double[][] arrays,double[] phone,long deadline,Class<?> legacy,boolean isolated) {
        float[] weights=weights(arrays,phone);
        Binding prior=Binding.current();
        try {
            remaining(deadline);
            lease=isolated?LeasedStemEglLease.standalone():LeasedStemEglLease.shared(legacy);
            display=lease.display;
            requireEgl(EGL14.eglBindAPI(EGL14.EGL_OPENGL_ES_API),"bind GLES API");
            EGLConfig[] configs=new EGLConfig[1];int[] count=new int[1];
            int[] attrs={EGL14.EGL_SURFACE_TYPE,EGL14.EGL_PBUFFER_BIT,EGL14.EGL_RENDERABLE_TYPE,0x40,
                EGL14.EGL_RED_SIZE,8,EGL14.EGL_GREEN_SIZE,8,EGL14.EGL_BLUE_SIZE,8,EGL14.EGL_ALPHA_SIZE,8,EGL14.EGL_NONE};
            requireEgl(EGL14.eglChooseConfig(display,attrs,0,configs,0,1,count,0)&&count[0]>0,"ES3 pbuffer config");
            context=EGL14.eglCreateContext(display,configs[0],EGL14.EGL_NO_CONTEXT,
                    new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION,3,EGL14.EGL_NONE},0);
            requireEgl(context!=null&&!context.equals(EGL14.EGL_NO_CONTEXT),"create GLES context");
            surface=EGL14.eglCreatePbufferSurface(display,configs[0],
                    new int[]{EGL14.EGL_WIDTH,1,EGL14.EGL_HEIGHT,1,EGL14.EGL_NONE},0);
            requireEgl(surface!=null&&!surface.equals(EGL14.EGL_NO_SURFACE),"create pbuffer");
            bind();
            vendor=required(GLES31.glGetString(GLES31.GL_VENDOR),"GL vendor");
            renderer=required(GLES31.glGetString(GLES31.GL_RENDERER),"GL renderer");
            version=required(GLES31.glGetString(GLES31.GL_VERSION),"GL version");
            language=required(GLES31.glGetString(GLES31.GL_SHADING_LANGUAGE_VERSION),"GLSL version");
            int[] value=new int[1];
            GLES31.glGetIntegerv(GLES31.GL_MAJOR_VERSION,value,0);major=value[0];
            GLES31.glGetIntegerv(GLES31.GL_MINOR_VERSION,value,0);minor=value[0];
            GLES31.glGetIntegerv(GLES31.GL_MAX_SHADER_STORAGE_BLOCK_SIZE,value,0);maxSsboBytes=value[0];
            GLES31.glGetIntegerv(GLES31.GL_MAX_SHADER_STORAGE_BUFFER_BINDINGS,value,0);maxSsboBindings=value[0];
            checkGl("GLES capabilities");
            require(major>3||(major==3&&minor>=1),"GLES 3.1 required");
            require(renderer.toLowerCase(Locale.ROOT).contains("adreno"),"actual Adreno renderer required");
            require(maxSsboBytes>=39368*4&&maxSsboBindings>=3,"complete stem plus phone SSBO capacity required");
            program=program(SHADER);
            rowsUniform=uniform("rows");colsUniform=uniform("cols");
            weightUniform=uniform("weightOffset");biasUniform=uniform("biasOffset");
            GLES31.glGenBuffers(3,buffers,0);checkGl("allocate dense buffers");
            for(int b:buffers)require(b!=0,"nonzero dense buffer");
            upload(buffers[0],weights,GLES31.GL_STATIC_DRAW);
            upload(buffers[1],new float[71],GLES31.GL_DYNAMIC_DRAW);
            upload(buffers[2],new float[64],GLES31.GL_DYNAMIC_COPY);
            profile="adreno-gles31-stem-plus-phone-highp-f32-v1;rounding=driver-defined;shader="+shaderSha
                +"\n"+lease.profile+"\nvendor="+vendor+"\nrenderer="+renderer+"\nversion="+version
                +"\nshadingLanguage="+language+"\nmajor="+major+"\nminor="+minor
                +"\nmaxSsboBytes="+maxSsboBytes+"\nmaxSsboBindings="+maxSsboBindings;
            remaining(deadline);prior.restore(display);
        } catch(RuntimeException|Error failure) {
            try {cleanup(prior);}catch(RuntimeException|Error clean){failure.addSuppressed(clean);}
            throw new IllegalStateException("Adreno dense initialization failed; no fallback; vendor="+vendor
                    +";renderer="+renderer+";version="+version,failure);
        }
    }
    private float[] weights(double[][] arrays,double[] phone) {
        require(arrays!=null&&arrays.length==21,"complete parsed parameter arrays");
        float[] flat=new float[39368];int count=0;
        for(int i=0;i<19;i++) {
            offsets[i]=count;int expected=i==0?2048:i==18?1988:i%2==1?64:4096;
            require(arrays[i]!=null&&arrays[i].length==expected,"dense parameter shape");
            for(double value:arrays[i]) {
                float f=(float)value;
                require(finite(f)&&value==(double)f,"stored F32 parameter required");
                flat[count++]=f;
            }
        }
        require(count==37380,"original dense prefix unchanged");
        offsets[20]=count;
        require(phone!=null&&phone.length==1988,"separate phone weight shape");
        for(int i=0;i<phone.length;i++) {
            float f=(float)phone[i];
            require(finite(f)&&phone[i]==(double)f,"stored F32 phone coefficient");
            int row=i/71,column=i%71;
            if(row<21||row>23||column==68||column==69)require(f==0,"phone protected coefficients");
            flat[count++]=f;
        }
        require(count==flat.length,"complete original plus independent phone payload");
        ByteBuffer b=ByteBuffer.allocate(flat.length*4).order(ByteOrder.LITTLE_ENDIAN);
        for(float f:flat)b.putFloat(f);weightsSha=sha(b.array());return flat;
    }
    @Override public double[] dense(int index,double[] input,long deadline) {
        requireOwner();require(!closed,"dense backend closed");remaining(deadline);
        require(index>=0&&index<=20&&index%2==0,"explicit stem or independent phone dense slot");
        int rows=(index==18||index==20)?28:64,cols=index==0?32:(index==18||index==20)?71:64;
        require(input!=null&&input.length==cols,"dense input shape");
        float[] x=new float[cols];
        for(int i=0;i<cols;i++){x[i]=(float)input[i];require(finite(x[i])&&Double.isFinite(input[i]),"finite FP32 dense input");}
        Binding prior=Binding.current();
        try {
            bind();
            upload(buffers[1],x,GLES31.GL_DYNAMIC_DRAW);
            float[] sentinel=new float[64];Arrays.fill(sentinel,Float.NaN);
            upload(buffers[2],sentinel,GLES31.GL_DYNAMIC_COPY);
            for(int i=0;i<3;i++)GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER,i,buffers[i]);
            GLES31.glUseProgram(program);
            GLES31.glUniform1i(rowsUniform,rows);GLES31.glUniform1i(colsUniform,cols);
            GLES31.glUniform1i(weightUniform,offsets[index]);
            GLES31.glUniform1i(biasUniform,(index==18||index==20)?-1:offsets[index+1]);
            checkGl("dense dispatch preparation");remaining(deadline);
            dispatchAttempts++;
            GLES31.glDispatchCompute((rows+31)/32,1,1);
            GLES31.glMemoryBarrier(GLES31.GL_SHADER_STORAGE_BARRIER_BIT|GLES31.GL_BUFFER_UPDATE_BARRIER_BIT);
            GLES31.glFinish();checkGl("dense dispatch and drain");
            remaining(deadline);
            double[] output=read(buffers[2],rows);
            remaining(deadline);completedDense++;return output;
        } finally {prior.restore(display);}
    }
    private void bind() {
        requireEgl(EGL14.eglBindAPI(EGL14.EGL_OPENGL_ES_API),"bind owning GLES API");
        requireEgl(EGL14.eglMakeCurrent(display,surface,surface,context),"bind owning dense context");
    }
    @Override public String runtimeProfile(){return profile;}
    @Override public String diagnostics() {
        return "shader="+shaderSha+";weights="+weightsSha+";dispatchAttempts="+dispatchAttempts
            +";completedDense="+completedDense+";closed="+closed+";cleanupKnown="+cleanupKnown
            +";profile="+profile;
    }
    @Override public void close() {
        requireOwner();if(closed)return;cleanup(Binding.current());
    }
    private void cleanup(Binding prior) {
        requireOwner();if(closed)return;closed=true;Throwable failure=null;
        try {
            if(context!=null&&!context.equals(EGL14.EGL_NO_CONTEXT)
                    &&surface!=null&&!surface.equals(EGL14.EGL_NO_SURFACE)) {
                bind();
                if(program!=0)GLES31.glDeleteProgram(program);
                GLES31.glDeleteBuffers(3,buffers,0);checkGl("delete owned dense objects");
            }
        } catch(RuntimeException|Error e){failure=e;}
        try {
            if(display!=null&&!display.equals(EGL14.EGL_NO_DISPLAY))
                prior.restoreExcluding(display,context);
        } catch(RuntimeException|Error e){failure=append(failure,e);}
        try {
            if(surface!=null&&!surface.equals(EGL14.EGL_NO_SURFACE))
                requireEgl(EGL14.eglDestroySurface(display,surface),"destroy owned dense surface");
        } catch(RuntimeException|Error e){failure=append(failure,e);}
        try {
            if(context!=null&&!context.equals(EGL14.EGL_NO_CONTEXT))
                requireEgl(EGL14.eglDestroyContext(display,context),"destroy owned dense context");
        } catch(RuntimeException|Error e){failure=append(failure,e);}
        try {if(lease!=null)lease.close();}
        catch(RuntimeException|Error e){failure=append(failure,e);}
        // Never eglReleaseThread: the thread may still own another client's context.
        display=EGL14.EGL_NO_DISPLAY;context=EGL14.EGL_NO_CONTEXT;surface=EGL14.EGL_NO_SURFACE;
        cleanupKnown=failure==null;
        if(failure!=null)throw new IllegalStateException("dense cleanup failed; resources not claimed clean",failure);
    }
    private static Throwable append(Throwable previous,Throwable next){if(previous==null)return next;previous.addSuppressed(next);return previous;}
    private void requireOwner(){require(Thread.currentThread()==owner,"dense driver requires original owner thread");}
    private int uniform(String name){int n=GLES31.glGetUniformLocation(program,name);checkGl("uniform "+name);require(n>=0,"active dense uniform "+name);return n;}
    private static int program(String source) {
        int shader=GLES31.glCreateShader(GLES31.GL_COMPUTE_SHADER),p=0;
        require(shader!=0,"allocate dense shader");
        try {
            GLES31.glShaderSource(shader,source);GLES31.glCompileShader(shader);
            int[] ok=new int[1];GLES31.glGetShaderiv(shader,GLES31.GL_COMPILE_STATUS,ok,0);
            require(ok[0]==GLES31.GL_TRUE,"dense shader compile "+GLES31.glGetShaderInfoLog(shader));
            p=GLES31.glCreateProgram();require(p!=0,"allocate dense program");
            GLES31.glAttachShader(p,shader);GLES31.glLinkProgram(p);
            GLES31.glGetProgramiv(p,GLES31.GL_LINK_STATUS,ok,0);
            require(ok[0]==GLES31.GL_TRUE,"dense link "+GLES31.glGetProgramInfoLog(p));checkGl("dense program build");return p;
        } catch(RuntimeException|Error e){if(p!=0)GLES31.glDeleteProgram(p);throw e;}
        finally {GLES31.glDeleteShader(shader);}
    }
    private static void upload(int id,float[] data,int usage) {
        ByteBuffer b=ByteBuffer.allocateDirect(data.length*4).order(ByteOrder.nativeOrder());
        for(float f:data)b.putFloat(f);b.flip();GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,id);
        GLES31.glBufferData(GLES31.GL_SHADER_STORAGE_BUFFER,data.length*4,b,usage);checkGl("dense SSBO upload");
    }
    private static double[] read(int id,int n) {
        GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,id);
        Buffer mapped=GLES31.glMapBufferRange(GLES31.GL_SHADER_STORAGE_BUFFER,0,n*4,GLES31.GL_MAP_READ_BIT);
        require(mapped instanceof ByteBuffer,"dense SSBO map");Throwable failure=null;
        try {
            ByteBuffer b=((ByteBuffer)mapped).order(ByteOrder.nativeOrder());b.position(0);
            double[] y=new double[n];
            for(int i=0;i<n;i++){float f=b.getFloat();require(finite(f),"nonfinite or untouched dense output");y[i]=f;}
            return y;
        } catch(RuntimeException|Error e){failure=e;throw e;}
        finally {
            try{require(GLES31.glUnmapBuffer(GLES31.GL_SHADER_STORAGE_BUFFER),"dense SSBO unmap");checkGl("dense SSBO read");}
            catch(RuntimeException|Error clean){if(failure!=null)failure.addSuppressed(clean);else throw clean;}
        }
    }
    private static final class Binding {
        final EGLDisplay display;final EGLContext context;final EGLSurface draw,read;final int api;
        private Binding(){display=EGL14.eglGetCurrentDisplay();context=EGL14.eglGetCurrentContext();draw=EGL14.eglGetCurrentSurface(EGL14.EGL_DRAW);read=EGL14.eglGetCurrentSurface(EGL14.EGL_READ);api=EGL14.eglQueryAPI();}
        static Binding current(){return new Binding();}
        void restore(EGLDisplay fallback){restoreExcluding(fallback,EGL14.EGL_NO_CONTEXT);}
        void restoreExcluding(EGLDisplay fallback,EGLContext excluded) {
            requireEgl(EGL14.eglBindAPI(api),"restore prior EGL API");
            if(context!=null&&!context.equals(EGL14.EGL_NO_CONTEXT)&&!context.equals(excluded))
                requireEgl(EGL14.eglMakeCurrent(display,draw,read,context),"restore prior foreign context");
            else requireEgl(EGL14.eglMakeCurrent(fallback,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_CONTEXT),"clear owned context");
        }
    }
    private static String required(String s,String name){require(s!=null&&!s.isEmpty()&&s.length()<4096&&s.indexOf('\n')<0&&s.indexOf('\r')<0,name);return s;}
    private static boolean finite(float f){return !Float.isNaN(f)&&!Float.isInfinite(f);}
    private static void remaining(long deadline){if(deadline-System.nanoTime()<=0)throw new IllegalStateException("original dense event deadline expired; no renewal");}
    private static void require(boolean ok,String message){if(!ok)throw new IllegalStateException(message);}
    private static void requireEgl(boolean ok,String message){if(!ok)throw new IllegalStateException(message+";EGL="+Integer.toHexString(EGL14.eglGetError()));}
    private static void checkGl(String message){int e=GLES31.glGetError();if(e!=GLES31.GL_NO_ERROR)throw new IllegalStateException(message+";GL="+Integer.toHexString(e));}
    private static String sha(byte[] b) {
        try {byte[] v=MessageDigest.getInstance("SHA-256").digest(b);StringBuilder s=new StringBuilder();for(byte x:v)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
        catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
}
