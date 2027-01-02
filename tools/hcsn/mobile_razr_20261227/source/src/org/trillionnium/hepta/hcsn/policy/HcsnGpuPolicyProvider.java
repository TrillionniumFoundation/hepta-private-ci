package org.trillionnium.hepta.hcsn.policy;

import org.trillionnium.hepta.hcsn.HcsnGpuForward;
import org.trillionnium.hepta.hcsn.HcsnStep;

/** Task-owned GLES bridge. No CPU or old-LLM fallback. Compile with actual Android sources. */
public final class HcsnGpuPolicyProvider implements HcsnPolicyEngine.Provider,AutoCloseable {
    private final HcsnGpuForward gpu;
    private final HcsnPolicyEngine.Task task;
    private final HcsnPolicyEngine.Clock clock;
    private final Thread owner;
    private final long anchorElapsedMillis,anchorNanos,originalTaskDeadlineNanos;
    private boolean closed,cleanupKnown;
    public HcsnGpuPolicyProvider(HcsnGpuForward gpu,HcsnPolicyEngine.Task task,HcsnPolicyEngine.Clock clock){
        HcsnPolicyEngine.need(gpu!=null&&task!=null&&clock!=null,"gpu_dependencies");
        HcsnPolicyEngine.need(gpu.modelSha256.equals(task.identity.checkpointSha256),"gpu_checkpoint_mismatch");
        this.gpu=gpu;this.task=task;this.clock=clock;owner=Thread.currentThread();
        // Capture nano first so clock-call latency makes the bridge conservative.
        anchorNanos=System.nanoTime();anchorElapsedMillis=clock.elapsedMillis();
        HcsnPolicyEngine.need(anchorElapsedMillis>=task.createdElapsedMillis&&anchorElapsedMillis<task.deadlineElapsedMillis,"gpu_task_expired");
        originalTaskDeadlineNanos=map(task.deadlineElapsedMillis);
    }
    private long map(long elapsed){
        try{return Math.addExact(anchorNanos,Math.multiplyExact(Math.subtractExact(elapsed,anchorElapsedMillis),1000000L));}
        catch(ArithmeticException e){throw new HcsnPolicyEngine.Rejected("gpu_deadline_overflow");}
    }
    public HcsnPolicyEngine.Identity identity(){return task.identity;}
    public String boundTaskId(){return task.taskId;}
    public HcsnPolicyEngine.Step step(float[] features,float[] state,long absoluteDeadlineElapsedMillis){
        HcsnPolicyEngine.need(!closed&&Thread.currentThread()==owner,"gpu_thread_or_closed");
        HcsnPolicyEngine.need(absoluteDeadlineElapsedMillis<=task.deadlineElapsedMillis&&absoluteDeadlineElapsedMillis>clock.elapsedMillis(),"gpu_original_deadline");
        long deadline=map(absoluteDeadlineElapsedMillis);
        HcsnPolicyEngine.need(deadline<=originalTaskDeadlineNanos,"gpu_deadline_extension");
        HcsnStep result=gpu.step(features.clone(),state.clone(),deadline);
        HcsnPolicyEngine.need(clock.elapsedMillis()<absoluteDeadlineElapsedMillis,"gpu_late_result");
        return new HcsnPolicyEngine.Step(result.state,result.heads);
    }
    public boolean cleanupKnown(){return cleanupKnown;}
    public void close(){
        HcsnPolicyEngine.need(Thread.currentThread()==owner,"gpu_cleanup_original_thread_required");
        if(cleanupKnown)return;
        closed=true;gpu.close();cleanupKnown=true;
    }
}
