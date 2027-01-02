package org.trillionnium.hepta.local;

import java.lang.reflect.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.*;

/** Actual candidate methods and DispatchGate, with explicit HOST live-object
 * and clock fixtures. No Run scope, Android capture, model or input is executed. */
public final class JdDispatchLifetimeRegression {
    static final JSONArray checks=new JSONArray();
    static final Object unsafe;static final Method allocate;
    static JSONObject workflow,source,proposal,attempt,ready,journal;
    static long admission,selectedDeadline,finalReadFinished,attemptFinished,taskDeadline,leaseDeadline;
    static{try{Class<?> c=Class.forName("sun.misc.Unsafe");Field f=c.getDeclaredField("theUnsafe");f.setAccessible(true);
        unsafe=f.get(null);allocate=c.getMethod("allocateInstance",Class.class);
    }catch(Exception e){throw new ExceptionInInitializerError(e);}}
    interface Work{void run()throws Exception;}
    static Object alloc(Class<?> c)throws Exception{return allocate.invoke(unsafe,c);}
    static Object alloc(String n)throws Exception{return alloc(Class.forName("org.trillionnium.hepta.local."+n));}
    static Field field(Class<?> c,String n)throws Exception{
        for(;c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}
        throw new NoSuchFieldException(n);
    }
    static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
    static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
    static Object call(Object o,String n,Class<?>[] types,Object...args)throws Exception{
        Method m=o.getClass().getDeclaredMethod(n,types);m.setAccessible(true);
        try{return m.invoke(o,args);}catch(InvocationTargetException e){
            if(e.getCause() instanceof Exception)throw (Exception)e.getCause();throw (Error)e.getCause();}
    }
    static void ok(String name,boolean pass)throws Exception{
        checks.put(new JSONObject().put("name",name).put("pass",pass));if(!pass)throw new AssertionError(name);
    }
    static void deny(String name,String code,Work w)throws Exception{
        Exception error=null;try{w.run();}catch(Exception e){error=e;}
        ok(name,error instanceof IllegalStateException&&error.getMessage().contains(code));
    }
    static ActionDecision originalFieldsAction()throws Exception{
        JSONObject raw=proposal.getJSONObject("typed_proposal"),ordered=new JSONObject();
        // The explicit-read HOST grammar requires its textual label before id.
        // Preserve all original values; this constructs only a live HOST fixture.
        for(String key:new String[]{"action","observation_id","package","node_label","node_id"})ordered.put(key,raw.get(key));
        return ActionDecision.parse(ordered.toString(),ActionDecision.EXPLICIT_READ_ACTION_SCHEMA);
    }
    static final class Fixture {
        final GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);
        final GeneralAppResource resource=(GeneralAppResource)alloc(GeneralAppResource.class);
        final GeneralAppHcsnJdQuery.Request request=(GeneralAppHcsnJdQuery.Request)alloc(GeneralAppHcsnJdQuery.Request.class);
        final GeneralAppObservation view=(GeneralAppObservation)alloc(GeneralAppObservation.class);
        final LocalInference.CurrentTask task=(LocalInference.CurrentTask)alloc(LocalInference.CurrentTask.class);
        final Class<?> selectedType=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnJdQuery$Selected");
        final Object selected=alloc(selectedType);
        final String mid=proposal.getString("model_run_id");
        final ActionDecision action=originalFieldsAction();
        final GeneralAppSession.DispatchGate gate=new GeneralAppSession.DispatchGate();
        Fixture()throws Exception{
            android.os.SystemClock.now=admission;
            set(run,"dispatchGate",gate);set(run,"hcsnJdRequest",request);
            set(resource,"expires",leaseDeadline);set(view,"run",run);
            set(view,"started",source.getLong("started_elapsed_ms"));set(view,"completed",source.getLong("finished_elapsed_ms"));
            set(view,"id",source.getString("observation_id"));
            set(task,"taskDeadlineElapsedMillis",taskDeadline);
            set(selected,"source",view);set(selected,"action",action);set(selected,"modelRunId",mid);set(selected,"deadline",selectedDeadline);
            set(request,"run",run);set(request,"resource",resource);set(request,"originalTask",task);
            set(request,"thread",Thread.currentThread());set(request,"pending",selected);
        }
        void admit(long now)throws Exception{call(request,"admitDispatch",new Class<?>[]{selectedType,long.class},selected,now);}
        void guard()throws Exception{guard(view,action,mid,true);}
        void guard(GeneralAppObservation v,ActionDecision a,String id,boolean start)throws Exception{
            call(request,"requireOriginState",new Class<?>[]{GeneralAppObservation.class,ActionDecision.class,String.class,boolean.class},v,a,id,start);
        }
        void retire()throws Exception{call(request,"retireDispatch",new Class<?>[]{});}
        long end()throws Exception{return (Long)get(request,"dispatchPreparationDeadline");}
    }
    static void originalEvidence()throws Exception{
        JSONObject r=attempt.getJSONObject("final_input_read");
        ok("original014 model actually made two GPU forwards",workflow.getInt("actual_gpu_forward_calls")==2&&workflow.getInt("typed_numeric_decisions")==1);
        ok("original014 successful final read crossed selection deadline by 72ms",r.getBoolean("complete")&&finalReadFinished-selectedDeadline==72);
        ok("original014 original preparation and final read deadlines had not expired",attemptFinished<r.getLong("original_preparation_deadline_elapsed_ms")&&attemptFinished<r.getLong("read_deadline_elapsed_ms"));
        ok("original014 no platform input or accepted result",!attempt.getBoolean("dispatch_attempted")&&attempt.opt("accepted")==JSONObject.NULL&&"HCSN_JD_LIVE_TYPED_PROPOSAL_ORIGIN".equals(attempt.getString("error")));
    }
    static void positive()throws Exception{
        Fixture f=new Fixture();f.admit(admission);f.guard();
        ok("actual production dispatcher function fixes first preparation deadline",f.end()==attempt.getJSONObject("final_input_read").getLong("original_preparation_deadline_elapsed_ms"));
        android.os.SystemClock.now=attemptFinished;
        GeneralAppSession.DispatchClaim claim=f.gate.claim(attempt.getString("attempt_id"));
        ok("real Gate claimed before repeated origin guard",claim!=null&&!claim.dispatchAttempted&&claim.accepted==null);
        f.guard();int[] input={0};boolean accepted=claim.invoke(()->{input[0]++;return true;});
        ok("same original admitted selection survives original014 final-read timing",accepted&&input[0]==1&&claim.dispatchAttempted&&Boolean.TRUE.equals(claim.accepted));
        deny("real Gate prevents second invoke","already consumed",()->claim.invoke(()->{input[0]++;return true;}));
        f.retire();f.gate.stop();ok("original single HOST platform callback drained",input[0]==1&&f.gate.retiredAndDrained());
        deny("retired dispatch cannot reuse origin","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard());
        ok("retire erases both timing fields",(Long)get(f.request,"dispatchPreparationStarted")==0&&f.end()==0);
    }
    static void deadlines()throws Exception{
        Fixture late=new Fixture();deny("selection deadline equality still denies new dispatch","ONE_CURRENT_TYPED_DISPATCH",()->late.admit(selectedDeadline));
        ok("late selection never opens dispatch lifetime",!((Boolean)get(late.request,"dispatchInFlight"))&&late.end()==0);
        Fixture future=new Fixture();deny("admission before source completion denied","ONE_CURRENT_TYPED_DISPATCH",()->future.admit(source.getLong("finished_elapsed_ms")-1));
        Fixture f=new Fixture();f.admit(admission);long end=f.end();
        deny("second admission cannot extend live dispatch","ONE_CURRENT_TYPED_DISPATCH",()->f.admit(admission+1));
        ok("failed readmission preserves original deadline",f.end()==end);
        android.os.SystemClock.now=end;deny("preparation deadline equality denies guard","DISPATCH_PREPARATION_EXPIRED",()->f.guard());
        android.os.SystemClock.now=admission-1;deny("clock before original dispatch denied","DISPATCH_PREPARATION_EXPIRED",()->f.guard());
        Fixture t=new Fixture();set(t.task,"taskDeadlineElapsedMillis",admission+2000);t.admit(admission);
        ok("original total task deadline remains upper bound",t.end()==admission+2000);
        android.os.SystemClock.now=t.end();deny("task deadline equality remains expired","DISPATCH_PREPARATION_EXPIRED",()->t.guard());
        Fixture l=new Fixture();set(l.resource,"expires",admission+2500);l.admit(admission);ok("original display lease remains upper bound",l.end()==admission+2500);
        Fixture h=new Fixture();set(h.request,"homeRecoveryDecisionDeadline",admission+1750);h.admit(admission);
        ok("one original home recovery deadline cannot be extended",h.end()==admission+1750);
        Fixture o=new Fixture();Object home=alloc("GeneralAppHcsnJdQuery$Request$HomeReadAttempt");
        set(home,"selected",o.selected);set(home,"deadline",admission+1900);set(o.request,"originalHomeRead",home);o.admit(admission);
        ok("original first home read deadline cannot be extended",o.end()==admission+1900);
        Fixture e=new Fixture();set(e.request,"homeRecoveryDecisionDeadline",admission);deny("expired original recovery cannot start","DISPATCH_PREPARATION_EXPIRED",()->e.admit(admission));
        Fixture shortTask=new Fixture();set(shortTask.task,"taskDeadlineElapsedMillis",admission+1499);
        deny("existing minimum preparation budget remains enforced","PREPARATION_BUDGET",()->shortTask.admit(admission));
    }
    static void identities()throws Exception{
        Fixture f=new Fixture();f.admit(admission);android.os.SystemClock.now=attemptFinished;
        GeneralAppObservation v=(GeneralAppObservation)alloc(GeneralAppObservation.class);
        deny("different source object cannot borrow admitted lifetime","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard(v,f.action,f.mid,true));
        ActionDecision copy=originalFieldsAction();
        deny("byte-identical action copy is not original live action","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard(f.view,copy,f.mid,true));
        deny("different model selection denied","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard(f.view,f.action,"foreign",true));
        set(f.view,"run",alloc(GeneralAppSession.Run.class));deny("different live task denied","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard());set(f.view,"run",f.run);
        set(f.request,"pending",null);deny("retired pending selection denied","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard());set(f.request,"pending",f.selected);
        set(f.request,"returned",new JSONObject());deny("already returned dispatch denied","LIVE_TYPED_PROPOSAL_ORIGIN",()->f.guard());set(f.request,"returned",null);
        Throwable[] error={null};Thread other=new Thread(()->{try{f.guard();}catch(Throwable e){error[0]=e;}});other.start();other.join();
        ok("foreign thread cannot use dispatch lifetime",error[0] instanceof IllegalStateException&&error[0].getMessage().contains("LIVE_TYPED_PROPOSAL_ORIGIN"));
        f.guard();ok("identity rejections do not mutate original live window",f.end()==attempt.getJSONObject("final_input_read").getLong("original_preparation_deadline_elapsed_ms"));
        f.retire();Fixture idle=new Fixture();deny("not-yet-admitted selection has no origin authority","LIVE_TYPED_PROPOSAL_ORIGIN",()->idle.guard());
    }
    static JSONObject raw(Path root,String name,String expected)throws Exception{
        byte[] b=Files.readAllBytes(root.resolve(name));if(!MobiMindContract.sha(b).equals(expected))throw new AssertionError("raw original SHA "+name);
        return new JSONObject(new String(b,StandardCharsets.UTF_8));
    }
    public static void main(String[] args)throws Exception{
        Path root=Paths.get(args[0]);
        workflow=raw(root,"task-hcsn-jd-query.json.raw","db88bff1886e68005b49153f06dda808139bdb218ce7667a88fb117b4d9870ab");
        proposal=raw(root,"task-hcsn-jd-proposal-87f4b1bdf2f54c859916709f92c21f5e.json.raw","b492a271361f5384cbf43a28bb3e232d79baece344dccd45bee663a70ac3f613");
        source=raw(root,"task-observation-20fc992f82444a9880ae4e9d56ad423e.json.raw","3891d7e83b7b5184a6cd7f232c540a0c178e52872def8e74092f56ee9bd22ebf");
        attempt=raw(root,"task-attempt-6d7e9b4c-6b79-4f4a-91d4-e23c044dab08.result.json.raw","9821edfb877896f31cdfc4f195cb098d658ba62e9a205aa3516e869607401777");
        ready=raw(root,"gpu-READY.json.raw","610de5bf871dabe785edc6f2c437f26a2529fc2d2a146dccce3037d218633b8f");
        journal=raw(root,"journal.raw","0a0ea7627242ced68f5d706688834d32315dd397f53a9108267e20203d0bd963");
        JSONObject read=attempt.getJSONObject("final_input_read");
        admission=read.getLong("original_preparation_deadline_elapsed_ms")-16000;
        selectedDeadline=workflow.getJSONArray("events").getJSONObject(0).getLong("original_deadline_elapsed_ms");
        finalReadFinished=read.getLong("finished_elapsed_ms");attemptFinished=attempt.getLong("finished_elapsed_ms");
        taskDeadline=ready.getLong("original_task_deadline_elapsed_ms");leaseDeadline=journal.getLong("expires_elapsed_ms");
        originalEvidence();positive();deadlines();identities();
        System.out.println(new JSONObject().put("schema","hepta.jd016.actual-class-dispatch-lifetime-qualification.v1")
            .put("pass",true).put("check_count",checks.length()).put("checks",checks)
            .put("actual014_original_bytes_pinned",true).put("production_application_class_overrides",false)
            .put("actual_Gate_claim_guard_invoke_order_tested",true).put("scope_and_Android_environment_executed",false)
            .put("unsafe_live_objects_and_clock_are_HOST_fixtures",true).put("phone_calls",0).put("model_calls",0)
            .put("producer_class_source",GeneralAppHcsnJdQuery.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("json_class_source",JSONObject.class.getProtectionDomain().getCodeSource().getLocation().toString()));
    }
}
