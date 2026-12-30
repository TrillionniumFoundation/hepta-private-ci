package org.trillionnium.hepta.background;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.LongSupplier;

/** One-shot selected-app cleanup. The existing owner still verifies absence. */
final class OwnedTargetLeafRemoval {
    interface Reader { Frame read(Object rootToken)throws Exception; }
    interface RecentsReader { Map<Integer,ProfileTaskPolicy.Recent> read()throws Exception; }
    interface IdentityCheck { void check()throws Exception; }
    interface Effect { boolean remove(int taskId)throws Exception; }
    static final class Frame {
        final List<BackgroundOwnedSingleTask.Task> roots,leaves;
        Frame(List<BackgroundOwnedSingleTask.Task> roots,List<BackgroundOwnedSingleTask.Task> leaves){
            this.roots=roots==null?null:Collections.unmodifiableList(new ArrayList<>(roots));
            this.leaves=leaves==null?null:Collections.unmodifiableList(new ArrayList<>(leaves));
        }
    }
    private final int display,user,uid;
    private final Reader reader;
    private final RecentsReader recents;
    private final IdentityCheck installation;
    private final LongSupplier now,deadline;
    private final AtomicBoolean entered=new AtomicBoolean();
    private Object rootToken,rootCookie;

    OwnedTargetLeafRemoval(int display,int user,int uid,Reader reader,RecentsReader recents,
            IdentityCheck installation,LongSupplier now,LongSupplier deadline)throws Exception{
        need(display>1&&user>0&&uid>0&&uid/100000==user,"OWNED_LEAF_NATIVE_DOMAIN");
        need(reader!=null&&recents!=null&&installation!=null&&now!=null&&deadline!=null,
                "OWNED_LEAF_NATIVE_READER");
        this.display=display;this.user=user;this.uid=uid;this.reader=reader;
        this.recents=recents;this.installation=installation;this.now=now;this.deadline=deadline;
    }
    /** Called only after the existing launch-options readback succeeds. */
    synchronized void bind(Object token,Object cookie)throws Exception{
        need(token!=null&&cookie!=null&&rootToken==null&&rootCookie==null&&!entered.get(),
                "OWNED_LEAF_NATIVE_ROOT_BINDING");
        rootToken=token;rootCookie=cookie;
    }
    /**
     * False selects the unchanged permission/system-leaf path before any native
     * effect. Native attempts, refusals and exceptions never select fallback.
     */
    boolean removeIfTarget(Object leafToken,ProfileOwnedTask.CleanupEffectCheck check,Effect effect)throws Exception{
        final Object originalRoot;
        synchronized(this){
            need(rootToken!=null&&rootCookie!=null,"OWNED_LEAF_NATIVE_ROOT_NOT_BOUND");
            originalRoot=rootToken;
        }
        need(leafToken!=null&&check!=null&&effect!=null,"OWNED_LEAF_NATIVE_EFFECT_BINDING");
        need(entered.compareAndSet(false,true),"OWNED_LEAF_NATIVE_REPLAY");
        final long began=now.getAsLong(),until=deadline.getAsLong();
        fresh(began,until);
        installation.check();
        Frame before=reader.read(originalRoot);
        BackgroundOwnedSingleTask.Task first=owned(before,originalRoot,leafToken);
        if(first.uid!=uid)return false;
        requireTarget(first);
        Map<Integer,ProfileTaskPolicy.Recent> history=recents.read();
        need(history!=null,"OWNED_LEAF_NATIVE_RECENTS_MISSING");
        for(Map.Entry<Integer,ProfileTaskPolicy.Recent> entry:history.entrySet()){
            ProfileTaskPolicy.Recent row=entry.getValue();
            need(entry.getKey()!=null&&row!=null&&entry.getKey().intValue()==row.id,
                    "OWNED_LEAF_NATIVE_RECENT_IDENTITY");
            if(row.id==first.id)
                need(row.user==user&&row.uid==uid,"OWNED_LEAF_NATIVE_RECENT_OWNER_CHANGED");
            if(row.uid==uid)
                need(row.user==user&&row.id==first.id,"OWNED_LEAF_NATIVE_OTHER_TARGET_RECENT");
        }
        Frame after=reader.read(originalRoot);
        BackgroundOwnedSingleTask.Task second=owned(after,originalRoot,leafToken);
        requireTarget(second);
        need(first.id==second.id&&before.roots.get(0).id==after.roots.get(0).id,
                "OWNED_LEAF_NATIVE_PAIR_CHANGED");
        // Preserve the original retired-admission, physical-display and
        // ownership checks at the effect boundary, with no deadline extension.
        check.check();
        fresh(began,until);
        need(effect.remove(second.id),"OWNED_LEAF_NATIVE_RETURN_FALSE");
        return true;
    }
    private BackgroundOwnedSingleTask.Task owned(Frame frame,Object root,Object leaf)throws Exception{
        need(frame!=null&&frame.roots!=null&&frame.roots.size()==1,"OWNED_LEAF_NATIVE_ROOT_COUNT");
        BackgroundOwnedSingleTask.Task parent=frame.roots.get(0);
        need(parent!=null&&parent.token==root&&parent.id>=0&&parent.display==display,
                "OWNED_LEAF_NATIVE_ROOT_CHANGED");
        need(frame.leaves!=null&&frame.leaves.size()==1,"OWNED_LEAF_NATIVE_LEAF_COUNT");
        BackgroundOwnedSingleTask.Task child=frame.leaves.get(0);
        need(child!=null&&child.token==leaf&&child.id>=0&&child.id!=parent.id
                &&child.parent==parent.id&&child.display==display,"OWNED_LEAF_NATIVE_LEAF_CHANGED");
        return child;
    }
    private void requireTarget(BackgroundOwnedSingleTask.Task task)throws Exception{
        need(task.uid==uid&&task.user==user&&task.uid/100000==task.user,"OWNED_LEAF_NATIVE_TARGET_CHANGED");
    }
    private void fresh(long began,long until)throws Exception{
        long current=now.getAsLong();
        need(began>=0&&current>=began&&current-began<1500&&current<until
                &&current<deadline.getAsLong(),"OWNED_LEAF_NATIVE_READ_DEADLINE");
    }
    /** Named typed interface; no guessed transaction number or shell command. */
    static Effect nativeEffect(Object activityTasks)throws Exception{
        Class<?> api=Class.forName("android.app.IActivityTaskManager");
        need(activityTasks!=null&&api.isInstance(activityTasks),"OWNED_LEAF_NATIVE_SERVICE");
        Method remove=api.getMethod("removeTask",Integer.TYPE);
        need(remove.getReturnType()==Boolean.TYPE,"OWNED_LEAF_NATIVE_METHOD");
        return taskId->{
            Object result=remove.invoke(activityTasks,Integer.valueOf(taskId));
            need(result instanceof Boolean,"OWNED_LEAF_NATIVE_RETURN_TYPE");
            return ((Boolean)result).booleanValue();
        };
    }
    private static void need(boolean condition,String code)throws Exception{
        ProfileTaskPolicy.need(condition,code);
    }
}
