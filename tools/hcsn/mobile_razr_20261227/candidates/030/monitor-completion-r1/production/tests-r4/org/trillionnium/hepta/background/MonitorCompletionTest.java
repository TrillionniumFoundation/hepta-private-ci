package org.trillionnium.hepta.background;

import java.lang.reflect.Constructor;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Collections;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

/** HOST-only adversarial timing fixtures using the actual merged classes.
 * Reflection constructs inert protocol fixtures, never a broker or a socket. */
public final class MonitorCompletionTest {
    static final long OPEN=937224166L,START=937228983L,PREVIOUS=937228883L;
    static final long REQUEST=937229166L,END=937229140L,FAIL=937229182L,LEASE=937504902L;
    static final int OWNER=10481;
    static final String GENERATION="7ffb1914-d292-4adb-81c3-98216259d655";
    static ProfileInstallation target;
    static PublicOwnGroupPolicy.Scope policyScope;
    static int checks,refusals;
    interface Checked {void run()throws Exception;}
    static void check(boolean ok,String label){checks++;if(!ok)throw new AssertionError(label);}
    static void refusal(Checked action,String code)throws Exception{
        try{action.run();throw new AssertionError("accepted "+code);}
        catch(ProfileTaskPolicy.Refusal expected){check(code.equals(expected.code),"refusal "+code);refusals++;}
    }
    static BrokerProtocol.Config config(boolean general)throws Exception{
        Constructor<?> c=BrokerProtocol.Config.class.getDeclaredConstructors()[0];c.setAccessible(true);
        return (BrokerProtocol.Config)c.newInstance("host-only-monitor",OWNER,GENERATION,
                Collections.singleton(target.packageName),300000L,LEASE,target,policyScope,
                "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",general);
    }
    static BrokerProtocol.Request request(long deadline,String gen,String targetSha,String scopeSha)throws Exception{
        Constructor<?> chosen=null;for(Constructor<?> c:BrokerProtocol.Request.class.getDeclaredConstructors())
            if(c.getParameterCount()==23&&c.getParameterTypes()[0]==byte[].class)chosen=c;
        if(chosen==null)throw new AssertionError("actual request constructor changed");chosen.setAccessible(true);
        return (BrokerProtocol.Request)chosen.newInstance("{}".getBytes(StandardCharsets.UTF_8),UUID.randomUUID().toString(),
                gen,"state",null,deadline,null,null,-1,BrokerProtocol.PUBLIC_OWN_GROUP_PROFILE_VERSION,targetSha,scopeSha,-1,-1,null,null,null,null,null,null,null,null,null);
    }
    static BrokerProtocol.Request request()throws Exception{return request(REQUEST,GENERATION,target.sha256,policyScope.sha256);}
    static final class Fixture {
        final Object owner=new Object(),peer=new Object();
        final BrokerProtocol.Config config=config(true);
        final BrokerProtocol.Request request=request();
        final AtomicLong clock=new AtomicLong(START),current=new AtomicLong(REQUEST);
        final AtomicBoolean retired=new AtomicBoolean();
        final GeneralMonitorRequestCompletion ticket;
        final ProfileTaskPolicy.MonitorRead monitor;
        final ProfileTaskPolicy.MonitorRead.Scope read;
        Exception failure;
        Fixture()throws Exception{this(PREVIOUS,true,true);}
        Fixture(long previous,boolean bind,boolean claim)throws Exception{
            request.authenticate(config,OWNER);
            ticket=GeneralMonitorRequestCompletion.authenticated(owner,peer,config,request,OWNER,LEASE,OPEN);
            check(ticket!=null,"authenticated actual request ticket");
            monitor=ProfileTaskPolicy.MonitorRead.continuousGeneral(START,previous,LEASE,REQUEST,true);
            if(bind)monitor.bindRequestCompletion(owner,ticket);
            read=claim?monitor.claimScope(target,GENERATION,OWNER,clock::get,current::get,retired::get):null;
            if(read!=null)check(read.deadline()==REQUEST,"original child deadline remains old RPC");
        }
        void finish(boolean returned,long at,boolean stopped){GeneralMonitorRequestCompletion.finish(ticket,owner,peer,returned,REQUEST,at,stopped);}
        void fail()throws Exception{
            current.set(0);clock.set(FAIL);
            if(read!=null){try{read.deadline();throw new AssertionError("expired read accepted");}
                catch(IllegalArgumentException expected){failure=expected;refusals++;check("PROFILE_MONITOR_READ_DEADLINE".equals(expected.getMessage()),"exact child refusal");}
                finally{read.close();}}
            else{try{monitor.requireFresh(FAIL,LEASE,0,false);throw new AssertionError("expired monitor accepted");}
                catch(ProfileTaskPolicy.Refusal expected){failure=expected;refusals++;}}
        }
        boolean discard(){return monitor.discardCompletedRequestDeadline(failure,owner,ticket,FAIL,LEASE,0,false);}
    }
    static void baseline()throws Exception{
        AtomicLong clock=new AtomicLong(START),current=new AtomicLong(REQUEST);
        ProfileTaskPolicy.MonitorRead m=ProfileTaskPolicy.MonitorRead.continuousGeneral(START,PREVIOUS,LEASE,REQUEST,true);
        check(m.deadline()==REQUEST,"F1 initial 183 ms fixed deadline");
        ProfileTaskPolicy.MonitorRead.Scope read=m.claimScope(target,GENERATION,OWNER,clock::get,current::get,()->false);
        check(read.deadline()==REQUEST,"F1 child inherits original request");current.set(0);clock.set(FAIL);
        try{read.deadline();throw new AssertionError("baseline did not reproduce");}
        catch(IllegalArgumentException expected){check("PROFILE_MONITOR_READ_DEADLINE".equals(expected.getMessage()),"F1 reproduced");refusals++;}
        finally{read.close();}
        check(m.previousCheck==PREVIOUS&&m.deadline==REQUEST,"old bounds never renewed");
    }
    static void fixed()throws Exception{
        Fixture f=new Fixture();f.finish(true,END,false);f.fail();
        check(f.discard(),"same request completed before original deadline permits whole-read discard");
        check(!f.discard(),"discard one use");
        check(f.monitor.deadline==REQUEST&&f.monitor.previousCheck==PREVIOUS,"discard changes neither deadline nor successful-check time");
        refusal(()->f.monitor.requireFresh(FAIL,LEASE,0,false),"PROFILE_MONITOR_READ_DEADLINE");
        Map<String,Object> e=f.monitor.evidence();check(Boolean.TRUE.equals(e.get("completed_request_deadline_read_discarded")),"diagnostic discard");
        check(Boolean.FALSE.equals(e.get("deadline_refreshed")),"no renewed deadline evidence");
        ProfileTaskPolicy.MonitorRead fresh=ProfileTaskPolicy.MonitorRead.continuousGeneral(FAIL+100,PREVIOUS,LEASE,0,true);
        check(fresh.deadline()==Math.min(LEASE,Math.min(PREVIOUS+4500,FAIL+100+4000)),"next ordinary read retains original cadence and lease");
        fresh.requireFresh(FAIL+100,LEASE,0,false);check(fresh.previousCheck==PREVIOUS,"discard was not a successful check");
        Fixture zero=new Fixture();zero.fail();check(!zero.discard(),"zero deadline alone gives no completion proof");
        Fixture noBind=new Fixture(PREVIOUS,false,true);noBind.finish(true,END,false);noBind.fail();check(!noBind.discard(),"unbound ticket refused");
        Fixture noScope=new Fixture(PREVIOUS,true,false);noScope.finish(true,END,false);noScope.fail();check(!noScope.discard(),"unclaimed monitor scope refused");
        for(long at:new long[]{REQUEST,REQUEST+1,LEASE,OPEN-1}){Fixture x=new Fixture();x.finish(true,at,false);x.fail();check(!x.discard(),"late/invalid original completion "+at);}
        Fixture failed=new Fixture();failed.finish(false,END,false);failed.finish(true,END+1,false);failed.fail();check(!failed.discard(),"failed reply cannot be rewritten as complete");
        Fixture retired=new Fixture();retired.finish(true,END,true);retired.fail();check(!retired.discard(),"retired original response");
        Fixture peer=new Fixture();GeneralMonitorRequestCompletion.finish(peer.ticket,peer.owner,new Object(),true,REQUEST,END,false);peer.fail();check(!peer.discard(),"foreign socket cannot complete original RPC");
        Fixture owner=new Fixture();GeneralMonitorRequestCompletion.finish(owner.ticket,new Object(),owner.peer,true,REQUEST,END,false);owner.fail();check(!owner.discard(),"foreign broker cannot complete original RPC");
        Fixture wrongDeadline=new Fixture();GeneralMonitorRequestCompletion.finish(wrongDeadline.ticket,wrongDeadline.owner,wrongDeadline.peer,true,REQUEST+1,END,false);wrongDeadline.fail();check(!wrongDeadline.discard(),"different active request deadline");
        Fixture writer=new Fixture();Thread foreign=new Thread(()->writer.finish(true,END,false));foreign.start();foreign.join();writer.fail();check(!writer.discard(),"foreign request thread cannot complete");
        Fixture newer=new Fixture();newer.finish(true,END,false);newer.fail();GeneralMonitorRequestCompletion other=GeneralMonitorRequestCompletion.authenticated(newer.owner,new Object(),newer.config,request(),OWNER,LEASE,OPEN);
        check(!newer.monitor.discardCompletedRequestDeadline(newer.failure,newer.owner,other,FAIL,LEASE,0,false),"new request with identical scalar values is not the retained request");
        Fixture originalOwner=new Fixture();originalOwner.finish(true,END,false);originalOwner.fail();check(!originalOwner.monitor.discardCompletedRequestDeadline(originalOwner.failure,new Object(),originalOwner.ticket,FAIL,LEASE,0,false),"changed broker owner");
        for(long active:new long[]{REQUEST,REQUEST+1000,-1}){Fixture x=new Fixture();x.finish(true,END,false);x.fail();check(!x.monitor.discardCompletedRequestDeadline(x.failure,x.owner,x.ticket,FAIL,LEASE,active,false),"active/new/invalid request not discarded "+active);}
        for(long now:new long[]{START-1,REQUEST-1,START+4000,PREVIOUS+4500,LEASE}){Fixture x=new Fixture();x.finish(true,END,false);x.fail();check(!x.monitor.discardCompletedRequestDeadline(x.failure,x.owner,x.ticket,now,LEASE,0,false),"original interval boundary "+now);}
        Fixture gap=new Fixture(START-1000,true,true);gap.finish(true,END,false);gap.fail();check(!gap.monitor.discardCompletedRequestDeadline(gap.failure,gap.owner,gap.ticket,START+3500,LEASE,0,false),"4.5s last-success gap precedes 4s read bound");
        Fixture scope=new Fixture();scope.finish(true,END,false);scope.fail();check(!scope.monitor.discardCompletedRequestDeadline(scope.failure,scope.owner,scope.ticket,FAIL,LEASE+1,0,false),"lease identity changed");check(!scope.monitor.discardCompletedRequestDeadline(scope.failure,scope.owner,scope.ticket,FAIL,LEASE,0,true),"current retirement");
        Fixture reader=new Fixture();reader.finish(true,END,false);reader.fail();AtomicReference<Boolean> cross=new AtomicReference<>();Thread thread=new Thread(()->cross.set(reader.discard()));thread.start();thread.join();check(Boolean.FALSE.equals(cross.get()),"foreign monitor thread");
        Fixture fake=new Fixture();fake.finish(true,END,false);fake.fail();
        for(Exception error:new Exception[]{new ProfileTaskPolicy.Refusal("PROFILE_MONITOR_READ_DEADLINE"),new IllegalArgumentException("PROFILE_MONITOR_READ_DEADLINE"),new IllegalArgumentException("PROFILE_MONITOR_READ_DEADLINE",new ProfileTaskPolicy.Refusal("PROFILE_MONITOR_READ_DEADLINE")),new RuntimeException(fake.failure),null})
            check(!fake.monitor.discardCompletedRequestDeadline(error,fake.owner,fake.ticket,FAIL,LEASE,0,false),"foreign error identity/wrapper");
        check(fake.discard(),"rejected foreign errors do not consume exact discard");
        ProfileTaskPolicy.MonitorRead ordinary=new ProfileTaskPolicy.MonitorRead(START,PREVIOUS,LEASE,REQUEST,true);
        ordinary.bindRequestCompletion(f.owner,f.ticket);check(!ordinary.discardCompletedRequestDeadline(f.failure,f.owner,f.ticket,FAIL,LEASE,0,false),"ordinary request policy never discards");
        refusal(()->ordinary.requireFresh(FAIL,LEASE,0,false),"PROFILE_MONITOR_READ_DEADLINE");
        refusal(()->ordinary.claimScope(target,GENERATION,OWNER,()->START,()->REQUEST,()->false),"PROFILE_MONITOR_SCOPE_NOT_CONTINUOUS_OR_REPLAYED");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,config(false),request(),OWNER,LEASE,OPEN)==null,"unsupported domain cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(),OWNER+1,LEASE,OPEN)==null,"foreign UID cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(),OWNER,LEASE+1,OPEN)==null,"changed lease cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(REQUEST,UUID.randomUUID().toString(),target.sha256,policyScope.sha256),OWNER,LEASE,OPEN)==null,"changed generation cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(REQUEST,GENERATION,"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",policyScope.sha256),OWNER,LEASE,OPEN)==null,"changed target cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(REQUEST,GENERATION,target.sha256,"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"),OWNER,LEASE,OPEN)==null,"changed display scope cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,f.peer,f.config,request(),OWNER,LEASE,REQUEST)==null,"expired request cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(null,f.peer,f.config,request(),OWNER,LEASE,OPEN)==null,"missing broker cannot issue proof");
        check(GeneralMonitorRequestCompletion.authenticated(f.owner,null,f.config,request(),OWNER,LEASE,OPEN)==null,"missing peer cannot issue proof");
        // Recheck every original time boundary: request consumers and Scope are
        // byte-identical; an expired original read remains unusable after discard.
        refusal(()->fresh.requireFresh(fresh.deadline,LEASE,0,false),"PROFILE_MONITOR_READ_DEADLINE");
        refusal(()->fresh.requireFresh(FAIL+100,LEASE,FAIL+100,false),"PROFILE_MONITOR_READ_DEADLINE");
        refusal(()->fresh.requireFresh(FAIL+100,LEASE+1,0,false),"PROFILE_MONITOR_LIFETIME_CHANGED");
        refusal(()->fresh.requireFresh(FAIL+100,LEASE,0,true),"PROFILE_MONITOR_LIFETIME_CHANGED");
        Class.forName("org.trillionnium.hepta.background.BackgroundDisplayBroker",false,MonitorCompletionTest.class.getClassLoader());check(true,"actual merged broker verifies without initialization");
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=3)throw new IllegalArgumentException("baseline|fixed target-wire scope-wire");
        target=ProfileTarget.fromWire(new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8).trim());
        policyScope=PublicOwnGroupPolicy.Scope.fromWire(new String(Files.readAllBytes(Paths.get(args[2])),StandardCharsets.UTF_8).trim());
        if("baseline".equals(args[0]))baseline();else if("fixed".equals(args[0]))fixed();else throw new IllegalArgumentException("mode");
        System.out.println("{\"schema\":\"hepta.030.actual-monitor-host-test.v1\",\"mode\":\""+args[0]+"\",\"passed\":true,\"checks\":"+checks+",\"expected_refusals\":"+refusals+",\"phone_operations\":0}");
    }
}
