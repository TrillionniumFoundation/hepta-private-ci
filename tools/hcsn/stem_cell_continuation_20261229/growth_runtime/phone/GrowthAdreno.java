package org.trillionnium.hepta.growth;

import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES31;
import android.os.Build;
import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Current 26/27/28 feature stem; offscreen numerical inference only. */
public final class GrowthAdreno implements AutoCloseable {
    static final String[] FIELDS={"risk","evidence","progress","uncertainty","budget","dt"};
    static final String[] ACTIONS={"ACT","WAIT","OBSERVE","STOP"};
    static final int STRIDE=121;
    static final double BUDGET=3e-5;
    final int[] buffers=new int[4];
    EGLDisplay display=EGL14.EGL_NO_DISPLAY;
    EGLContext context=EGL14.EGL_NO_CONTEXT;
    EGLSurface surface=EGL14.EGL_NO_SURFACE;
    int program;
    boolean initialized,closed;
    final Thread owner=Thread.currentThread();
    final JSONObject device=new JSONObject();
    final long deadline=System.nanoTime()+30_000_000_000L;

    static void require(boolean ok,String what){if(!ok)throw new IllegalStateException(what);}
    static void finite(double value){require(!Double.isNaN(value)&&!Double.isInfinite(value),"nonfinite input/output");}
    static void gl(String what){int e=GLES31.glGetError();require(e==GLES31.GL_NO_ERROR,what+": GL "+e);}
    static String hash(byte[] value)throws Exception {
        byte[] digest=MessageDigest.getInstance("SHA-256").digest(value);
        StringBuilder b=new StringBuilder();for(byte x:digest)b.append(String.format(Locale.ROOT,"%02x",x&255));return b.toString();
    }
    static ByteBuffer direct(float[] values){ByteBuffer b=ByteBuffer.allocateDirect(values.length*4).order(ByteOrder.nativeOrder());for(float x:values)b.putFloat(x);b.flip();return b;}
    static ByteBuffer direct(int[] values){ByteBuffer b=ByteBuffer.allocateDirect(values.length*4).order(ByteOrder.nativeOrder());for(int x:values)b.putInt(x);b.flip();return b;}
    static JSONArray json(float[] values)throws Exception{JSONArray a=new JSONArray();for(float x:values){finite(x);a.put((double)x);}return a;}
    static String floatsHash(float[] values)throws Exception{ByteBuffer b=ByteBuffer.allocate(values.length*4).order(ByteOrder.LITTLE_ENDIAN);for(float x:values)b.putFloat(x);return hash(b.array());}
    void remaining(){require(System.nanoTime()<deadline,"numeric qualification deadline expired");}

