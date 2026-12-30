package org.trillionnium.hepta.background;

import java.util.*;
import java.util.function.Consumer;

public final class OwnedTargetLeafRemovalHostTest {
    interface Case {void run()throws Exception;}
    static int checks;
    static void verify(boolean value,String message){if(!value)throw new AssertionError(message);}
    static void test(String name,Case action)throws Exception{action.run();checks++;System.out.println("PASS "+name);}
    static void refuses(String code,Case action)throws Exception{
        try{action.run();throw new AssertionError("accepted "+code);}
        catch(ProfileTaskPolicy.Refusal ex){verify(code.equals(ex.getMessage()),"wrong refusal "+ex);}
    }
    static final class EqualToken {
        @Override public boolean equals(Object other){return other instanceof EqualToken;}
        @Override public int hashCode(){return 1;}
    }
    static final class Run {
        final Object root=new EqualToken(),leaf=new EqualToken(),cookie=new Object();
        final ArrayList<String> log=new ArrayList<>();
        long now=1000,until=9000;
        int reads,effects,checks,installation;
        boolean accepted=true,failEffect,failCheck,failInstallation;
        Consumer<Run> duringCheck=r->{},duringRead=r->{};
        final Map<Integer,ProfileTaskPolicy.Recent> recents=new LinkedHashMap<>();
        OwnedTargetLeafRemoval.Frame first,second;
        OwnedTargetLeafRemoval removal;
        Run()throws Exception{
            first=pair(task(1223,966,10,-1,1010487,root),task(3844,966,10,1223,1010487,leaf));
            second=first;recents.put(3844,new ProfileTaskPolicy.Recent(3844,10,1010487));
            removal=new OwnedTargetLeafRemoval(966,10,1010487,token->{
                verify(token==root,"reader root identity");reads++;log.add("read"+reads);
                duringRead.accept(this);return reads==1?first:second;
            },()->{log.add("recents");return recents;},()->{
                installation++;log.add("installation");if(failInstallation)throw new Exception("installation failed");
            },()->now,()->until);
            removal.bind(root,cookie);
        }
        boolean remove()throws Exception{
            return removal.removeIfTarget(leaf,()->{
                checks++;log.add("check");duringCheck.accept(this);
                if(failCheck)throw new Exception("owner refused");
            },id->{effects++;log.add("effect");verify(id==3844,"wrong target "+id);
                if(failEffect)throw new Exception("IPC outcome unknown");return accepted;});
        }
    }
    static BackgroundOwnedSingleTask.Task task(int id,int display,int user,int parent,int uid,Object token){
        return new BackgroundOwnedSingleTask.Task(id,display,user,parent,uid,uid,1,token,Collections.emptyList(),
                "pkg/.Main","pkg/.Main","pkg/.Main","pkg/.Main","pkg/.Main",true,false);
    }
    static OwnedTargetLeafRemoval.Frame pair(BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf){
        return new OwnedTargetLeafRemoval.Frame(Collections.singletonList(root),Collections.singletonList(leaf));
    }
    static void rejected(String name,String code,Consumer<Run> setup)throws Exception{
        test(name,()->{Run r=new Run();setup.accept(r);refuses(code,()->r.remove());verify(r.effects==0,"effect on refusal");});
    }
    public static void main(String[] args)throws Exception{
        test("owned target invokes once after final owner check",()->{
            Run r=new Run();verify(r.remove(),"not selected");verify(r.effects==1&&r.reads==2&&r.checks==1,"bad counts");
            verify(r.log.equals(Arrays.asList("installation","read1","recents","read2","check","effect")),"wrong order "+r.log);
            refuses("OWNED_LEAF_NATIVE_REPLAY",()->r.remove());verify(r.effects==1,"replayed");
        });
        test("foreign profile task and personal same-package UID preserved",()->{
            Run r=new Run();r.recents.put(1224,new ProfileTaskPolicy.Recent(1224,10,1010999));
            r.recents.put(153,new ProfileTaskPolicy.Recent(153,0,10487));verify(r.remove(),"not selected");
        });
        test("owned live leaf may be excluded from recents",()->{
            Run r=new Run();r.recents.clear();verify(r.remove(),"not selected");
        });
        rejected("same UID recent with arbitrary affinity","OWNED_LEAF_NATIVE_OTHER_TARGET_RECENT",r->r.recents.put(9999,new ProfileTaskPolicy.Recent(9999,10,1010487)));
        rejected("owned recent UID changed","OWNED_LEAF_NATIVE_RECENT_OWNER_CHANGED",r->r.recents.put(3844,new ProfileTaskPolicy.Recent(3844,10,1010001)));
        rejected("root token equals but is not original binder","OWNED_LEAF_NATIVE_ROOT_CHANGED",r->r.first=pair(task(1223,966,10,-1,1010487,new EqualToken()),r.first.leaves.get(0)));
        rejected("leaf token equals but is not original binder","OWNED_LEAF_NATIVE_LEAF_CHANGED",r->r.first=pair(r.first.roots.get(0),task(3844,966,10,1223,1010487,new EqualToken())));
        rejected("leaf moved to main display","OWNED_LEAF_NATIVE_LEAF_CHANGED",r->r.first=pair(r.first.roots.get(0),task(3844,0,10,1223,1010487,r.leaf)));
        rejected("root moved to cover display","OWNED_LEAF_NATIVE_ROOT_CHANGED",r->r.first=pair(task(1223,1,10,-1,1010487,r.root),r.first.leaves.get(0)));
        rejected("leaf reparented","OWNED_LEAF_NATIVE_LEAF_CHANGED",r->r.first=pair(r.first.roots.get(0),task(3844,966,10,7777,1010487,r.leaf)));
        rejected("different current profile user","OWNED_LEAF_NATIVE_TARGET_CHANGED",r->r.first=pair(r.first.roots.get(0),task(3844,966,0,1223,1010487,r.leaf)));
        rejected("additional leaf in owned root","OWNED_LEAF_NATIVE_LEAF_COUNT",r->r.first=new OwnedTargetLeafRemoval.Frame(r.first.roots,Arrays.asList(r.first.leaves.get(0),task(9999,966,10,1223,1010487,new Object()))));
        rejected("additional root on owned display","OWNED_LEAF_NATIVE_ROOT_COUNT",r->r.first=new OwnedTargetLeafRemoval.Frame(Arrays.asList(r.first.roots.get(0),task(9999,966,10,-1,1010002,new Object())),r.first.leaves));
        rejected("root missing","OWNED_LEAF_NATIVE_ROOT_COUNT",r->r.first=new OwnedTargetLeafRemoval.Frame(Collections.emptyList(),r.first.leaves));
        rejected("leaf missing","OWNED_LEAF_NATIVE_LEAF_COUNT",r->r.first=new OwnedTargetLeafRemoval.Frame(r.first.roots,Collections.emptyList()));
        rejected("leaf identity changes between reads","OWNED_LEAF_NATIVE_PAIR_CHANGED",r->r.second=pair(r.first.roots.get(0),task(3845,966,10,1223,1010487,r.leaf)));
        rejected("target UID changes between reads","OWNED_LEAF_NATIVE_TARGET_CHANGED",r->r.second=pair(r.first.roots.get(0),task(3844,966,10,1223,1010002,r.leaf)));
        rejected("root id changes between reads","OWNED_LEAF_NATIVE_PAIR_CHANGED",r->r.second=pair(task(1224,966,10,-1,1010487,r.root),task(3844,966,10,1224,1010487,r.leaf)));
        rejected("read expires original deadline","OWNED_LEAF_NATIVE_READ_DEADLINE",r->r.duringRead=x->x.now=9000);
        rejected("owner check consumes freshness interval","OWNED_LEAF_NATIVE_READ_DEADLINE",r->r.duringCheck=x->x.now=2500);
        rejected("owner deadline is reduced","OWNED_LEAF_NATIVE_READ_DEADLINE",r->r.duringCheck=x->x.until=1000);
        rejected("clock goes backwards","OWNED_LEAF_NATIVE_READ_DEADLINE",r->r.duringRead=x->x.now=999);
        test("installation refusal never reaches framework effect",()->{
            Run r=new Run();r.failInstallation=true;try{r.remove();throw new AssertionError("accepted");}
            catch(Exception ex){verify("installation failed".equals(ex.getMessage()),"wrong exception");}
            verify(r.effects==0&&r.reads==0,"reached native");
        });
        test("existing owner refusal never reaches framework effect",()->{
            Run r=new Run();r.failCheck=true;try{r.remove();throw new AssertionError("accepted");}
            catch(Exception ex){verify("owner refused".equals(ex.getMessage()),"wrong exception");}
            verify(r.effects==0&&r.checks==1,"reached native");
        });
        test("false native return is unknown and never replayed",()->{
            Run r=new Run();r.accepted=false;refuses("OWNED_LEAF_NATIVE_RETURN_FALSE",()->r.remove());
            refuses("OWNED_LEAF_NATIVE_REPLAY",()->r.remove());verify(r.effects==1,"replayed false");
        });
        test("unknown IPC exception is never replayed",()->{
            Run r=new Run();r.failEffect=true;try{r.remove();throw new AssertionError("accepted");}
            catch(Exception ex){verify("IPC outcome unknown".equals(ex.getMessage()),"wrong exception");}
            refuses("OWNED_LEAF_NATIVE_REPLAY",()->r.remove());verify(r.effects==1,"replayed unknown");
        });
        test("non-target permission leaf retains legacy selection before native effect",()->{
            Run r=new Run();r.first=pair(r.first.roots.get(0),task(3844,966,10,1223,1010001,r.leaf));
            verify(!r.remove(),"unexpected native selection");verify(r.effects==0&&r.checks==0&&r.reads==1,"native called");
        });
        test("cannot rebind to another root",()->{
            Run r=new Run();refuses("OWNED_LEAF_NATIVE_ROOT_BINDING",()->r.removal.bind(new Object(),r.cookie));
        });
        test("physical display cannot create adapter",()->{
            refuses("OWNED_LEAF_NATIVE_DOMAIN",()->new OwnedTargetLeafRemoval(0,10,1010487,t->null,()->null,()->{},()->1000L,()->9000L));
        });
        test("unbound adapter cannot remove by imported task id",()->{
            OwnedTargetLeafRemoval a=new OwnedTargetLeafRemoval(966,10,1010487,t->null,()->null,()->{},()->1000L,()->9000L);
            refuses("OWNED_LEAF_NATIVE_ROOT_NOT_BOUND",()->a.removeIfTarget(new Object(),()->{},id->{throw new AssertionError("effect");}));
        });
        test("typed reflection returns framework boolean and exact id",()->{
            final int[] calls={0};
            android.app.IActivityTaskManager service=id->{calls[0]++;verify(id==3844,"wrong reflected id");return true;};
            verify(OwnedTargetLeafRemoval.nativeEffect(service).remove(3844),"typed return lost");
            verify(calls[0]==1,"typed invocation count");
        });
        test("typed reflection rejects a service outside the interface",()->{
            refuses("OWNED_LEAF_NATIVE_SERVICE",()->OwnedTargetLeafRemoval.nativeEffect(new Object()));
        });
        System.out.println("RESULT checks="+checks+" passed=true");
    }
}
