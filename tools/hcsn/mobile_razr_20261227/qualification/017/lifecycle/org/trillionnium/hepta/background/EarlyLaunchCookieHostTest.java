package org.trillionnium.hepta.background;

import java.lang.reflect.*;
import java.util.*;
import java.util.function.Consumer;
import sun.misc.Unsafe;

public final class EarlyLaunchCookieHostTest {
    static final String PKG="ctrip.android.view",SPLASH=PKG+"/ctrip.business.splash.CtripSplashActivity",
            HOME=PKG+"/ctrip.android.publicproduct.home.view.CtripHomeActivity";
    interface Case {void run()throws Exception;}
    static int checks;
    static void need(boolean value,String code){if(!value)throw new AssertionError(code);}
    static void test(String name,Case action)throws Exception{action.run();checks++;System.out.println("PASS "+name);}
    static BackgroundOwnedSingleTask.Task task(int id,int display,int user,int parent,int uid,Object token,Object cookie,String component){
        return new BackgroundOwnedSingleTask.Task(id,display,user,parent,uid,uid,1,token,
                cookie==null?Collections.emptyList():Collections.singletonList(cookie),
                component,component,component,component,component,true,true);
    }
    static final class Run {
        final Object root=new Object(),leaf=new Object(),cookie=new Object();
        long now=1000,deadline=8000;int reads;
        EarlyLaunchCookieCustody.Frame frame;
        EarlyLaunchCookieCustody custody;
        BackgroundOwnedSingleTask.Task originalRoot,current;
        Consumer<Run> duringRead=r->{};
        boolean throwRead;
        Run()throws Exception{
            originalRoot=task(1230,973,10,-1,1010367,root,null,SPLASH);
            current=task(3846,973,10,1230,1010367,leaf,null,HOME);
            frame=pair(originalRoot,task(3846,973,10,1230,1010367,leaf,cookie,SPLASH));
            custody=new EarlyLaunchCookieCustody(973,10,1010367,PKG,t->{
                need(t==root,"root binder");reads++;duringRead.accept(this);
                if(throwRead)throw new Exception("fixture read failed");return frame;
            },()->now,()->deadline);
            custody.bind(root,cookie);
        }
        boolean matches(){return custody.matches(cookie,originalRoot,current);}
        void capture(){custody.observe();}
    }
    static EarlyLaunchCookieCustody.Frame pair(BackgroundOwnedSingleTask.Task root,BackgroundOwnedSingleTask.Task leaf){
        return new EarlyLaunchCookieCustody.Frame(Collections.singletonList(root),Collections.singletonList(leaf));
    }
    static void negative(String name,Consumer<Run> mutation)throws Exception{
        test(name,()->{Run r=new Run();mutation.accept(r);r.capture();need(!r.matches(),"accepted "+name);});
    }
    static Unsafe unsafe()throws Exception{
        Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);return (Unsafe)f.get(null);
    }
    static void set(Object target,String field,Object value)throws Exception{
        Class<?> type=target.getClass();Field f=null;while(type!=null){
            try{f=type.getDeclaredField(field);break;}catch(NoSuchFieldException e){type=type.getSuperclass();}
        }need(f!=null,"field "+field);f.setAccessible(true);f.set(target,value);
    }
    static Object get(Object target,String name)throws Exception{
        Field f=target.getClass().getDeclaredField(name);f.setAccessible(true);return f.get(target);
    }
    static final class Owner {
        final Run r;
        final ProfileOwnedTask owner;
        final ProfileTaskPlatform platform;
        final ProfileTaskPolicy.Snapshot snapshot;
        Owner()throws Exception{
            r=new Run();platform=(ProfileTaskPlatform)unsafe().allocateInstance(ProfileTaskPlatform.class);
            set(platform,"earlyLaunchCookie",r.custody);set(platform,"publicForeground",true);
            ProfileIdentity identity=new ProfileIdentity(10,10,0,ProfileIdentity.MANAGED);
            Map<String,String> apks=Collections.singletonMap("base",String.join("",Collections.nCopies(64,"a")));
            ProfileTarget target=new ProfileTarget(identity,1010367,PKG,SPLASH,1L,apks,
                    Collections.singleton(String.join("",Collections.nCopies(64,"b"))));
            owner=(ProfileOwnedTask)unsafe().allocateInstance(ProfileOwnedTask.class);
            set(owner,"platform",platform);set(owner,"target",target);set(owner,"display",973);
            set(owner,"root",r.originalRoot);set(owner,"launchCookie",r.cookie);
            set(owner,"beforeIds",new HashSet<Integer>());set(owner,"dispatchMarked",true);
            set(owner,"prepared",true);set(owner,"startAccepted",false);
            snapshot=new ProfileTaskPolicy.Snapshot(Collections.singletonList(new ProfileTaskPolicy.Root(
                    1230,973,10,1,true,HOME,HOME,new int[]{3846},new int[]{10},new String[]{HOME},
                    new int[][]{new int[]{0,0,1224,2992}})));
        }
        void validate(BackgroundOwnedSingleTask.Task task,ProfileTaskPolicy.Snapshot s)throws Exception{
            Method m=ProfileOwnedTask.class.getDeclaredMethod("requireLeaf",BackgroundOwnedSingleTask.Task.class,ProfileTaskPolicy.Snapshot.class);
            m.setAccessible(true);
            try{m.invoke(owner,task,s);}catch(InvocationTargetException e){
                Throwable t=e.getCause();if(t instanceof Exception)throw (Exception)t;throw new AssertionError(t);
            }
        }
    }
    static void refusal(String code,Case action)throws Exception{
        try{action.run();throw new AssertionError("accepted "+code);}
        catch(ProfileTaskPolicy.Refusal e){need(code.equals(e.getMessage()),"unexpected "+e);}
    }
    public static void main(String[] args)throws Exception{
        boolean baseline=args.length>0&&args[0].equals("baseline");
        if(baseline){
            Owner o=new Owner();o.r.capture();
            refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(o.r.current,o.snapshot));
            System.out.println("BASELINE original016 rejects same-token cookie departure");return;
        }
        test("actual original cookie captured before same-token Home transition",()->{
            Run r=new Run();need(!r.matches(),"unobserved");r.capture();need(r.matches(),"lost real cookie");
            r.frame=pair(r.originalRoot,task(3846,973,10,1230,1010367,r.leaf,null,HOME));
            r.capture();need(r.reads==1&&r.matches(),"custody reread");
        });
        negative("no observed cookie grants no custody",r->r.frame=pair(r.originalRoot,r.current));
        negative("different cookie grants no custody",r->r.frame=pair(r.originalRoot,task(3846,973,10,1230,1010367,r.leaf,new Object(),SPLASH)));
        negative("foreign original root token",r->r.frame=pair(task(1230,973,10,-1,1010367,new Object(),null,SPLASH),r.frame.leaves.get(0)));
        negative("capture on main display",r->r.frame=pair(r.originalRoot,task(3846,0,10,1230,1010367,r.leaf,r.cookie,SPLASH)));
        negative("capture with another full UID",r->r.frame=pair(r.originalRoot,task(3846,973,10,1230,1010001,r.leaf,r.cookie,SPLASH)));
        negative("capture with another user",r->r.frame=pair(r.originalRoot,task(3846,973,0,1230,1010367,r.leaf,r.cookie,SPLASH)));
        negative("capture in another parent",r->r.frame=pair(r.originalRoot,task(3846,973,10,1229,1010367,r.leaf,r.cookie,SPLASH)));
        negative("capture with foreign package component",r->r.frame=pair(r.originalRoot,task(3846,973,10,1230,1010367,r.leaf,r.cookie,"foreign/.Activity")));
        negative("capture with multiple leaves",r->r.frame=new EarlyLaunchCookieCustody.Frame(r.frame.roots,Arrays.asList(r.frame.leaves.get(0),r.current)));
        negative("capture after original deadline",r->r.now=8000);
        negative("capture deadline cannot be extended",r->{r.now=8000;r.deadline=999999;});
        negative("capture at shortened deadline",r->r.deadline=1000);
        negative("capture blocks past original interval",r->r.duringRead=x->x.now=2500);
        negative("capture read exception creates no custody",r->r.throwRead=true);
        negative("same UID new task binder is never adopted",r->r.current=task(3846,973,10,1230,1010367,new Object(),null,HOME));
        negative("same UID new task id is never adopted",r->r.current=task(3847,973,10,1230,1010367,r.leaf,null,HOME));
        negative("same token moved to cover display is refused",r->r.current=task(3846,1,10,1230,1010367,r.leaf,null,HOME));
        negative("same token reparenting is refused",r->r.current=task(3846,973,10,7777,1010367,r.leaf,null,HOME));
        test("evidence keeps current cookie absent and records original observation",()->{
            Run r=new Run();r.capture();Map<String,Object> e=r.custody.evidence(r.cookie,r.originalRoot,r.current);
            need(Boolean.TRUE.equals(e.get("captured"))&&Boolean.TRUE.equals(e.get("current_exact_binder_pair_matches")),"bad evidence");
            need(r.current.cookies.isEmpty(),"manufactured current cookie");
        });
        test("capture bridge refuses pre-dispatch or retired state",()->{
            Owner o=new Owner();EarlyLaunchCookieBridge.capture(o.platform,false,true,false);
            EarlyLaunchCookieBridge.capture(o.platform,true,false,false);
            EarlyLaunchCookieBridge.capture(o.platform,true,true,true);
            need(o.r.reads==0,"captured outside active accepted launch");
        });
        test("actual accepted callback captures before later complete global read",()->{
            Owner o=new Owner();o.owner.accepted(0);need(o.r.reads==1&&o.r.matches(),"callback absent");
            need(get(o.owner,"leaf")==null,"read-only callback claimed leaf");
        });
        test("actual admission accepts real historical cookie on same Binder pair",()->{
            Owner o=new Owner();o.r.capture();o.validate(o.r.current,o.snapshot);
            Map<?,?> e=(Map<?,?>)get(o.owner,"lastLeafValidation");
            need(Boolean.FALSE.equals(e.get("launch_cookie_present")),"current cookie forged");
            need(Boolean.TRUE.equals(e.get("valid")),"actual checks failed");
            need(e.get("early_launch_cookie_custody") instanceof Map,"custody evidence missing");
            need(get(o.owner,"leaf")==null,"requireLeaf itself claimed leaf");
        });
        test("actual admission still requires observed cookie",()->{
            Owner o=new Owner();refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(o.r.current,o.snapshot));
        });
        test("actual admission rejects same UID with a new Binder",()->{
            Owner o=new Owner();o.r.capture();
            refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(task(3846,973,10,1230,1010367,new Object(),null,HOME),o.snapshot));
        });
        test("actual admission rejects same Binder with different UID",()->{
            Owner o=new Owner();o.r.capture();
            refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(task(3846,973,10,1230,1010001,o.r.leaf,null,HOME),o.snapshot));
        });
        test("actual prelaunch task-id exclusion is preserved",()->{
            Owner o=new Owner();o.r.capture();set(o.owner,"beforeIds",new HashSet<Integer>(Collections.singleton(3846)));
            refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(o.r.current,o.snapshot));
        });
        test("actual global snapshot match remains mandatory",()->{
            Owner o=new Owner();o.r.capture();
            ProfileTaskPolicy.Snapshot missing=new ProfileTaskPolicy.Snapshot(Collections.singletonList(new ProfileTaskPolicy.Root(1230,973,10,1,true,HOME,HOME,new int[]{9999},new int[]{10},new String[]{HOME},new int[][]{new int[]{0,0,1224,2992}})));
            refusal("PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT",()->o.validate(o.r.current,missing));
        });
        test("actual dispatch marker remains mandatory",()->{
            Owner o=new Owner();o.r.capture();set(o.owner,"dispatchMarked",false);
            refusal("PROFILE_NEW_LEAF_NOT_PROVEN",()->o.validate(o.r.current,o.snapshot));
        });
        test("actual retained token mismatch remains mandatory",()->{
            Owner o=new Owner();o.r.capture();set(o.owner,"leaf",task(3846,973,10,1230,1010367,new Object(),null,HOME));
            refusal("PROFILE_LEAF_TOKEN_CHANGED",()->o.validate(o.r.current,o.snapshot));
        });
        test("actual current-cookie legacy path is unchanged",()->{
            Owner o=new Owner();o.validate(task(3846,973,10,1230,1010367,o.r.leaf,o.r.cookie,HOME),o.snapshot);
        });
        test("early observation precedes original expensive snapshot without claiming success",()->{
            Owner o=new Owner();set(o.owner,"startAccepted",true);
            Method m=ProfileOwnedTask.class.getDeclaredMethod("observeTreeSample",boolean.class,ProfilePermissionTransient.ReadChanged.class);
            m.setAccessible(true);
            try{m.invoke(o.owner,false,null);throw new AssertionError("fixture unexpectedly supplied packages");}
            catch(InvocationTargetException expected){need(expected.getCause() instanceof NullPointerException,"wrong fixture failure");}
            need(o.r.reads==1&&o.r.matches(),"early observation hook did not run");
            need(get(o.owner,"leaf")==null,"failed original read claimed success");
        });
        System.out.println("RESULT checks="+checks+" passed=true");
    }
}
