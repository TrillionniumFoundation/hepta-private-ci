package android.opengl;
import java.nio.*;import java.util.*;
public final class GLES31 {
 public static final int GL_VENDOR=7936,GL_RENDERER=7937,GL_VERSION=7938,GL_SHADING_LANGUAGE_VERSION=35724,GL_MAJOR_VERSION=33307,GL_MINOR_VERSION=33308,GL_MAX_SHADER_STORAGE_BLOCK_SIZE=37086,GL_MAX_SHADER_STORAGE_BUFFER_BINDINGS=37085,GL_COMPUTE_SHADER=37305,GL_COMPILE_STATUS=35713,GL_LINK_STATUS=35714,GL_TRUE=1,GL_SHADER_STORAGE_BUFFER=37074,GL_STATIC_DRAW=35044,GL_DYNAMIC_DRAW=35048,GL_DYNAMIC_COPY=35050,GL_NO_ERROR=0,GL_MAP_READ_BIT=1,GL_SHADER_STORAGE_BARRIER_BIT=8192,GL_BUFFER_UPDATE_BARRIER_BIT=512;
 public static String fault="";public static long dispatches,finishes,maps,unmaps,deletedBuffers,deletedPrograms;public static Runnable finishHook;
 static final class State {
  int nextBuffer=1,nextProgram=1,nextShader=1,buffer,program;
  final Map<Integer,byte[]> buffers=new HashMap<>();
  final Map<Integer,String> shaders=new HashMap<>(),programs=new HashMap<>();
  final Map<Integer,Integer> bindings=new HashMap<>(),uniforms=new HashMap<>();
  final Set<Integer> mapped=new HashSet<>();
 }
 static final Map<EGLContext,State> states=new IdentityHashMap<>();
 static State s(){
  EGLContext c=EGL14.eglGetCurrentContext();
  if(c==EGL14.EGL_NO_CONTEXT||!EGL14.contexts.contains(c)||!EGL14.initialized)throw new IllegalStateException("MOCK GL used without owned current context");
  return states.computeIfAbsent(c,x->new State());
 }
 public static String glGetString(int name){s();return name==GL_VENDOR?"HOST MOCK Qualcomm":name==GL_RENDERER?(fault.equals("renderer")?"HOST non-Adreno rejected".replace("Adreno","Vendor"):"Adreno HOST MOCK NO GPU"):name==GL_VERSION?"OpenGL ES 3.1 HOST MOCK":"OpenGL ES GLSL ES 3.10 HOST MOCK";}
 public static void glGetIntegerv(int name,int[] value,int off){s();value[off]=name==GL_MAJOR_VERSION?3:name==GL_MINOR_VERSION?1:name==GL_MAX_SHADER_STORAGE_BLOCK_SIZE?(fault.equals("capacity")?1024:1<<24):8;}
 public static int glGetError(){return 0;}
 public static int glCreateShader(int type){State s=s();int n=s.nextShader++;s.shaders.put(n,"");return n;}
 public static void glShaderSource(int sh,String src){s().shaders.put(sh,src);}
 public static void glCompileShader(int sh){s();}
 public static void glGetShaderiv(int sh,int pname,int[] out,int o){s();out[o]=fault.equals("compile")?0:1;}
 public static String glGetShaderInfoLog(int sh){return "HOST mock compile result";}
 public static int glCreateProgram(){State s=s();int n=s.nextProgram++;s.programs.put(n,"");return n;}
 public static void glAttachShader(int p,int sh){State s=s();s.programs.put(p,s.shaders.get(sh));}
 public static void glLinkProgram(int p){s();}
 public static void glGetProgramiv(int p,int pname,int[] out,int o){s();out[o]=fault.equals("link")?0:1;}
 public static String glGetProgramInfoLog(int p){return "HOST mock link result";}
 public static void glDeleteShader(int sh){s().shaders.remove(sh);}
 public static void glDeleteProgram(int p){State s=s();if(s.programs.remove(p)!=null)deletedPrograms++;}
 public static int glGetUniformLocation(int p,String name){s();switch(name){case "rows":return 1;case "cols":return 2;case "weightOffset":return 3;case "biasOffset":return 4;default:return -1;}}
 public static void glUniform1i(int location,int value){s().uniforms.put(location,value);}
 public static void glGenBuffers(int n,int[] out,int off){State s=s();for(int i=0;i<n;i++){out[off+i]=s.nextBuffer++;s.buffers.put(out[off+i],new byte[0]);}}
 public static void glDeleteBuffers(int n,int[] values,int off){State s=s();for(int i=0;i<n;i++)if(s.buffers.remove(values[off+i])!=null)deletedBuffers++;}
 public static void glBindBuffer(int target,int id){State s=s();if(!s.buffers.containsKey(id))throw new IllegalStateException("MOCK foreign buffer id");s.buffer=id;}
 public static void glBufferData(int target,int bytes,Buffer input,int usage){
  State s=s();ByteBuffer b=((ByteBuffer)input).duplicate();byte[] v=new byte[bytes];b.get(v);s.buffers.put(s.buffer,v);
 }
 public static void glBindBufferBase(int target,int index,int buffer){State s=s();if(!s.buffers.containsKey(buffer))throw new IllegalStateException("MOCK foreign base buffer");s.bindings.put(index,buffer);}
 public static void glUseProgram(int p){State s=s();if(!s.programs.containsKey(p))throw new IllegalStateException("MOCK foreign program id");s.program=p;}
 public static void glDispatchCompute(int gx,int gy,int gz){
  State s=s();dispatches++;
  if(fault.equals("no-write"))return;
  if(!s.programs.get(s.program).contains("weightOffset"))throw new IllegalStateException("MOCK only dense shader supported");
  int rows=s.uniforms.get(1),cols=s.uniforms.get(2),wo=s.uniforms.get(3),bo=s.uniforms.get(4);
  if(gx!=(rows+31)/32||gy!=1||gz!=1)throw new IllegalStateException("MOCK launch grid");
  FloatBuffer w=ByteBuffer.wrap(s.buffers.get(s.bindings.get(0))).order(ByteOrder.nativeOrder()).asFloatBuffer();
  FloatBuffer x=ByteBuffer.wrap(s.buffers.get(s.bindings.get(1))).order(ByteOrder.nativeOrder()).asFloatBuffer();
  ByteBuffer y=ByteBuffer.wrap(s.buffers.get(s.bindings.get(2))).order(ByteOrder.nativeOrder());
  for(int i=0;i<rows;i++){float sum=0;for(int j=0;j<cols;j++)sum=(float)(sum+(float)(w.get(wo+i*cols+j)*x.get(j)));y.putFloat(i*4,(float)(sum+(bo<0?0:w.get(bo+i))));}
 }
 public static void glMemoryBarrier(int mask){s();if((mask&GL_SHADER_STORAGE_BARRIER_BIT)==0)throw new IllegalStateException("MOCK missing storage barrier");}
 public static void glFinish(){s();finishes++;if(finishHook!=null)finishHook.run();}
 public static Buffer glMapBufferRange(int target,int offset,int length,int access){
  State s=s();maps++;if(fault.equals("map"))return null;
  if(!s.mapped.add(s.buffer))throw new IllegalStateException("MOCK duplicate map");
  return ByteBuffer.wrap(Arrays.copyOfRange(s.buffers.get(s.buffer),offset,offset+length)).order(ByteOrder.nativeOrder());
 }
 public static boolean glUnmapBuffer(int target){State s=s();unmaps++;if(!s.mapped.remove(s.buffer))throw new IllegalStateException("MOCK unmap without map");return !fault.equals("unmap");}
 public static byte[] bufferBytes(EGLContext context,int buffer){return states.get(context).buffers.get(buffer).clone();}
 public static int liveBuffers(EGLContext context){State s=states.get(context);return s==null?0:s.buffers.size();}
}