    GrowthAdreno(String shader)throws Exception {
        try {
            display=EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
            require(display!=EGL14.EGL_NO_DISPLAY,"eglGetDisplay");
            int[] version=new int[2];
            require(EGL14.eglInitialize(display,version,0,version,1),"eglInitialize");initialized=true;
            require(EGL14.eglBindAPI(EGL14.EGL_OPENGL_ES_API),"eglBindAPI");
            int[] attrs={EGL14.EGL_SURFACE_TYPE,EGL14.EGL_PBUFFER_BIT,EGL14.EGL_RENDERABLE_TYPE,0x40,EGL14.EGL_RED_SIZE,8,EGL14.EGL_GREEN_SIZE,8,EGL14.EGL_BLUE_SIZE,8,EGL14.EGL_ALPHA_SIZE,8,EGL14.EGL_NONE};
            EGLConfig[] configs=new EGLConfig[1];int[] count=new int[1];
            require(EGL14.eglChooseConfig(display,attrs,0,configs,0,1,count,0)&&count[0]>0,"eglChooseConfig");
            context=EGL14.eglCreateContext(display,configs[0],EGL14.EGL_NO_CONTEXT,new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION,3,EGL14.EGL_NONE},0);
            require(context!=EGL14.EGL_NO_CONTEXT,"eglCreateContext");
            surface=EGL14.eglCreatePbufferSurface(display,configs[0],new int[]{EGL14.EGL_WIDTH,1,EGL14.EGL_HEIGHT,1,EGL14.EGL_NONE},0);
            require(surface!=EGL14.EGL_NO_SURFACE,"eglCreatePbufferSurface");
            require(EGL14.eglMakeCurrent(display,surface,surface,context),"eglMakeCurrent");
            String renderer=GLES31.glGetString(GLES31.GL_RENDERER);
            int[] v=new int[1];GLES31.glGetIntegerv(GLES31.GL_MAJOR_VERSION,v,0);int major=v[0];GLES31.glGetIntegerv(GLES31.GL_MINOR_VERSION,v,0);int minor=v[0];
            require(renderer!=null&&renderer.toLowerCase(Locale.ROOT).contains("adreno")&&(major>3||(major==3&&minor>=1)),"actual Adreno GLES3.1 required");
            device.put("manufacturer",Build.MANUFACTURER).put("model",Build.MODEL).put("sdk",Build.VERSION.SDK_INT)
                .put("vendor",GLES31.glGetString(GLES31.GL_VENDOR)).put("renderer",renderer)
                .put("version",GLES31.glGetString(GLES31.GL_VERSION)).put("shading_language",GLES31.glGetString(GLES31.GL_SHADING_LANGUAGE_VERSION))
                .put("surface","1x1 EGL PBUFFER; no native window");
            program=compile(shader);GLES31.glGenBuffers(buffers.length,buffers,0);gl("create buffers");
            for(int b:buffers)require(b!=0,"zero buffer name");
        }catch(Exception|Error e){try{close();}catch(Exception cleanup){e.addSuppressed(cleanup);}throw e;}
    }
    static int compile(String source){
        int shader=GLES31.glCreateShader(GLES31.GL_COMPUTE_SHADER),p=0;
        require(shader!=0,"create shader");
        try {
            GLES31.glShaderSource(shader,source);GLES31.glCompileShader(shader);int[] status=new int[1];GLES31.glGetShaderiv(shader,GLES31.GL_COMPILE_STATUS,status,0);
            require(status[0]==GLES31.GL_TRUE,"shader compile: "+GLES31.glGetShaderInfoLog(shader));
            p=GLES31.glCreateProgram();require(p!=0,"create program");GLES31.glAttachShader(p,shader);GLES31.glLinkProgram(p);
            GLES31.glGetProgramiv(p,GLES31.GL_LINK_STATUS,status,0);require(status[0]==GLES31.GL_TRUE,"shader link: "+GLES31.glGetProgramInfoLog(p));gl("compile");return p;
        }catch(RuntimeException|Error e){if(p!=0)GLES31.glDeleteProgram(p);throw e;}finally{GLES31.glDeleteShader(shader);}
    }
    void upload(int index,ByteBuffer values){GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,buffers[index]);GLES31.glBufferData(GLES31.GL_SHADER_STORAGE_BUFFER,values.remaining(),values,GLES31.GL_DYNAMIC_DRAW);gl("upload");}
    float[] read(int index,int count){
        GLES31.glBindBuffer(GLES31.GL_SHADER_STORAGE_BUFFER,buffers[index]);Buffer mapped=GLES31.glMapBufferRange(GLES31.GL_SHADER_STORAGE_BUFFER,0,count*4,GLES31.GL_MAP_READ_BIT);
        require(mapped instanceof ByteBuffer,"map buffer");float[] result=new float[count];
        try{ByteBuffer b=((ByteBuffer)mapped).order(ByteOrder.nativeOrder());b.position(0);for(int i=0;i<count;i++){result[i]=b.getFloat();finite(result[i]);}}
        finally{require(GLES31.glUnmapBuffer(GLES31.GL_SHADER_STORAGE_BUFFER),"unmap buffer");}gl("readback");return result;
    }
    static long words(double value){finite(value);require(value>=0,"negative seconds");return Double.doubleToRawLongBits(value==0?0.0:value);}
    static void metadata(JSONArray supplied,JSONObject frame,int stage,int[] out,int offset)throws Exception{
        require(supplied.length()==7,"metadata width");for(int i=0;i<7;i++){long n=supplied.getLong(i);require(n>=0&&n<=0xffffffffL,"unsigned metadata word");out[offset+i]=(int)n;}
        if(frame==null){require(stage==0,"missing metadata");for(int i=0;i<7;i++)require(out[offset+i]==0,"legacy bits");return;}
        require(frame.getString("provider_id").equals("8461bad58eb56c2aa65a691ca66776b024d7872d82fd9307d81c1143895e0786"),"provider identity");
        JSONObject data=frame.getJSONObject("metadata");String p=data.getString("profile");int profile=p.equals("legacy-v3")?0:p.equals("timestamped-v1")?1:p.equals("timed-action-v1")?2:-1;
        require(profile>=0&&profile<=stage,"profile generation");require(out[offset]==profile,"profile bits");
        String[] names={"observation_age_seconds","remaining_seconds","action_worst_case_seconds"};
        for(int i=0;i<3;i++){
            boolean expected=profile>0&&(i==0||profile==2);
            require(data.isNull(names[i])!=expected,"metadata presence");double value=expected?data.getDouble(names[i]):0;
            require(value>=0&&value<=(i==0?86400:3600),"seconds domain");long b=words(value);
            require(out[offset+1+i*2]==(int)(b>>>32)&&out[offset+2+i*2]==(int)b,"metadata bit binding");
        }
    }
    JSONObject runProfile(JSONObject profile,boolean boundary)throws Exception{
        remaining();int width=profile.getInt("width"),stage=profile.getInt("stage");require(width==26+stage&&stage>=0&&stage<=2,"width/generation");
        JSONArray cases=profile.getJSONArray("cases"),roles=profile.getJSONArray("weights");int count=cases.length();require(count>0&&count<=512&&roles.length()==11,"profile extents");
        float[] weights=new float[44*width],events=new float[count*12];int[] metadata=new int[count*14];
        for(int r=0;r<11;r++){JSONArray rows=roles.getJSONArray(r);require(rows.length()==4,"head rows");for(int a=0;a<4;a++){JSONArray row=rows.getJSONArray(a);require(row.length()==width,"head columns");for(int i=0;i<width;i++){double v=row.getDouble(i);finite(v);require(Math.abs(v)<=8,"weight bounds");weights[(r*4+a)*width+i]=(float)v;}}}
        for(int c=0;c<count;c++){
            JSONObject item=cases.getJSONObject(c);JSONArray ev=item.getJSONArray("events"),mw=item.getJSONArray("metadata_words");require(ev.length()==2&&mw.length()==2,"two raw events required");
            for(int t=0;t<2;t++){
                JSONObject event=ev.getJSONObject(t);for(int i=0;i<6;i++){double v=event.getDouble(FIELDS[i]);finite(v);require(v>=0&&v<=(i==5?3600:1),"event domain");events[(c*2+t)*6+i]=(float)v;}
                if(boundary){JSONArray w=mw.getJSONArray(t);require(w.length()==7&&w.getInt(0)==2,"boundary profile");metadata[(c*2+t)*7]=2;
                    String[] names={"age","remaining","cost"};for(int i=0;i<3;i++){long b=words(item.getDouble(names[i]));require(w.getLong(1+i*2)==(b>>>32)&&w.getLong(2+i*2)==(b&0xffffffffL),"boundary bit binding");metadata[(c*2+t)*7+1+i*2]=(int)(b>>>32);metadata[(c*2+t)*7+2+i*2]=(int)b;}
                }else metadata(mw.getJSONArray(t),item.has("metadata")?item.getJSONArray("metadata").getJSONObject(t):null,stage,metadata,(c*2+t)*7);
            }
        }
        float[] sentinel=new float[count*2*STRIDE];Arrays.fill(sentinel,Float.NaN);
        upload(0,direct(events));upload(1,direct(weights));upload(2,direct(metadata));upload(3,direct(sentinel));
        long started=System.nanoTime();remaining();for(int i=0;i<4;i++)GLES31.glBindBufferBase(GLES31.GL_SHADER_STORAGE_BUFFER,i,buffers[i]);
        GLES31.glUseProgram(program);GLES31.glUniform1ui(GLES31.glGetUniformLocation(program,"case_count"),count);GLES31.glUniform1ui(GLES31.glGetUniformLocation(program,"width"),width);
        GLES31.glDispatchCompute((count+31)/32,1,1);GLES31.glMemoryBarrier(GLES31.GL_SHADER_STORAGE_BARRIER_BIT|GLES31.GL_BUFFER_UPDATE_BARRIER_BIT);GLES31.glFinish();gl("dispatch and finish");remaining();
        float[] actual=read(3,sentinel.length),retained=read(1,weights.length);long elapsed=System.nanoTime()-started;
        for(int i=0;i<weights.length;i++)require(Float.floatToRawIntBits(weights[i])==Float.floatToRawIntBits(retained[i]),"GPU weights changed");
        int cpuMatches=0,targetMatches=0,ruleMatches=0,zeros=0,zeroExact=0,boundaryMatches=0;
        double maxState=0,maxFeatures=0,maxHeads=0,maxClock=0;JSONArray observations=new JSONArray();
        for(int c=0;c<count;c++){
            JSONObject item=cases.getJSONObject(c);JSONArray ticks=new JSONArray();
            for(int t=0;t<2;t++){
                int at=(c*2+t)*STRIDE;float[] values=Arrays.copyOfRange(actual,at,at+STRIDE);ticks.put(json(values));
                int action=(int)values[116];require(action>=0&&action<4&&values[116]==action,"GPU action domain");
                if(values[116]==values[119])ruleMatches++;
                if(values[120]==1){zeros++;boolean exact=true;for(int h=0;h<44;h++)exact&=Float.floatToRawIntBits(values[28+h])==Float.floatToRawIntBits(values[72+h]);if(exact)zeroExact++;}
                if(boundary){JSONArray expected=item.getJSONArray("expected");if(values[26]==(expected.getBoolean(0)?1:0)&&values[27]==(expected.getBoolean(1)?1:0))boundaryMatches++;}
                else{
                    JSONObject ref=item.getJSONArray("reference").getJSONObject(t);JSONArray sf=ref.getJSONArray("state"),ff=ref.getJSONArray("features"),hh=ref.getJSONArray("heads");
                    require(sf.length()==20&&ff.length()==width&&hh.length()==11,"reference extents");
                    for(int i=0;i<20;i++)maxState=Math.max(maxState,Math.abs(values[6+i]-sf.getDouble(i)));
                    for(int i=0;i<width;i++)maxFeatures=Math.max(maxFeatures,Math.abs(values[i]-ff.getDouble(i)));
                    for(int h=0;h<44;h++)maxHeads=Math.max(maxHeads,Math.abs(values[28+h]-hh.getJSONArray(h/4).getDouble(h%4)));
                    maxClock=Math.max(maxClock,Math.abs(values[118]-ref.getDouble("clock")));
                    if(ACTIONS[action].equals(ref.getString("action")))cpuMatches++;
                    if(t==1&&ACTIONS[action].equals(item.getString("expected")))targetMatches++;
                }
            }
            observations.put(new JSONObject().put("name",item.getString("name")).put("values",ticks));
        }
        boolean passed=boundary?boundaryMatches==count*2:cpuMatches==count*2&&ruleMatches==count*2&&zeros==zeroExact&&maxState<=BUDGET&&maxFeatures<=BUDGET&&maxHeads<=BUDGET&&maxClock<=BUDGET;
        return new JSONObject().put("name",profile.getString("name")).put("width",width).put("cases",count).put("raw_events",count*2)
            .put("source_model_id",profile.getString("source_model_id")).put("passed",passed).put("gpu_weights_unchanged",true)
            .put("gpu_weight_f32_sha256",floatsHash(weights)).put("all_output_f32_sha256",floatsHash(actual))
            .put("maximum_absolute_error",new JSONObject().put("state",maxState).put("features",maxFeatures).put("heads",maxHeads).put("clock",maxClock))
            .put("cpu_action_matches",cpuMatches).put("target_action_matches",targetMatches).put("same_information_rule_matches",ruleMatches)
            .put("old_zero_support_events",zeros).put("old_zero_support_exact_events",zeroExact).put("boundary_matches",boundaryMatches)
            .put("synchronized_dispatch_readback_ns",elapsed).put("observations",observations);
    }
    @Override public void close(){
        if(closed)return;require(Thread.currentThread()==owner,"GPU owner thread");closed=true;if(!initialized)return;boolean ok=true;
        if(context!=EGL14.EGL_NO_CONTEXT&&surface!=EGL14.EGL_NO_SURFACE&&EGL14.eglMakeCurrent(display,surface,surface,context)){
            if(program!=0)GLES31.glDeleteProgram(program);GLES31.glDeleteBuffers(buffers.length,buffers,0);ok=GLES31.glGetError()==GLES31.GL_NO_ERROR;
        }
        ok=EGL14.eglMakeCurrent(display,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_SURFACE,EGL14.EGL_NO_CONTEXT)&&ok;
        if(surface!=EGL14.EGL_NO_SURFACE)ok=EGL14.eglDestroySurface(display,surface)&&ok;
        if(context!=EGL14.EGL_NO_CONTEXT)ok=EGL14.eglDestroyContext(display,context)&&ok;
        ok=EGL14.eglTerminate(display)&&ok;EGL14.eglReleaseThread();require(ok,"EGL cleanup");
    }
    public static void main(String[] args)throws Exception{
        require(args.length==5,"input shader output input_sha256 shader_sha256 required");
        JSONObject report=new JSONObject();int exit=1;
        try{
            byte[] raw=Files.readAllBytes(Paths.get(args[0])),shader=Files.readAllBytes(Paths.get(args[1]));require(raw.length<8*1024*1024&&shader.length<65536,"input extent");
            require(hash(raw).equals(args[3])&&hash(shader).equals(args[4]),"input/shader content binding");
            JSONObject input=new JSONObject(new String(raw,StandardCharsets.UTF_8));require(input.getString("schema").equals("hepta.hcsn.growth-runtime.adreno-input.v1"),"input schema");
            require(input.getDouble("absolute_error_budget")==BUDGET,"fixed error budget");JSONArray profiles=input.getJSONArray("profiles");require(profiles.length()==4,"original before/after and27/28 profiles required");
            JSONArray results=new JSONArray();boolean passed=true;
            try(GrowthAdreno gpu=new GrowthAdreno(new String(shader,StandardCharsets.UTF_8))){
                for(int i=0;i<profiles.length();i++){JSONObject result=gpu.runProfile(profiles.getJSONObject(i),false);passed&=result.getBoolean("passed");results.put(result);}
                JSONObject last=profiles.getJSONObject(3),boundary=new JSONObject().put("name","binary64-boundaries").put("stage",2).put("width",28)
                    .put("source_model_id",last.getString("source_model_id")).put("weights",last.getJSONArray("weights")).put("cases",input.getJSONArray("metadata_boundaries"));
                JSONObject b=gpu.runProfile(boundary,true);passed&=b.getBoolean("passed");report.put("metadata_boundaries",b).put("device",gpu.device);
            }
            report.put("schema","hepta.hcsn.growth-runtime.adreno-qualification.v1").put("passed",passed).put("profiles",results)
                .put("input_sha256",hash(raw)).put("shader_sha256",hash(shader)).put("absolute_error_budget",BUDGET)
                .put("gpu_executed",true).put("cpu_fallback",false).put("optimizer_steps",0).put("backward_calls",0).put("training",false)
                .put("gpu_cleanup_succeeded",true).put("raw_events_per_case",2).put("internal_deadline_ms",30000)
                .put("scope","GPU analytic channels, physical-time dynamics, memory, features, exact binary64 metadata predicates, all 11 heads and actions")
                .put("metadata_profile","nonnegative IEEE binary64 unsigned high/low order on GPU; no f32 seconds conversion")
                .put("arithmetic_profile","GLES31 highp f32; distinct from HIA Q24 V1 and desktop Torch")
                .put("app_install_operations",0).put("activity_launch_operations",0).put("input_operations",0).put("screen_capture_operations",0);
            exit=passed?0:1;
        }catch(Throwable error){report.put("passed",false).put("error",error.toString());error.printStackTrace();exit=2;}
        Files.write(Paths.get(args[2]),(report.toString(2)+"\n").getBytes(StandardCharsets.UTF_8));
        JSONObject summary=new JSONObject(report.toString());summary.remove("profiles");summary.remove("metadata_boundaries");System.out.println(summary.toString());System.exit(exit);
    }
}
