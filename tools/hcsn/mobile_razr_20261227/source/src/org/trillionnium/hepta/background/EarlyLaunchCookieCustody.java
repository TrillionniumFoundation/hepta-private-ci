package org.trillionnium.hepta.background;

import java.util.*;
import java.util.function.LongSupplier;

/**
 * Holds one real launch-cookie observation from the original owned root.
 * It supplies only the cookie part of a later complete first-claim proof.
 */
final class EarlyLaunchCookieCustody {
    interface Reader {Frame read(Object root)throws Exception;}
    static final class Frame {
        final List<BackgroundOwnedSingleTask.Task> roots,leaves;
        Frame(List<BackgroundOwnedSingleTask.Task> roots,List<BackgroundOwnedSingleTask.Task> leaves){
            this.roots=roots;this.leaves=leaves;
        }
    }
    private final int display,user,uid;
    private final String pkg;
    private final Reader reader;
    private final LongSupplier now,deadline;
    private Object root,cookie;
    private long boundAt=-1,boundDeadline=-1,observedAt=-1;
    private BackgroundOwnedSingleTask.Task observed;
    private int rootId=-1,reads;
    private String failure="";
    EarlyLaunchCookieCustody(int display,int user,int uid,String pkg,Reader reader,LongSupplier now,LongSupplier deadline){
        if(display<=1||user<=0||uid/100000!=user||pkg==null||reader==null||now==null||deadline==null)
            throw new IllegalArgumentException("EARLY_COOKIE_SCOPE");
        this.display=display;this.user=user;this.uid=uid;this.pkg=pkg;
        this.reader=reader;this.now=now;this.deadline=deadline;
    }
    synchronized void bind(Object root,Object cookie)throws Exception{
        ProfileTaskPolicy.need(this.root==null&&this.cookie==null&&root!=null&&cookie!=null,"EARLY_COOKIE_BINDING");
        long began=now.getAsLong(),until=deadline.getAsLong();
        ProfileTaskPolicy.need(began>=0&&began<until,"EARLY_COOKIE_BINDING_DEADLINE");
        this.root=root;this.cookie=cookie;boundAt=began;boundDeadline=until;
    }

    /** Optional read only. Failed or incomplete observations never create custody. */
    synchronized void observe(){
        if(root==null||observed!=null)return;
        long began=now.getAsLong(),until=Math.min(boundDeadline,deadline.getAsLong());
        if(began<boundAt||began>=until)return;
        try{
            reads++;
            Frame frame=reader.read(root);
            long ended=now.getAsLong();
            if(ended<began||ended-began>=1500||ended>=until)return;
            if(frame==null||frame.roots==null||frame.roots.size()!=1||frame.leaves==null||frame.leaves.size()!=1)return;
            BackgroundOwnedSingleTask.Task parent=frame.roots.get(0),leaf=frame.leaves.get(0);
            if(parent==null||parent.token!=root||parent.id<=0||parent.display!=display)return;
            if(!target(leaf)||leaf.id==parent.id||leaf.parent!=parent.id||leaf.token==root)return;
            boolean contains=false;
            if(leaf.cookies!=null)for(Object value:leaf.cookies)contains|=value==cookie;
            if(!contains)return;
            rootId=parent.id;observed=leaf;observedAt=ended;
        }catch(Exception e){failure=e.getClass().getName();}
    }
    synchronized boolean matches(Object expectedCookie,BackgroundOwnedSingleTask.Task originalRoot,
            BackgroundOwnedSingleTask.Task current){
        long currentTime=now.getAsLong();
        return observed!=null&&cookie==expectedCookie&&originalRoot!=null&&originalRoot.token==root
                &&originalRoot.id==rootId&&originalRoot.display==display&&currentTime>=observedAt
                &&observedAt>=boundAt&&observedAt<boundDeadline&&target(current)
                &&current.id==observed.id&&current.token==observed.token&&current.parent==rootId
                &&current.user==observed.user&&current.uid==observed.uid&&current.display==observed.display;
    }
    private boolean target(BackgroundOwnedSingleTask.Task leaf){
        return leaf!=null&&leaf.id>0&&leaf.token!=null&&leaf.display==display&&leaf.user==user
                &&leaf.uid==uid&&leaf.topUid==uid&&component(leaf.intentComponent)&&component(leaf.base)
                &&component(leaf.top)&&component(leaf.real)&&(leaf.orig==null||component(leaf.orig));
    }
    private boolean component(String value){return value!=null&&value.startsWith(pkg+"/");}
    synchronized Map<String,Object> evidence(Object expectedCookie,BackgroundOwnedSingleTask.Task originalRoot,
            BackgroundOwnedSingleTask.Task current){
        Map<String,Object> out=new LinkedHashMap<>();
        out.put("schema","hepta.early-launch-cookie-custody.v1");
        out.put("source","ORIGINAL_BOUND_ROOT_LIVE_TASKINFO");
        out.put("bound",root!=null);out.put("read_attempts",reads);out.put("captured",observed!=null);
        out.put("observed_elapsed_ms",observedAt<0?null:observedAt);
        out.put("observed_task_id",observed==null?null:observed.id);
        out.put("observed_root_id",observed==null?null:rootId);
        out.put("current_exact_binder_pair_matches",matches(expectedCookie,originalRoot,current));
        out.put("failure_type",failure);
        out.put("current_cookie_is_not_reconstructed",true);
        out.put("requires_original_complete_current_checks",true);
        out.put("serialized_task_ids_grant_authority",false);
        return Collections.unmodifiableMap(out);
    }
}
