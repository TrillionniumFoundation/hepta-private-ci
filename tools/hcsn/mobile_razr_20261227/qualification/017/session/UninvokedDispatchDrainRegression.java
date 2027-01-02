package org.trillionnium.hepta.local;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

/** Exercises the actual Operation/DispatchGate bytecode, without Android input. */
public final class UninvokedDispatchDrainRegression {
    private static int checks;
    private static final String ATTEMPT="6d7e9b4c-6b79-4f4a-91d4-e23c044dab08";
    private static final class Op extends GeneralAppSession.Operation {
        Op(){super(null);}
        String present(String value){return value;}
        public void run(){}
    }
    private static void check(boolean value,String name){
        if(!value)throw new AssertionError(name);checks++;
    }
    private static void join(Thread thread)throws Exception{
        thread.join(3000);check(!thread.isAlive(),"worker joined");
    }
    private static void refuse(GeneralAppSession.DispatchClaim claim,AtomicInteger effects)throws Exception{
        try{claim.invoke(()->{effects.incrementAndGet();return true;});throw new AssertionError("claim replay accepted");}
        catch(IllegalStateException expected){check(true,"claim replay refused");}
    }
    private static void originFailure(boolean candidate)throws Exception{
        Op operation=new Op();AtomicInteger effects=new AtomicInteger();
        GeneralAppSession.DispatchClaim claim=operation.dispatchGate.claim(ATTEMPT);
        check(claim!=null,"original claim acquired");
        try{throw new IllegalStateException("HCSN_JD_LIVE_TYPED_PROPOSAL_ORIGIN");}
        catch(IllegalStateException origin){check("HCSN_JD_LIVE_TYPED_PROPOSAL_ORIGIN".equals(origin.getMessage()),"original error preserved");}
        finally{operation.sealCancellation();}
        check(operation.dispatchGate.stopped(),"business admission retired");
        check(!claim.dispatchAttempted&&claim.accepted==null,"uninvoked result remains false/null");
        check(operation.dispatchGate.retiredAndDrained()==candidate,candidate?"owner returner drained uninvoked claim":"015 counterexample: claim leaked");
        check(operation.dispatchGate.claim(ATTEMPT)==null,"retired admission never reopened");
        if(candidate){refuse(claim,effects);check(effects.get()==0,"retired claim never reaches platform");operation.sealCancellation();check(operation.dispatchGate.retiredAndDrained(),"duplicate seal remains drained");}
    }
    private static void stopAndWrongThread()throws Exception{
        Op operation=new Op();GeneralAppSession.DispatchClaim claim=operation.dispatchGate.claim(ATTEMPT);
        operation.dispatchGate.stop();
        check(!operation.dispatchGate.retiredAndDrained(),"Stop alone cannot drain owned claim");
        AtomicReference<Throwable> failure=new AtomicReference<>();
        Thread stranger=new Thread(()->{try{operation.sealCancellation();}catch(Throwable t){failure.set(t);}},"wrong-returner");
        stranger.start();join(stranger);check(failure.get()==null,"wrong thread safely returns");
        check(!operation.dispatchGate.retiredAndDrained(),"wrong thread cannot close claim");
        operation.sealCancellation();check(operation.dispatchGate.retiredAndDrained(),"creator returner closes uninvoked claim");
        check(!claim.dispatchAttempted&&claim.accepted==null,"Stop does not rewrite outcome");
        AtomicInteger effects=new AtomicInteger();refuse(claim,effects);check(effects.get()==0,"no delayed invoke after returner close");
    }
    private static void inFlight(boolean accepted,boolean throwsAfterEntry)throws Exception{
        Op operation=new Op();GeneralAppSession.DispatchClaim claim=operation.dispatchGate.claim(ATTEMPT);
        CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
        AtomicReference<Throwable> failure=new AtomicReference<>();AtomicInteger effects=new AtomicInteger();
        Thread action=new Thread(()->{try{claim.invoke(()->{effects.incrementAndGet();entered.countDown();
            if(!release.await(3,TimeUnit.SECONDS))throw new AssertionError("platform release timeout");
            if(throwsAfterEntry)throw new Exception("platform outcome unknown");return accepted;});}
            catch(Throwable t){failure.set(t);}},"owned-platform-call");
        action.start();check(entered.await(3,TimeUnit.SECONDS),"platform call entered");
        operation.sealCancellation();
        check(claim.dispatchAttempted&&claim.accepted==null,"in-flight result remains unknown");
        check(!operation.dispatchGate.retiredAndDrained(),"creator seal cannot drain already invoked call");
        refuse(claim,effects);check(effects.get()==1,"in-flight claim cannot replay");
        release.countDown();join(action);
        check(operation.dispatchGate.retiredAndDrained(),"actual platform return finally drains");
        check(throwsAfterEntry?failure.get()!=null:failure.get()==null,"actual platform outcome retained");
        check(throwsAfterEntry?claim.accepted==null:Boolean.valueOf(accepted).equals(claim.accepted),"accepted true/false/null never rewritten");
        refuse(claim,effects);check(effects.get()==1,"completed call cannot replay");
    }
    private static void exactCurrentClaim()throws Exception{
        Op operation=new Op();AtomicInteger effects=new AtomicInteger();
        GeneralAppSession.DispatchClaim first=operation.dispatchGate.claim(ATTEMPT);
        check(first.invoke(()->{effects.incrementAndGet();return true;}),"first accepted result");
        GeneralAppSession.DispatchClaim second=operation.dispatchGate.claim("11111111-1111-1111-1111-111111111111");
        check(second!=null&&second!=first,"second exact current claim");
        operation.sealCancellation();check(operation.dispatchGate.retiredAndDrained(),"only current uninvoked claim retired");
        check(first.dispatchAttempted&&Boolean.TRUE.equals(first.accepted),"older result unchanged");
        check(!second.dispatchAttempted&&second.accepted==null,"current uninvoked result unchanged");
        refuse(first,effects);refuse(second,effects);check(effects.get()==1,"neither older nor current claim replayed");
    }
    private static void staleCompletedSnapshot()throws Exception{
        Op operation=new Op();GeneralAppSession.DispatchClaim cached=operation.dispatchGate.claim(ATTEMPT);
        check(cached.invoke(()->true),"platform completes before retirement examines cached claim");
        operation.dispatchGate.stop();
        java.lang.reflect.Method retire=GeneralAppSession.DispatchClaim.class.getDeclaredMethod("retireBeforeInvoke");
        retire.setAccessible(true);retire.invoke(cached);
        check(operation.dispatchGate.retiredAndDrained(),"stale completed claim snapshot does not throw or reopen gate");
        check(cached.dispatchAttempted&&Boolean.TRUE.equals(cached.accepted),"stale snapshot preserves completed result");
    }
    public static void main(String[] args)throws Exception{
        boolean candidate=args.length==1&&"candidate".equals(args[0]);
        if(!candidate&&!(args.length==1&&"baseline".equals(args[0])))throw new IllegalArgumentException("candidate or baseline");
        originFailure(candidate);
        if(candidate){stopAndWrongThread();inFlight(true,false);inFlight(false,false);inFlight(false,true);exactCurrentClaim();staleCompletedSnapshot();}
        System.out.println("{\"schema\":\"hepta.uninvoked-dispatch-drain-regression.v1\",\"mode\":\""+args[0]+"\",\"passed\":true,\"checks\":"+checks+",\"phone_calls\":0}");
    }
}
