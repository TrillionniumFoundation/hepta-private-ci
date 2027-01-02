package org.trillionnium.hepta.local;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

/** HOST only. Cleanup booleans are explicit synthetic predicates, not JNI
 * receipts, actual App slot releases, hardware results or Android authority. */
public final class OwnerRetirementHostTests {
    private static final String TASK="1234567890abcdef1234567890abcdef";
    private static final List<String> CASES=new ArrayList<>();
    private interface Check { boolean value(); }
    private interface Action { void run(); }
    private static void need(boolean value,String why){if(!value)throw new AssertionError(why);}
    private static void pass(String name,boolean value){
        need(value,name);need(name.matches("[a-z0-9_]+")&&!CASES.contains(name),"unique literal case name");CASES.add(name);
    }
    private static void refused(String name,Action action){
        try{action.run();throw new AssertionError(name+" accepted");}
        catch(IllegalStateException expected){pass(name,true);}
    }
    private static void await(Check check,String why)throws Exception{
        long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(5);
        while(System.nanoTime()<until){if(check.value())return;Thread.sleep(1);}
        throw new AssertionError(why);
    }
    private static final class Fixture {
        final AtomicInteger calls=new AtomicInteger();
        final AtomicBoolean allowKnown=new AtomicBoolean(),throwOnce=new AtomicBoolean(),
                blockCleanup=new AtomicBoolean(),sameOwner=new AtomicBoolean(true);
        final CountDownLatch ready=new CountDownLatch(1),bodyRelease,cleanupEntered=new CountDownLatch(1),
                cleanupRelease=new CountDownLatch(1);
        final AtomicReference<GeneralAppHtpOwnerLoop.Ticket> ticket=new AtomicReference<>();
        final AtomicReference<Throwable> uncaught=new AtomicReference<>();
        final Thread owner;
        Fixture(boolean observedOriginalCleanup,boolean holdBody)throws Exception{
            bodyRelease=new CountDownLatch(holdBody?1:0);
            Runnable body=()->{
                GeneralAppHtpOwnerLoop.Ticket value=GeneralAppHtpOwnerLoop.attach(TASK,this::cleanup);
                ticket.set(value);
                if(observedOriginalCleanup)value.noteCleanupResult(false);
                ready.countDown();
                try{need(bodyRelease.await(5,TimeUnit.SECONDS),"HOST original body release timeout");}
                catch(InterruptedException interrupted){Thread.currentThread().interrupt();throw new IllegalStateException(interrupted);}
            };
            owner=new Thread(GeneralAppHtpOwnerLoop.wrap(body),"host-original-owner");
            owner.setDaemon(true);owner.setUncaughtExceptionHandler((thread,error)->uncaught.set(error));owner.start();
            need(ready.await(5,TimeUnit.SECONDS),"HOST owner readiness timeout");
        }
        private boolean cleanup(){
            if(Thread.currentThread()!=owner)sameOwner.set(false);
            calls.incrementAndGet();cleanupEntered.countDown();
            if(blockCleanup.get())try{
                need(cleanupRelease.await(5,TimeUnit.SECONDS),"HOST cleanup fixture release timeout");
            }catch(InterruptedException interrupted){Thread.currentThread().interrupt();throw new IllegalStateException(interrupted);}
            if(throwOnce.getAndSet(false))throw new IllegalStateException("HOST synthetic cleanup failure");
            return allowKnown.get();
        }
        boolean request(long milliseconds){
            long submitted=System.nanoTime();
            return ticket.get().requestReconciliation(submitted,submitted+TimeUnit.MILLISECONDS.toNanos(milliseconds));
        }
        void parked()throws Exception{
            await(()->{
                if(!ticket.get().bodyReturned()||owner.getState()!=Thread.State.WAITING)return false;
                for(StackTraceElement frame:owner.getStackTrace())
                    if(frame.getClassName().equals(GeneralAppHtpOwnerLoop.Ticket.class.getName())
                            &&frame.getMethodName().equals("finishOnOwner"))return true;
                return false;
            },"original owner did not enter retained cleanup wait");
        }
        void finish()throws Exception{
            allowKnown.set(true);blockCleanup.set(false);cleanupRelease.countDown();bodyRelease.countDown();
            parked();need(request(5000),"HOST synthetic known cleanup must be observed");owner.join(5000);
            need(!owner.isAlive()&&uncaught.get()==null,"HOST owner did not finish after predicate became known");
        }
    }
    private static void ordinaryAndPending()throws Exception{
        refused("outside_original_worker_scope_refused",GeneralAppHtpOwnerLoop::requireOwnerScope);
        AtomicInteger ordinary=new AtomicInteger();
        Thread untouched=new Thread(GeneralAppHtpOwnerLoop.wrap(ordinary::incrementAndGet),"host-no-htp-task");
        untouched.start();untouched.join(5000);
        pass("ordinary_non_htp_operation_exits",ordinary.get()==1&&!untouched.isAlive());
        Fixture f=new Fixture(true,false);f.parked();
        pass("unknown_cleanup_retains_original_owner",f.owner.isAlive()&&!f.ticket.get().cleanupKnown());
        pass("failed_original_cleanup_is_not_automatically_retried",f.calls.get()==0);
        pass("task_and_thread_identity_remain_exact",f.ticket.get().belongsTo(TASK,f.owner)
                &&!f.ticket.get().belongsTo("00000000000000000000000000000000",f.owner)
                &&!f.ticket.get().belongsTo(TASK,Thread.currentThread()));
        refused("foreign_thread_cannot_assert_cleanup",()->f.ticket.get().noteCleanupResult(true));
        long now=System.nanoTime();
        pass("expired_request_never_calls_cleanup",!f.ticket.get().requestReconciliation(now-2000000,now-1000000)
                &&f.calls.get()==0);
        refused("extended_cleanup_window_refused",()->{
            long start=System.nanoTime();f.ticket.get().requestReconciliation(start,start+TimeUnit.SECONDS.toNanos(6));
        });
        pass("unknown_retry_remains_pending",!f.request(5000)&&f.calls.get()==1&&f.owner.isAlive()
                &&!f.ticket.get().cleanupKnown());
        pass("retry_executes_only_on_original_owner",f.sameOwner.get());
        f.finish();
        pass("only_observed_known_predicate_ends_owner",f.calls.get()==2&&f.ticket.get().cleanupKnown()
                &&!f.owner.isAlive());
    }
    private static void blockedCleanup()throws Exception{
        Fixture f=new Fixture(true,false);f.parked();f.blockCleanup.set(true);
        AtomicReference<Boolean> result=new AtomicReference<>();
        Thread requester=new Thread(()->result.set(f.request(150)),"host-retained-signal");
        requester.start();need(f.cleanupEntered.await(5,TimeUnit.SECONDS),"HOST cleanup never entered");
        pass("concurrent_request_cannot_enter_second_close",!f.request(5000)&&f.calls.get()==1);
        requester.join(5000);
        pass("caller_window_can_expire_without_inventing_drain",Boolean.FALSE.equals(result.get())
                &&f.owner.isAlive()&&!f.ticket.get().cleanupKnown());
        f.cleanupRelease.countDown();f.blockCleanup.set(false);f.parked();
        pass("late_unknown_return_preserves_original_owner",f.calls.get()==1&&!f.ticket.get().cleanupKnown());
        f.finish();
        pass("later_explicit_request_uses_same_owner",f.calls.get()==2&&f.sameOwner.get()&&!f.owner.isAlive());
    }
    private static void expiredQueue()throws Exception{
        Fixture f=new Fixture(true,true);
        pass("signal_queue_time_consumes_original_window",!f.request(50)&&f.calls.get()==0);
        f.bodyRelease.countDown();f.parked();
        pass("expired_queued_request_is_discarded_without_close",f.calls.get()==0&&!f.ticket.get().cleanupKnown());
        f.finish();
        pass("fresh_explicit_request_after_queue_expiry_can_close",f.calls.get()==1&&f.sameOwner.get());
    }
    private static void exceptionalBodyAndRetry()throws Exception{
        Fixture f=new Fixture(false,false);f.parked();
        pass("unobserved_body_exit_gets_one_original_owner_cleanup",f.calls.get()==1&&f.sameOwner.get());
        f.throwOnce.set(true);
        pass("cleanup_exception_cannot_retire_owner",!f.request(5000)&&f.owner.isAlive()
                &&!f.ticket.get().cleanupKnown()&&f.calls.get()==2);
        f.finish();
        pass("exception_does_not_remove_reconciliation_route",f.calls.get()==3&&!f.owner.isAlive());
    }
    public static void main(String[] args)throws Exception{
        need(args.length==0,"no runtime/App/device inputs accepted");
        ordinaryAndPending();blockedCleanup();expiredQueue();exceptionalBodyAndRetry();
        need(new HashSet<>(CASES).size()==CASES.size(),"unique actual test cases");
        StringBuilder cases=new StringBuilder("[");
        for(int i=0;i<CASES.size();i++){if(i>0)cases.append(',');cases.append('"').append(CASES.get(i)).append('"');}
        cases.append(']');
        System.out.println("{\"schema\":\"hepta.host-owner-retirement-tests.v1\",\"passed\":true,"
                +"\"case_count\":"+CASES.size()+",\"cases\":"+cases+","
                +"\"synthetic_cleanup_predicate_only\":true,\"actual_app_slot_exercised\":false,"
                +"\"native_close_calls\":0,\"android_executed\":false,\"actual_026_method_amended\":false,"
                +"\"app_integration_qualified\":false}");
    }
}
