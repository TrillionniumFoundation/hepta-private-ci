package org.trillionnium.hepta.local;
import java.io.*;
import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.json.*;
import sun.misc.Unsafe;
/** Actual old/fixed worker, close and stream code, with explicit HOST boundaries. */
public final class ErrorHostFixture {
 static final String P="org.trillionnium.hepta.local.",B="org.trillionnium.hepta.background.";
 static final String TASK="0123456789abcdef0123456789abcdef",GEN="01234567-89ab-cdef-0123-456789abcdef";
 static final Unsafe U;static {try{Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);U=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 static Path root,current;static Object lastRun,lastSession;static Exception firstError,closeError;
 static String failWrite;static int releases,retires,saves,rpcs;static final List<String> checks=new ArrayList<>();
 static void check(boolean ok,String name){if(!ok)throw new AssertionError(name);checks.add(name);}
 static Object alloc(String name)throws Exception{return U.allocateInstance(Class.forName(name));}
 static Field field(Object o,String name)throws Exception{Class<?> c=o.getClass();while(c!=null){try{Field f=c.getDeclaredField(name);f.setAccessible(true);return f;}catch(NoSuchFieldException ignored){c=c.getSuperclass();}}throw new NoSuchFieldException(name);}
 static void set(Object o,String name,Object value)throws Exception{field(o,name).set(o,value);}
 static Object get(Object o,String name)throws Exception{return field(o,name).get(o);}
 static Object call(Object o,String name,Class<?>[] signature,Object... args)throws Exception{
  Method m=o.getClass().getDeclaredMethod(name,signature);m.setAccessible(true);try{return m.invoke(o,args);}catch(InvocationTargetException x){Throwable e=x.getCause();if(e instanceof Exception)throw (Exception)e;throw new AssertionError("actual method threw",e);}
 }
 static Object helper(String name,Class<?>[] signature,Object...args)throws Exception{
  Method m=Class.forName(P+"ExplicitReadOnlyErrorEvidence").getDeclaredMethod(name,signature);m.setAccessible(true);try{return m.invoke(null,args);}catch(InvocationTargetException e){throw new AssertionError(e.getCause());}
 }
 static JSONObject json(String name)throws Exception{return new JSONObject(Files.readString(current.resolve(name)));}
 static byte[] bytes(String name)throws Exception{return Files.readAllBytes(current.resolve(name));}
 static void fresh(String name)throws Exception{current=Files.createDirectory(root.resolve(name));lastRun=null;lastSession=null;releases=retires=saves=rpcs=0;failWrite=null;android.util.Log.warnings=0;android.util.Log.fail=false;android.os.SystemClock.now=100000;}
 public static void initRun(Object run,Object session,Object selected,String task,Object reservation)throws Exception{
  lastRun=run;set(run,"this$0",session);set(run,"selected",selected);set(run,"task",task);set(run,"generation",GEN);
  set(run,"nonce","e".repeat(64));set(run,"reservation",reservation);Object files=alloc(P+"QualificationScopeConfig$FilesRoot");set(files,"path",current.toFile());set(run,"files",files);
  set(run,"directory",current.toFile());set(run,"journal",current.resolve("explicit-readonly.active.v2.json").toFile());
  set(run,"created",100000L);set(run,"expires",190000L);set(run,"boot",86);
  Object scope=alloc(B+"PublicOwnGroupPolicy$Scope");set(scope,"sha256","b".repeat(64));set(run,"scope",scope);
  set(run,"scopeOwner",new Object());set(run,"live",alloc(B+"PublicOwnGroupPolicy$LiveLease"));
  set(run,"state","STARTING");set(run,"display",-1);set(run,"spawned",true);set(run,"output",new ByteArrayOutputStream());
  set(run,"broker",new HostProcess(new ByteArrayInputStream(new byte[0])));
 }
 public static void startRun()throws Exception{throw firstError;}
 public static void saveRun(Object run)throws Exception{saves++;if(!"CLEANUP_UNKNOWN".equals(get(run,"state")))throw new AssertionError("unexpected save state");}
 public static JSONObject rpc(String operation)throws Exception{rpcs++;if(!"close".equals(operation))throw new AssertionError("only original close is mocked");throw closeError;}
 public static void retireLease(){retires++;}
 public static void releaseSlot(boolean publication){if(!publication)throw new AssertionError("original empty-slot publication flag changed");releases++;}
 public static void writeNew(File file,byte[] data)throws Exception{
  Path path=file.toPath();if(!path.getParent().equals(current)||!path.normalize().equals(path))throw new IOException("HOST_FIXED_TASK_PATH");
  if(file.getName().equals(failWrite))throw new IOException("HOST_WRITE_FAILED:"+failWrite);
  Files.write(path,data,StandardOpenOption.CREATE_NEW);
 }
 static Object selection()throws Exception{Object target=alloc(B+"ExplicitProfileTarget");set(target,"sha256","a".repeat(64));Object s=alloc(P+"ExplicitProfilePreferences$Selection");set(s,"target",target);return s;}
 static Object session(Object reservation)throws Exception{Object s=alloc(P+"ExplicitReadOnlySession");set(s,"running",true);set(s,"currentReservation",reservation);lastSession=s;return s;}
 static void worker()throws Exception{
  Object reservation=alloc(P+"LocalModelEngine$ExternalRunLease"),s=session(reservation),selected=selection();
  call(s,"lambda$start$1",new Class<?>[]{reservation.getClass(),selected.getClass(),String.class},reservation,selected,TASK);
 }
 static Exception first(){return new IOException("FIRST_START_FAILURE",new IllegalStateException("FIRST_CAUSE"));}
 static Exception second(){return new IOException("SECOND_CLOSE_FAILURE",new IllegalArgumentException("SECOND_CAUSE"));}
 static void authority(JSONObject d,String label){
  for(String key:new String[]{"provides_cleanup_proof","grants_action_authority","business_admission_restored","business_deadline_extended","original_lease_extended","journal_retired","automatic_retry","model_inference_performed"})check(d.has(key)&&!d.getBoolean(key),label+" false "+key);
 }
 static final Set<String> TERMINAL=new TreeSet<>(Arrays.asList("schema","task_id","generation","target_sha256","scope_sha256","cleanup_known","broker_exit_observed","broker_output_eof","broker_output_overflow","broker_output_read_failed","broker_output_sha256","initial_view_captured","ax_complete","business_goal_verified","model_inference_performed","physical_input_count","cleanup","error"));
 static void terminal(boolean fixed)throws Exception{
  JSONObject t=json("RESULT.json");check(t.keySet().equals(TERMINAL),"strict original terminal key set");
  check(t.getString("error").equals(fixed?"FIRST_START_FAILURE":"SECOND_CLOSE_FAILURE"),fixed?"actual fixed terminal preserves first failure":"actual031 reproduces close overwriting first failure");
  check(!t.getBoolean("cleanup_known")&&!t.getBoolean("broker_exit_observed")&&t.getInt("physical_input_count")==0,"original unknown cleanup remains unknown");
  check(t.getString("task_id").equals(TASK)&&t.getString("generation").equals(GEN),"original terminal identity retained");
  check(!Files.exists(current.resolve("final-journal.json")),"failed cleanup cannot publish final journal");
  check(retires==1&&rpcs==1&&saves==1&&releases==1,"original retirement close save and empty-slot publication counts");
  check(((String)get(lastSession,"message")).contains("FIRST_START_FAILURE"),"actual worker UI retains original first failure");
 }
 static void fixedErrors()throws Exception{
  JSONObject d=json("error-evidence.v1.json");authority(d,"error evidence");
  check(d.getString("first_error_message").equals("FIRST_START_FAILURE")&&d.getString("close_error_message").equals("SECOND_CLOSE_FAILURE"),"separate first and close messages");
  check(d.getJSONObject("first_error").getJSONObject("cause").getString("message").equals("FIRST_CAUSE"),"first original cause chain retained");
  check(d.getJSONObject("close_error").getJSONObject("cause").getString("message").equals("SECOND_CAUSE"),"close original cause chain retained");
  check(d.getLong("first_error_observed_elapsed_ms")<=d.getLong("close_error_observed_elapsed_ms"),"causal observation clocks ordered");
  check(d.getString("task_id").equals(TASK)&&d.getString("generation").equals(GEN)&&d.getLong("original_expires_elapsed_ms")==190000,"diagnostic same task scope original expiry");
  check(d.getInt("reported_display_id")==-1&&d.getBoolean("spawn_attempted")&&!d.getBoolean("launch_attempted"),"reported flags do not infer resource absence");
  check(d.getBoolean("terminal_output_is_snapshot")&&!d.getBoolean("output_eof_at_observation"),"empty old output explicitly a nonfinal snapshot");
  call(lastRun,"rememberFirstFailure",new Class<?>[]{Exception.class,String.class},new IOException("LATER"),"LATER");
  check("FIRST_START_FAILURE".equals(get(lastRun,"firstFailureMessage")),"first error is never overwritten by later recording");
 }
 static final class HostProcess extends Process{
  final InputStream input;HostProcess(InputStream value){input=value;}
  public OutputStream getOutputStream(){throw new AssertionError("no process input");}
  public InputStream getInputStream(){return input;}public InputStream getErrorStream(){return new ByteArrayInputStream(new byte[0]);}
  public int waitFor(){throw new AssertionError("no unbounded process wait");}
  public boolean waitFor(long n,TimeUnit unit){return false;}public int exitValue(){throw new IllegalThreadStateException("not observed exited");}
  public void destroy(){throw new AssertionError("no process kill");}
 }
 static final class PrefixFailure extends InputStream{
  boolean first=true;public int read()throws IOException{throw new IOException("single-byte read not used");}
  public int read(byte[] b,int offset,int count)throws IOException{if(first){first=false;byte[] prefix="PREFIX".getBytes(StandardCharsets.UTF_8);System.arraycopy(prefix,0,b,offset,prefix.length);return prefix.length;}throw new IOException("DRAIN_READ_FAILED");}
 }
 static void drain(InputStream input)throws Exception{set(lastRun,"broker",new HostProcess(input));call(lastRun,"lambda$start$0",new Class<?>[]{});}
 static void streamCase(String name,InputStream input,boolean eof,boolean failed,boolean overflow,int length)throws Exception{
  fresh(name);firstError=first();closeError=second();worker();byte[] terminal=bytes("RESULT.json"),snapshot=bytes("broker-output.txt");drain(input);
  JSONObject d=json("broker-output-final.v1.json");authority(d,"stream "+name);
  check(d.getBoolean("stream_eof")==eof&&d.getBoolean("stream_read_failed")==failed&&d.getBoolean("stream_overflow")==overflow,"actual stream outcome "+name);
  check(d.getBoolean("complete_stream")== (eof&&!failed&&!overflow),"complete stream requires EOF without truncation or failure "+name);
  check(!d.getBoolean("process_exit_observed")&&!d.getBoolean("stream_end_is_process_exit_proof"),"stream end grants no process exit proof "+name);
  check(bytes("broker-output-final.txt").length==length&&d.getInt("retained_bytes")==length,"retained final byte count "+name);
  check(Arrays.equals(terminal,bytes("RESULT.json"))&&Arrays.equals(snapshot,bytes("broker-output.txt")),"late stream never rewrites terminal snapshot "+name);
  check(snapshot.length==0,"late stream differs from empty original snapshot "+name);
  if(failed)check(d.getJSONObject("stream_error").getString("message").equals("DRAIN_READ_FAILED"),"actual stream exception retained");
 }
 public static void main(String[] args)throws Exception{
  if(args.length!=2)throw new IllegalArgumentException("baseline|fixed and fresh HOST directory required");boolean fixed=args[0].equals("fixed");root=Path.of(args[1]);Files.createDirectory(root);
  fresh("original-two-errors");firstError=first();closeError=second();worker();terminal(fixed);
  if(fixed){
   fixedErrors();
   fresh("close-only");Object reservation=alloc(P+"LocalModelEngine$ExternalRunLease"),s=session(reservation),selected=selection();Object run=alloc(P+"ExplicitReadOnlySession$Run");initRun(run,s,selected,TASK,reservation);closeError=second();
   Object known=call(run,"closeAndPublish",new Class<?>[]{JSONObject.class,String.class},null,null);
   check(Boolean.FALSE.equals(known)&&json("RESULT.json").getString("error").equals("SECOND_CLOSE_FAILURE"),"close is terminal error when no earlier failure exists");
   JSONObject only=json("error-evidence.v1.json");check(only.isNull("first_error")&&only.isNull("first_error_message")&&only.getString("close_error_message").equals("SECOND_CLOSE_FAILURE"),"no invented earlier exception");
   fresh("publication-failure");firstError=first();closeError=second();failWrite="RESULT.json";worker();
   JSONObject publication=json("finalizer-error-evidence.v1.json");check(publication.getJSONObject("publication_error").getString("message").equals("HOST_WRITE_FAILED:RESULT.json"),"actual terminal write failure separately retained");
   check(publication.getString("first_error_message").equals("FIRST_START_FAILURE")&&publication.getString("close_error_message").equals("SECOND_CLOSE_FAILURE"),"publication failure cannot erase either original error");
   check(((String)get(lastSession,"message")).contains("FIRST_START_FAILURE")&&((String)get(lastSession,"message")).contains("HOST_WRITE_FAILED:RESULT.json"),"worker UI keeps first and publication errors separately");
   check(!Files.exists(current.resolve("RESULT.json"))&&releases==0,"failed terminal publication preserves original no-release behavior");
   fresh("diagnostic-write-and-log-failure");firstError=first();closeError=second();failWrite="error-evidence.v1.json";android.util.Log.fail=true;worker();
   check(json("RESULT.json").getString("error").equals("FIRST_START_FAILURE")&&!Files.exists(current.resolve("error-evidence.v1.json")),"diagnostic IO or logging failure cannot replace original error");
   check(android.util.Log.warnings==1&&releases==1,"diagnostic failure does not change original cleanup/reservation path");
   streamCase("late-eof",new ByteArrayInputStream("LATE_BROKER_TERMINAL".getBytes(StandardCharsets.UTF_8)),true,false,false,20);
   streamCase("stream-read-failure",new PrefixFailure(),false,true,false,6);
   streamCase("stream-overflow",new ByteArrayInputStream(new byte[2097152+8192]),true,false,true,2097152);
   fresh("final-output-write-failure");firstError=first();closeError=second();worker();byte[] immutable=bytes("RESULT.json");failWrite="broker-output-final.txt";drain(new ByteArrayInputStream(new byte[]{1,2,3}));
   check(!Files.exists(current.resolve("broker-output-final.v1.json"))&&!Files.exists(current.resolve("broker-output-final.txt"))&&Arrays.equals(immutable,bytes("RESULT.json")),"final output write failure creates no false complete receipt");
   fresh("bounded-error");Exception longError=new IOException("x".repeat(3000));StackTraceElement[] stack=new StackTraceElement[40];Arrays.fill(stack,new StackTraceElement("Class","method","File.java",3));longError.setStackTrace(stack);
   for(int i=0;i<6;i++)longError.addSuppressed(new IOException("SUPPRESSED_"+i));String captured=(String)helper("capture",new Class<?>[]{Exception.class},longError);JSONObject bounded=new JSONObject(captured);
   check(bounded.getString("message").length()==2048&&bounded.getBoolean("message_truncated")&&bounded.getJSONArray("stack").length()==24&&bounded.getBoolean("stack_truncated"),"bounded original error text and stack explicitly marked");
   check(bounded.getJSONArray("suppressed").length()==4&&bounded.getBoolean("suppressed_truncated"),"suppressed errors bounded and truncation explicit");
   Exception a=new IOException("A"),b=new IOException("B");a.initCause(b);b.initCause(a);JSONObject cyclic=new JSONObject((String)helper("capture",new Class<?>[]{Exception.class},a));
   check(cyclic.getJSONObject("cause").getJSONObject("cause").getBoolean("cycle"),"cyclic original causes cannot recurse unboundedly");
   helper("write",new Class<?>[]{File.class,String.class,JSONObject.class},current.toFile(),"../escape.json",new JSONObject());
   check(!Files.exists(root.resolve("escape.json")),"sidecar filename cannot escape original task directory");
  }
  JSONObject result=new JSONObject().put("schema","hepta.readonly032.actual-method-error-regression.v1").put("mode",args[0]).put("passed",true)
   .put("checks",checks.size()).put("check_names",new JSONArray(checks)).put("phone_operations",0).put("external_processes",0)
   .put("production_methods_executed",new JSONArray(Arrays.asList("ExplicitReadOnlySession.lambda$start$1","ExplicitReadOnlySession$Run.closeAndPublish","ExplicitReadOnlySession$Run.lambda$start$0")))
   .put("platform_boundaries_mocked",true).put("phone_qualified",false).put("terminal_keys",new JSONArray(TERMINAL));
  Files.writeString(root.resolve("RESULT.json"),result.toString()+"\n",StandardOpenOption.CREATE_NEW);System.out.println(result);
 }
}
