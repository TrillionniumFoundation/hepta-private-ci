package org.trillionnium.hepta.background;

import android.app.ActivityOptions;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;
import java.lang.reflect.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import sun.misc.Unsafe;

/** Executes final-JAR perform/launchProfile control flow with declared HOST-only Binder/effect ports. */
public final class PrepareBoundaryRegression {
    static final Unsafe U;
    static {try {Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);U=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
    static final List<String> events=new ArrayList<String>();
    static Object broker;
    static BrokerProtocol.Request request;
    static BackgroundTaskOrganizer.Check active;
    static boolean tokenOk,uidOk,activityOk,physicalOk,stopAtBaseline;
    static String mutation;
    static int checks,guards,effects;
    static boolean candidate;
    static void check(boolean b,String s){checks++;if(!b)throw new AssertionError(s+" events="+events);}
    static Field field(Class<?> c,String n)throws Exception {while(c!=null){try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){c=c.getSuperclass();}}throw new NoSuchFieldException(n);}
    static void put(Object o,String n,Object v)throws Exception {field(o.getClass(),n).set(o,v);}
    static Object get(Object o,String n)throws Exception {return field(o.getClass(),n).get(o);}
    static <T>T allocate(Class<T> c)throws Exception{return (T)U.allocateInstance(c);}
    static Method method(Class<?> c,String n,Class<?>...p)throws Exception {Method m=c.getDeclaredMethod(n,p);m.setAccessible(true);return m;}
    static Object invoke(Method m,Object receiver,Object...a)throws Throwable {try{return m.invoke(receiver,a);}catch(InvocationTargetException e){throw e.getCause();}}
    static Object fresh(boolean general,boolean publicScope)throws Exception {
        events.clear();guards=effects=0;tokenOk=uidOk=activityOk=physicalOk=true;mutation="";active=null;stopAtBaseline=false;
        SystemClock.now=1000;
        Class<?> bc=Class.forName("org.trillionnium.hepta.background.BackgroundDisplayBroker");broker=allocate(bc);
        Object config=allocate(field(bc,"config").getType());put(config,"generalAppLease",general);
        ProfileIdentity identity=allocate(ProfileIdentity.class);put(identity,"userId",10);put(identity,"parentUserId",0);
        ProfileTarget target=allocate(ProfileTarget.class);put(target,"profile",identity);put(target,"packageName","ctrip.android.view");put(target,"fullUid",1010367);
        put(config,"profileTarget",target);put(config,"generation","448bccd7-d366-4f86-937b-3e4885494a65");
        put(config,"publicOwnGroupScope",publicScope?allocate(PublicOwnGroupPolicy.Scope.class):null);
        put(broker,"config",config);put(broker,"expires",61000L);put(broker,"requestDeadline",10500L);
        put(broker,"displayId",980);put(broker,"dispatchGate",new Object());put(broker,"state","ACTIVE");
        put(broker,"closing",new AtomicBoolean(false));put(broker,"launched",new LinkedHashSet<String>());
        put(broker,"profilePreparing",true);
        Class<?> audit=field(bc,"publicPolicyFailures").getType();Constructor<?> ac=audit.getDeclaredConstructor();ac.setAccessible(true);put(broker,"publicPolicyFailures",ac.newInstance());
        put(broker,"generalWindowRpcTiming",allocate(field(bc,"generalWindowRpcTiming").getType()));
        Object rb=allocate(field(bc,"profileReadback").getType());put(rb,"target",target);put(rb,"activity",allocate(ProfileTaskPolicy.Activity.class));put(broker,"profileReadback",rb);
        request=allocate(BrokerProtocol.Request.class);put(request,"operation","prepare");put(request,"requestId","bc0cabf1-ebca-47dc-b1e6-93f556de88d7");put(request,"deadline",10500L);put(request,"packageName","ctrip.android.view");
        put(broker,"activeProfileRequest",request);return broker;
    }
    public static void guard(Object b,BrokerProtocol.Request r,boolean isActive)throws Exception {
        guards++;events.add("guard:"+isActive);
        if(!tokenOk)throw new BrokerProtocol.Refusal("TEST_TOKEN_CHANGED");
        if(!uidOk)throw new BrokerProtocol.Refusal("TEST_UID_CHANGED");
        if(SystemClock.now>=r.deadline)throw new BrokerProtocol.Refusal("TEST_REQUEST_EXPIRED");
        if("guard_exception".equals(mutation))throw new IllegalStateException("fixture guard exception");
    }
    public static void emptyRead(Object b){events.add("empty_current_tree");}
    public static Map<Integer,String> physical(Object b,BrokerProtocol.Request r)throws Exception {
        events.add("physical_baseline");if(stopAtBaseline)throw new BrokerProtocol.Refusal("TEST_BASELINE_STOP");return Collections.emptyMap();
    }
    public static Map<Integer,String> physical(Object b,BrokerProtocol.Request r,boolean retry)throws Exception {events.add("physical_after_launch");return Collections.emptyMap();}
    public static void physicalCheck(Object b,Map<Integer,String> map)throws Exception {events.add("physical_check");if(!physicalOk)throw new BrokerProtocol.Refusal("TEST_PHYSICAL_CHANGED");}
    public static void refresh(Object b){events.add("refresh");}
    public static void eligible(ProfileTaskPolicy.Activity a,ProfileInstallation t){events.add("eligible");}
    public static boolean activitySame(ProfileTaskPolicy.Activity a,ProfileTaskPolicy.Activity b){events.add("activity_compare");return activityOk;}
    public static Intent intent(ProfileInstallation p){events.add("intent_in_memory");return null;}
    public static ActivityOptions options(){events.add("options_in_memory");return null;}
    public static ActivityOptions setDisplay(ActivityOptions o,int display){if(display!=980)throw new AssertionError("VD changed");return o;}
    public static Bundle bundle(ActivityOptions o){return null;}
    public static Object launch(Method m,Object receiver,Object[] args)throws Exception {events.add("launch");effects++;if("after_launch_uid".equals(mutation))uidOk=false;if("after_launch_deadline".equals(mutation))SystemClock.now=request.deadline;return Integer.valueOf(0);}
    public static void activeCheck(BackgroundTaskOrganizer.Check value){active=value;}
    public static void prepared(Object owner){events.add("prepare_root_port");}
    public static void beforeDispatch(Object owner)throws Exception {
        events.add("before_dispatch_head");active.check();
        if("between_token".equals(mutation))tokenOk=false;
        if("between_uid".equals(mutation))uidOk=false;
        if("between_activity".equals(mutation))activityOk=false;
        if("between_deadline".equals(mutation))SystemClock.now=request.deadline;
        events.add("before_dispatch_tail");active.check();events.add("before_dispatch_return");
    }
    public static void accepted(Object owner,int result){events.add("accepted");}
    public static String initializationState(Object owner,long deadline){events.add("initialization_state");return "APP_READY";}
    static Throwable runLaunch()throws Exception {
        Method m=method(broker.getClass(),"launchProfile",BrokerProtocol.Request.class,boolean.class);
        try{Object v=invoke(m,broker,request,true);check(Boolean.TRUE.equals(v),"launch returned true");return null;}catch(Throwable t){return t;}
    }
    static void runPerform()throws Throwable {put(broker,"profilePreparing",false);invoke(method(broker.getClass(),"perform",BrokerProtocol.Request.class),broker,request);}
    static void entryCases()throws Throwable {
        fresh(true,true);stopAtBaseline=true;runPerform();check(guards==(candidate?1:2),"entry scan count");check(events.contains("physical_baseline"),"entry reaches fresh physical read");check(events.get(0).equals(candidate?"guard:true":"guard:false"),"active VD verified at selected entry");check(effects==0,"entry no effect");
        for(boolean[] mode:new boolean[][]{{false,true},{true,false},{false,false}}){fresh(mode[0],mode[1]);stopAtBaseline=true;runPerform();check(guards==2,"legacy entry retains both scans");check(events.get(0).equals("guard:false"),"legacy entry flag");}
        for(String kind:new String[]{"token","uid","deadline","exception"}){
            fresh(true,true);stopAtBaseline=true;if(kind.equals("token"))tokenOk=false;if(kind.equals("uid"))uidOk=false;if(kind.equals("deadline"))SystemClock.now=request.deadline;if(kind.equals("exception"))mutation="guard_exception";
            runPerform();check(guards==1,"first guard failure exits");check(!events.contains("physical_baseline")&&effects==0,"guard failure prevents all later reads/effects");
        }
    }
    static void launchCases()throws Exception {
        fresh(true,true);Throwable t=runLaunch();check(t==null,"selected launch success "+t);check(guards==(candidate?4:6),"launch scan count");check(effects==1,"one native launch port");
        check(events.indexOf("before_dispatch_tail")<events.indexOf("launch"),"tail guard before launch");check(events.lastIndexOf("guard:true")>events.indexOf("launch"),"new guard after launch");check(events.indexOf("physical_after_launch")>events.indexOf("launch"),"physical proof remains after launch");
        if(candidate)check(events.lastIndexOf("activity_compare")>events.indexOf("before_dispatch_return"),"ActivityInfo comparison follows final fresh dispatch guard");
        for(boolean[] mode:new boolean[][]{{false,true},{true,false},{false,false}}){fresh(mode[0],mode[1]);t=runLaunch();check(t==null,"legacy launch success "+t);check(guards==6,"legacy six guards retained");check(effects==1,"legacy single launch");}
        for(String k:new String[]{"between_token","between_uid","between_deadline","guard_exception"}){
            fresh(true,true);mutation=k;t=runLaunch();check(t!=null,"changed admission rejects "+k);check(effects==0&&!events.contains("accepted"),"no launch after rejected guard "+k);check(Boolean.FALSE.equals(get(broker,"effectInFlight")),"effect marker drained "+k);
        }
        fresh(true,true);mutation="between_activity";t=runLaunch();
        if(candidate){check(t instanceof BrokerProtocol.Refusal,"ActivityInfo changed after final guard rejects");check(effects==0,"changed ActivityInfo never dispatched");}else check(events.indexOf("activity_compare")<events.indexOf("before_dispatch_tail"),"baseline comparison precedes final read port");
        for(String k:new String[]{"after_launch_uid","after_launch_deadline"}){fresh(true,true);mutation=k;t=runLaunch();check(t!=null,"post-launch current check rejects "+k);check(effects==1,"original launch not replayed");check(!events.contains("physical_after_launch"),"no later read admitted after failed post-launch guard");}
        fresh(true,true);physicalOk=false;t=runLaunch();check(t!=null,"physical fence remains authoritative");check(effects==1&&!events.contains("refresh"),"physical refusal cannot produce successful refresh");
    }
    public static void main(String[] args)throws Throwable {
        candidate=args.length==1&&"candidate".equals(args[0]);entryCases();launchCases();
        System.out.println("{\"pass\":true,\"checks\":"+checks+",\"mode\":\""+(candidate?"candidate":"baseline")+"\",\"actual_target_methods\":[\"perform\",\"launchProfile\"],\"external_ports_are_HOST_fixtures\":true,\"phone_calls\":0,\"actual_native_effects\":0}");
    }
}
