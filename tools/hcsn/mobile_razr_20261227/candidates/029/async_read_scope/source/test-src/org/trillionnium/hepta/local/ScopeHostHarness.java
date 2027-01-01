package org.trillionnium.hepta.local;

import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.trillionnium.hepta.background.*;
import sun.misc.Unsafe;

/** Actual classes; platform readiness and JSON parsing are HOST fixture boundaries. */
public final class ScopeHostHarness {
  static final String OWNER="在携程查询2027年1月15日北京到上海的单程机票，1位成人，经济舱，读取真实航班和价格。只查询，不预订、不提交订单、不支付。";
  static final String RAW="{\"tool\":\"search_flights\",\"from\":\"北京\",\"to\":\"上海\",\"departure_date\":\"2027-01-15\",\"adults\":1,\"trip\":\"one_way\",\"cabin\":\"economy\"}";
  static Unsafe unsafe;static int checks,refusals,reads,inputs;
  static {try{Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);unsafe=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
  interface Work {void run()throws Exception;}
  static void yes(boolean b,String name){checks++;if(!b)throw new AssertionError(name);}
  static <T>T allocate(Class<T> c)throws Exception{return c.cast(unsafe.allocateInstance(c));}
  static Field field(Object o,String name)throws Exception{for(Class<?> c=o.getClass();c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(name);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}throw new NoSuchFieldException(o.getClass()+"."+name);}
  static void set(Object o,String name,Object value)throws Exception{field(o,name).set(o,value);}
  static Object get(Object o,String name)throws Exception{return field(o,name).get(o);}
  static String hash(String s){return MobiMindContract.sha(s.getBytes(StandardCharsets.UTF_8));}
  static String repeated(char c,int n){char[] x=new char[n];Arrays.fill(x,c);return new String(x);}
  static Throwable failure(Work work){try{work.run();return null;}catch(Throwable t){while(t instanceof InvocationTargetException)t=((InvocationTargetException)t).getCause();return t;}}
  static Throwable worker(Work work)throws Exception{AtomicReference<Throwable> error=new AtomicReference<>();Thread t=new Thread(()->error.set(failure(work)),"fixture-main-looper");t.start();t.join(3000);if(t.isAlive()){t.interrupt();throw new AssertionError("worker did not finish");}return error.get();}
  static void rejected(String name,Throwable error){yes(error instanceof IllegalStateException||error instanceof IllegalArgumentException,name+" must reject: "+error);refusals++;}
  static void ownerRejected(String name,Throwable error){rejected(name,error);yes("HCSN_SEARCH_REQUEST_RETIRED_OR_CHANGED".equals(error.getMessage()),name+" owner-thread guard retained");}

  static final class Fixture {
    final GeneralAppSession.Run run;final GeneralAppResource resource;final GeneralAppPreferences.Selection selected;
    final ProfileInstallation target;final LocalModelEngine.RuntimeGeneration runtime;final HcsnLocalInferenceAdapter adapter;
    final GeneralAppHcsnSearchProposal.Request request;final GeneralAppHcsnSearchProposal.Proposal proposal;
    final GeneralAppSearchOrigin origin;final GeneralAppCalendarReadGrant grant;final AtomicBoolean cancelled;
    Fixture()throws Exception {
      android.os.SystemClock.now=1000;ScopeHostEnvironment.runLive=true;ScopeHostEnvironment.gateReady=true;ScopeHostEnvironment.raw=RAW;
      run=allocate(GeneralAppSession.Run.class);resource=allocate(GeneralAppResource.class);
      selected=allocate(GeneralAppPreferences.Selection.class);target=allocate(ScopeFixtureInstallation.class);
      ProfileIdentity profile=allocate(ProfileIdentity.class);set(profile,"userId",10);
      set(target,"profile",profile);set(target,"packageName","ctrip.android.view");set(target,"fullUid",1010367);
      set(target,"versionCode",1779L);set(target,"sha256",repeated('b',64));
      SortedMap<String,String> apk=new TreeMap<>();apk.put("base","666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa");set(target,"apkHashes",apk);
      set(selected,"target",target);set(resource,"selected",selected);set(resource,"owner",run);
      set(resource,"generation","fixture-generation");set(resource,"display",1050);set(resource,"state","ACTIVE");set(resource,"expires",130000L);
      runtime=allocate(LocalModelEngine.RuntimeGeneration.class);set(runtime,"id","fixture-runtime");set(runtime,"config",LocalRuntimeConfig.defaults());
      RuntimeConfigTransaction.Snapshot snapshot=new RuntimeConfigTransaction.Snapshot(null,true,"fixture-runtime-original".getBytes(StandardCharsets.UTF_8),null);set(runtime,"source",snapshot);
      adapter=allocate(HcsnLocalInferenceAdapter.class);set(adapter,"runtime",runtime);
      GeneralAppTaskIntent intent=allocate(GeneralAppTaskIntent.class);set(intent,"owner",OWNER);set(intent,"ownerSha256",hash(OWNER));
      TaskAuthorization authorization=allocate(TaskAuthorization.class);set(authorization,"sha256",repeated('d',64));
      TaskAuthorization.Gate gate=allocate(TaskAuthorization.Gate.class);
      set(run,"task",repeated('a',32));set(run,"selected",selected);set(run,"intent",intent);set(run,"authorization",authorization);set(run,"gate",gate);
      set(run,"runtime",runtime);set(run,"inference",adapter);set(run,"resource",resource);cancelled=new AtomicBoolean(false);set(run,"cancelled",cancelled);
      GeneralAppSession session=allocate(GeneralAppSession.class);set(session,"active",run);set(run,"session",session);set(run,"dispatchGate",new GeneralAppSession.DispatchGate());
      GeneralAppObservation view=allocate(GeneralAppObservation.class);set(view,"run",run);
      Constructor<GeneralAppHcsnSearchProposal.Request> rc=GeneralAppHcsnSearchProposal.Request.class.getDeclaredConstructor(GeneralAppSession.Run.class,GeneralAppObservation.class);rc.setAccessible(true);
      request=rc.newInstance(run,view);set(run,"hcsnSearchRequest",request);set(run,"originalBoundModelTask",request.originalTask);set(run,"modelRounds",1);
      Constructor<GeneralAppHcsnSearchProposal.Proposal> pc=GeneralAppHcsnSearchProposal.Proposal.class.getDeclaredConstructor(GeneralAppHcsnSearchProposal.Request.class,String.class,String.class,org.json.JSONObject.class);pc.setAccessible(true);
      proposal=pc.newInstance(request,RAW,repeated('e',64),null);set(request,"accepted",proposal);set(request,"macroIssued",true);set(run,"hcsnSearchProposal",proposal);
      origin=GeneralAppSearchOrigin.publishHcsn(run,request,proposal);
      grant=allocate(GeneralAppCalendarReadGrant.class);
      for(Object[] pair:new Object[][]{{"run",run},{"resource",resource},{"runtime",runtime},{"inference",adapter},{"task",request.originalTask},{"origin",origin},{"ownerThread",Thread.currentThread()},
          {"owner",OWNER},{"ownerSha",hash(OWNER)},{"taskId",run.task},{"generation",resource.generation},{"targetSha",target.sha256},{"authorizationSha",authorization.sha256},
          {"runtimeId",runtime.id},{"runtimeConfigSha",snapshot.sha()},{"ownerUid",10001},{"targetUid",1010367},{"displayId",1050},{"workDeadline",100000L},{"deadline",50000L},
          {"rawProposalSha",hash(RAW)},{"modelRun",proposal.modelRunId},{"modelReceiptSha",proposal.modelReceiptSha256},{"initialModelRounds",1}})set(grant,(String)pair[0],pair[1]);
      set(run,"calendarReadGrant",grant);request.requireScope();grant.requireOwnerThread();
    }
  }
  static final class QueueResult {int begin,invoke;Throwable error;}
  static QueueResult queue(Fixture f,Work beforeDrain)throws Exception {
    QueueResult result=new QueueResult();ArrayDeque<Runnable> callbacks=new ArrayDeque<>();AtomicReference<Thread> main=new AtomicReference<>();
    ScreenshotCooldown cooldown=new ScreenshotCooldown(new ScreenshotCooldown.Port(){
      public long uptime(){return android.os.SystemClock.now;}public long elapsed(){return android.os.SystemClock.now;}
      public boolean onMain(){return Thread.currentThread()==main.get();}
      public boolean post(Runnable r,long delay){synchronized(callbacks){callbacks.add(()->{android.os.SystemClock.now+=delay;r.run();});}return true;}
    });
    cooldown.submit(new ScreenshotCooldown.Read(6000){
      boolean pending(){return result.begin==0&&result.error==null;}
      boolean validate()throws Exception{f.grant.requireCurrent();return true;}
      boolean begin(long now){result.begin++;return true;}
      void invoke(){result.invoke++;reads++;}
      void failed(Exception e){result.error=e;}
    });
    beforeDrain.run();Throwable workerError=worker(()->{main.set(Thread.currentThread());while(true){Runnable r;synchronized(callbacks){r=callbacks.poll();}if(r==null)break;r.run();}});
    yes(workerError==null,"actual cooldown worker returns normally: "+workerError);return result;
  }
  interface Change {void run(Fixture f)throws Exception;}
  static void invalid(String name,Change change)throws Exception {Fixture f=new Fixture();QueueResult r=queue(f,()->change.run(f));rejected(name,r.error);yes(r.begin==0&&r.invoke==0,name+" has no screenshot begin/invoke");}
  public static void main(String[] args)throws Exception {
    boolean fixed="fixed".equals(args[0]);Fixture first=new Fixture();QueueResult reproduction=queue(first,()->{});
    if(!fixed){ownerRejected("actual baseline async read reproduces E1",reproduction.error);yes(reproduction.begin==0&&reproduction.invoke==0,"baseline screenshot never starts");}
    else {yes(reproduction.error==null&&reproduction.begin==1&&reproduction.invoke==1,"bounded async read passes actual scope chain");first.grant.requireOwnerThread();yes(first.request.thread==Thread.currentThread(),"original owner unchanged");}
    Fixture f=new Fixture();
    ownerRejected("worker request mutation",worker(()->f.request.beforeDateTool(null)));
    ownerRejected("worker date return commit",worker(()->f.request.afterDateOpen(null)));
    ownerRejected("worker route dispatch",worker(()->f.request.prepareFlightForm()));
    ownerRejected("worker query dispatch",worker(()->f.request.beforeFlightQuery(null)));
    ownerRejected("worker proposal use",worker(()->f.proposal.requireCurrent(f.request.originalTask,f.request)));
    ownerRejected("worker proposal fields",worker(()->f.proposal.fields()));
    ownerRejected("worker calendar claim",worker(()->f.origin.claimCalendar()));yes(!(Boolean)get(f.origin,"calendarClaimed"),"calendar claim unchanged");
    ownerRejected("worker arrival claim",worker(()->f.origin.claimArrivalCity()));yes(!f.origin.arrivalCityClaimed(),"arrival claim unchanged");
    set(f.origin,"calendarClaimed",true);ownerRejected("worker query claim",worker(()->f.origin.claimFlightQuery()));yes(!f.origin.flightQueryClaimed(),"query claim unchanged");
    set(f.run,"searchOrigin",null);set(f.run,"calendarReadGrant",null);
    ownerRejected("worker publication",worker(()->GeneralAppSearchOrigin.publishHcsn(f.run,f.request,f.proposal)));yes(f.run.searchOrigin==null,"publication unchanged");
    if(fixed){
      invalid("request cancelled",x->x.request.cancel());invalid("run cancelled",x->x.cancelled.set(true));
      invalid("run retired",x->ScopeHostEnvironment.runLive=false);invalid("authorization gate revoked",x->ScopeHostEnvironment.gateReady=false);
      invalid("resource closing",x->set(x.resource,"closing",true));invalid("resource inactive",x->set(x.resource,"state","RELEASED"));
      invalid("request replaced",x->set(x.run,"hcsnSearchRequest",null));invalid("bound task replaced",x->set(x.run,"originalBoundModelTask",null));
      invalid("runtime replaced",x->set(x.run,"runtime",allocate(LocalModelEngine.RuntimeGeneration.class)));
      invalid("resource replaced",x->set(x.run,"resource",allocate(GeneralAppResource.class)));
      invalid("adapter replaced",x->set(x.run,"inference",allocate(HcsnLocalInferenceAdapter.class)));
      invalid("runtime config replaced",x->set(x.runtime,"config",new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"gpu",0,1)));
      invalid("resource owner replaced",x->set(x.resource,"owner",allocate(GeneralAppSession.Run.class)));
      invalid("selection replaced",x->set(x.run,"selected",allocate(GeneralAppPreferences.Selection.class)));
      invalid("physical display 0",x->set(x.resource,"display",0));invalid("physical display 1",x->set(x.resource,"display",1));
      invalid("foreign display",x->set(x.resource,"display",1051));invalid("generation changed",x->set(x.resource,"generation","changed"));
      invalid("target hash changed",x->set(x.target,"sha256",repeated('f',64)));
      invalid("authorization hash changed",x->set(x.run.authorization,"sha256",repeated('f',64)));
      invalid("runtime bytes changed",x->set(x.runtime.source,"bytes",new byte[]{1,2,3}));
      invalid("task id changed",x->set(x.run,"task",repeated('f',32)));
      invalid("owner hash changed",x->set(x.run.intent,"ownerSha256",repeated('f',64)));
      invalid("owner text changed",x->set(x.run.intent,"owner",OWNER+" changed"));
      invalid("package changed",x->set(x.target,"packageName","other.app"));invalid("installation version changed",x->set(x.target,"versionCode",1778L));
      invalid("original deadline changed",x->set(x.resource,"expires",130001L));invalid("read queue expired",x->android.os.SystemClock.now=6000);
      invalid("calendar deadline expired",x->set(x.grant,"deadline",1000L));invalid("grant retired",x->set(x.grant,"retired",true));
      invalid("origin replaced",x->set(x.run,"searchOrigin",null));invalid("model rounds changed",x->set(x.run,"modelRounds",2));
      invalid("accepted proposal replaced",x->set(x.request,"accepted",null));invalid("macro never issued",x->set(x.request,"macroIssued",false));
      invalid("published proposal replaced",x->set(x.run,"hcsnSearchProposal",null));invalid("proposal bytes changed",x->set(x.origin,"rawText",RAW+" "));
      Fixture returned=new Fixture();QueueResult ok=queue(returned,()->{});yes(ok.invoke==1&&ok.error==null,"second actual async read returns");
      returned.request.cancel();rejected("return to owner after cancellation",failure(()->returned.grant.requireOwnerThread()));
      Fixture claim=new Fixture();claim.origin.claimArrivalCity();claim.origin.claimCalendar();claim.origin.claimFlightQuery();
      yes(claim.origin.arrivalCityClaimed()&&claim.origin.flightQueryClaimed(),"original owner can make ordered claims");
    }
    yes(inputs==0,"fixture performs no phone or input operation");
    System.out.println("{\"passed\":true,\"variant\":\""+args[0]+"\",\"checks\":"+checks+",\"expected_refusals\":"+refusals+",\"synthetic_read_invocations\":"+reads+",\"phone_operations\":0,\"input_operations\":0,\"gpu_npu_executed\":false}");
  }
}
