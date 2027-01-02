package org.trillionnium.hepta.local;

import java.util.concurrent.TimeUnit;

/** Keeps the original GeneralApp worker available for cleanup after its Run body
 * returns. This class has no model, input, display, lease-release or native API. */
final class GeneralAppHtpOwnerLoop {
    interface Cleanup { boolean closeOnOwner(); }
    private static final ThreadLocal<Scope> CURRENT=new ThreadLocal<>();
    private GeneralAppHtpOwnerLoop(){}

    /** Called only by the narrow original GeneralAppSession.startWorker amendment. */
    static Runnable wrap(final Runnable original){
        if(original==null)throw new IllegalArgumentException("original operation required");
        return ()->{
            if(CURRENT.get()!=null)throw new IllegalStateException("owner loop cannot be nested");
            Scope scope=new Scope(Thread.currentThread());CURRENT.set(scope);
            try{original.run();}
            finally{
                try{scope.finishOnOwner();}
                finally{CURRENT.remove();}
            }
        };
    }
    static void requireOwnerScope(){
        Scope scope=CURRENT.get();
        if(scope==null||scope.owner!=Thread.currentThread()||scope.bodyReturned)
            throw new IllegalStateException("original GeneralApp owner loop is not installed");
    }
    static Ticket attach(String taskId,Cleanup cleanup){
        requireOwnerScope();Scope scope=CURRENT.get();
        if(taskId==null||!taskId.matches("[0-9a-f]{32}")||cleanup==null||scope.ticket!=null)
            throw new IllegalStateException("one actual task cleanup per original owner loop required");
        Ticket value=new Ticket(scope,taskId,cleanup);scope.ticket=value;return value;
    }
    private static final class Scope {
        final Thread owner;Ticket ticket;boolean bodyReturned;
        Scope(Thread owner){this.owner=owner;}
        void finishOnOwner(){
            if(Thread.currentThread()!=owner)throw new IllegalStateException("foreign loop owner");
            bodyReturned=true;
            Ticket value=ticket;
            if(value!=null)value.finishOnOwner();
        }
    }
    private static final class Request {
        final long sequence,submittedNanos,deadlineNanos;
        boolean finished,cleanupKnown;
        Request(long sequence,long submitted,long deadline){
            this.sequence=sequence;submittedNanos=submitted;deadlineNanos=deadline;
        }
    }
    static final class Ticket {
        private final Scope scope;
        private final String taskId;
        private final Cleanup cleanup;
        private final Object lock=new Object();
        private boolean cleanupAttemptObserved,cleanupKnown,bodyReturned,executing;
        private Request queued,running;
        private long sequence;
        private Ticket(Scope scope,String taskId,Cleanup cleanup){
            this.scope=scope;this.taskId=taskId;this.cleanup=cleanup;
        }
        boolean belongsTo(String exactTaskId,Thread exactOwner){
            return taskId.equals(exactTaskId)&&scope.owner==exactOwner&&scope.ticket==this;
        }
        boolean ownerAlive(){return scope.owner.isAlive();}
        private void requireOwner(){
            if(Thread.currentThread()!=scope.owner||CURRENT.get()!=scope||scope.ticket!=this)
                throw new IllegalStateException("cleanup must remain on its original worker");
        }
        boolean canRegisterOnOwner(String exactTaskId,Thread exactOwner){
            requireOwner();
            synchronized(lock){
                return belongsTo(exactTaskId,exactOwner)&&cleanupAttemptObserved&&!cleanupKnown;
            }
        }
        /** Called by the real adapter after its actual endTask result is known. */
        void noteCleanupResult(boolean known){
            requireOwner();
            synchronized(lock){
                if(cleanupKnown&&!known)throw new IllegalStateException("known cleanup cannot be reversed");
                cleanupAttemptObserved=true;cleanupKnown|=known;lock.notifyAll();
            }
        }
        /**
         * Only the original engine's captured user-Stop reconciliation invokes
         * this signal. The caller never performs cleanup or inherits ownership.
         * One immutable cleanup-only window is consumed, including queue time.
         */
        boolean requestReconciliation(long submittedNanos,long deadlineNanos){
            if(Thread.currentThread()==scope.owner||deadlineNanos<=submittedNanos
                    ||deadlineNanos-submittedNanos>TimeUnit.SECONDS.toNanos(5))
                throw new IllegalStateException("bounded foreign-thread cleanup signal required");
            boolean interrupted=false;
            try{
                synchronized(lock){
                    if(cleanupKnown)return true;
                    long now=System.nanoTime();
                    if(!cleanupAttemptObserved||!scope.owner.isAlive()||now<submittedNanos||now>=deadlineNanos
                            ||queued!=null||running!=null||executing)return false;
                    Request request=new Request(++sequence,submittedNanos,deadlineNanos);
                    queued=request;lock.notifyAll();
                    while(!request.finished){
                        long remaining=deadlineNanos-System.nanoTime();
                        if(remaining<=0)return false;
                        try{TimeUnit.NANOSECONDS.timedWait(lock,remaining);}
                        catch(InterruptedException stopped){interrupted=true;return false;}
                    }
                    return request.cleanupKnown;
                }
            }finally{if(interrupted)Thread.currentThread().interrupt();}
        }
        private void attemptCleanup(){
            requireOwner();boolean known=false;
            try{known=cleanup.closeOnOwner();}
            catch(RuntimeException|Error unavailable){/* Unknown cleanup retains this original owner. */}
            noteCleanupResult(known);
        }
        private void finishOnOwner(){
            requireOwner();boolean interrupted=Thread.interrupted();
            try{
                boolean needsInitial;
                synchronized(lock){bodyReturned=true;needsInitial=!cleanupAttemptObserved;}
                // Covers an exceptional exit before Run's ordinary endTask reached
                // the holder. A previous failed attempt is never retried here.
                if(needsInitial)attemptCleanup();
                for(;;){
                    Request request;
                    synchronized(lock){
                        while(!cleanupKnown&&queued==null){
                            try{lock.wait();}
                            catch(InterruptedException stopped){interrupted=true;}
                        }
                        if(cleanupKnown)return;
                        request=queued;queued=null;running=request;
                        if(System.nanoTime()>=request.deadlineNanos){
                            request.finished=true;request.cleanupKnown=false;running=null;lock.notifyAll();continue;
                        }
                        executing=true;
                    }
                    try{attemptCleanup();}
                    finally{
                        if(Thread.interrupted())interrupted=true;
                        synchronized(lock){
                            executing=false;request.cleanupKnown=cleanupKnown;request.finished=true;
                            running=null;lock.notifyAll();
                        }
                    }
                }
            }finally{if(interrupted)Thread.currentThread().interrupt();}
        }
        boolean bodyReturned(){
            synchronized(lock){return bodyReturned;}
        }
        boolean cleanupKnown(){
            synchronized(lock){return cleanupKnown;}
        }
    }
}
