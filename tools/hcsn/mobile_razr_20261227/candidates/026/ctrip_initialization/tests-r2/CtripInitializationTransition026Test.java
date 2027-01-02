package org.trillionnium.hepta.background;
import java.lang.reflect.*;import java.nio.file.*;import java.util.*;import java.nio.charset.StandardCharsets;import sun.misc.Unsafe;
/** Production owner/transient classes, synthetic in-process snapshots.
 * No Android framework, phone input, or business success is claimed. */
public final class CtripInitializationTransition026Test {
 static final String HOME="ctrip.android.view/ctrip.android.publicproduct.home.view.CtripHomeActivity",PERM=ProfilePermissionTransient.COMPONENT;
 static final String SHA="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";
 static final String GEN="00000000-0000-4000-8000-000000000026",REQ="00000000-0000-4000-8000-000000000027";
 static final int ROOT=701,LEAF=702,DISPLAY=73,UID=1012222,PERMISSION_UID=1010335;
 static final Unsafe U;static final List<Map<String,Object>> results=new ArrayList<>();
 static {try{Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);U=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 interface Check{void run()throws Exception;}interface Change{void apply(Fixture f)throws Exception;}
 static void need(boolean b,String s){if(!b)throw new AssertionError(s);}
 static Field field(Class<?> c,String n)throws Exception{for(Class<?> k=c;k!=null;k=k.getSuperclass())try{Field f=k.getDeclaredField(n);f.setAccessible(true);return f;}catch(NoSuchFieldException e){}throw new NoSuchFieldException(n);}
 static void set(Object o,String n,Object v)throws Exception{field(o.getClass(),n).set(o,v);}
 static Object get(Object o,String n)throws Exception{return field(o.getClass(),n).get(o);}
 static <T>T blank(Class<T> c)throws Exception{return c.cast(U.allocateInstance(c));}
 static BackgroundOwnedSingleTask.Task copy(BackgroundOwnedSingleTask.Task old)throws Exception{
  BackgroundOwnedSingleTask.Task n=blank(BackgroundOwnedSingleTask.Task.class);
  for(Field f:BackgroundOwnedSingleTask.Task.class.getDeclaredFields())if(!Modifier.isStatic(f.getModifiers())){f.setAccessible(true);f.set(n,f.get(old));}return n;
 }
 static void test(String name,Check c)throws Exception{c.run();Map<String,Object> r=new LinkedHashMap<>();r.put("name",name);r.put("pass",true);results.add(r);System.out.println("PASS "+name);}
 static Exception refusal(Check c,String code)throws Exception{
  try{c.run();throw new AssertionError("expected refusal "+code);}catch(Exception e){
   need(e instanceof ProfileTaskPolicy.Refusal,"unexpected exception class "+e);
   need(code==null?e.getMessage()!=null&&e.getMessage().startsWith("PROFILE_"):code.equals(e.getMessage()),"wrong refusal "+e);return e;
  }
 }

 static final class Fixture{
  long now=1000,deadline=4000,platformDeadline=4000;int snapshots,roots,children,permissions,pauses,guards,rechecks,histories,effects;
  final Object rootToken=new Object(),leafToken=new Object();Object rootCookie,launchCookie;
  final ProfileTarget target;ProfileInstallation actual;ProfileOwnedTask owner;BrokerProtocol.Config config;BrokerProtocol.Request request;
  BackgroundOwnedSingleTask.Task retainedRoot,beforeRoot,beforeLeaf,afterRoot,afterLeaf;
  ProfilePermissionTransient.ReadChanged typed;Map<String,Object> mismatch=Collections.emptyMap();
  Change onPermission,onPause,onFresh;Exception firstError,freshError,historyError,guardError;
  boolean foreignFresh,missingFresh,emptyFresh,missingFirstGlobal,nullPermissionProof;
  Fixture()throws Exception{
   target=new ProfileTarget(new ProfileIdentity(10,10,0,ProfileIdentity.MANAGED),UID,"ctrip.android.view",HOME,1,Collections.singletonMap("base",SHA),Collections.singleton(SHA));actual=target;
   ProfileOwnedTask.Platform platform=(ProfileOwnedTask.Platform)Proxy.newProxyInstance(getClass().getClassLoader(),new Class<?>[]{ProfileOwnedTask.Platform.class},(p,m,a)->{
    switch(m.getName()){
     case "newCookie":return new Object();
     case "guard":guards++;if(guardError!=null)throw guardError;return null;
     case "recheck":rechecks++;return actual;
     case "resolvedLaunchActivity":return null;
     case "now":return now;
     case "publicHistoryDeadline":return platformDeadline;
     case "snapshot":snapshots++;if(snapshots>1){if(onFresh!=null)onFresh.apply(this);if(freshError!=null)throw freshError;}return snapshot(snapshots>1);
     case "roots":roots++;return snapshots==1?Collections.singletonList(beforeRoot):Collections.singletonList(afterRoot);
     case "children":children++;need(a[0]==rootToken,"not original root Binder");return snapshots>1&&emptyFresh?Collections.emptyList():Collections.singletonList(snapshots==1?beforeLeaf:afterLeaf);
     case "permissionTransient":
      permissions++;if(firstError!=null)throw firstError;if(nullPermissionProof)return null;
      need(a[0]==beforeRoot&&a[1]==beforeLeaf,"typed mismatch did not use exact original pair");
      mismatch=ProfilePermissionTransient.readMismatch("after_activity_dump",now,1,1,beforeRoot,beforeLeaf,afterRoot,afterLeaf);
      try{ProfilePermissionTransient.requireCookieExitRead(target,beforeRoot,beforeLeaf,afterRoot,afterLeaf);throw new AssertionError("no typed changed signal");}
      catch(ProfilePermissionTransient.ReadChanged changed){typed=changed;if(onPermission!=null)onPermission.apply(this);throw changed;}
     case "permissionReadMismatchEvidence":return mismatch;
     case "pause":pauses++;now+=20;if(onPause!=null)onPause.apply(this);return null;
     case "publicRecentsDump":return new String("ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\nmRecentsUid=10099\nmRecentsComponent=fixture.home/.Launcher\nmFreezeTaskListReordering=false\nmFreezeTaskListReorderingPendingTimeout=false\n  Recent tasks:\n  * Recent #0: Task{fixture #702 type=standard}\n    userId=10 effectiveUid=1012222\n    taskId=702 rootTaskId=701\n    Activities=[ActivityRecord{fixture u10 ctrip.android.view/ctrip.android.publicproduct.home.view.CtripHomeActivity t702}]\n  Visible recent tasks (most recent first):\n");
     default:effects++;throw new AssertionError("unexpected platform effect/call "+m.getName());
    }
   });

   ProfileOwnedTask.PublicRecentHistory history=new ProfileOwnedTask.PublicRecentHistory(){
    public void observe(String raw,ProfileInstallation selected,BackgroundOwnedSingleTask.Task r,BackgroundOwnedSingleTask.Task l,int display,long elapsed)throws Exception{
     histories++;if(historyError!=null)throw historyError;
     need(selected==target&&r==(snapshots==1?beforeRoot:afterRoot)&&l==(snapshots==1?beforeLeaf:afterLeaf)&&display==DISPLAY,"fresh history not exact new pair");
     need(ProfileTaskPolicy.Recents.parse(raw).ids.equals(Collections.singleton(LEAF)),"fresh original recents parser");
    }
    public Set<Integer>observedIds(){return Collections.singleton(LEAF);}
    public Map<String,Object>evidence(){return Collections.emptyMap();}
   };
   owner=new ProfileOwnedTask(platform,target,GEN,REQ,DISPLAY,history);
   rootCookie=get(owner,"rootCookie");launchCookie=get(owner,"launchCookie");
   retainedRoot=new BackgroundOwnedSingleTask.Task(ROOT,DISPLAY,0,-1,0,-1,0,rootToken,Collections.singletonList(rootCookie),null,null,null,null,null,false,false);
   beforeRoot=new BackgroundOwnedSingleTask.Task(ROOT,DISPLAY,0,-1,0,PERMISSION_UID,2,rootToken,Arrays.asList(rootCookie,launchCookie),null,HOME,PERM,null,null,true,true);
   beforeLeaf=new BackgroundOwnedSingleTask.Task(LEAF,DISPLAY,10,ROOT,UID,PERMISSION_UID,2,leafToken,Collections.singletonList(launchCookie),HOME,HOME,PERM,HOME,null,true,true);
   afterRoot=new BackgroundOwnedSingleTask.Task(ROOT,DISPLAY,0,-1,0,UID,1,rootToken,Collections.singletonList(rootCookie),null,HOME,HOME,null,null,true,true);
   afterLeaf=new BackgroundOwnedSingleTask.Task(LEAF,DISPLAY,10,ROOT,UID,UID,1,leafToken,Collections.emptyList(),HOME,HOME,HOME,HOME,null,true,true);
   set(owner,"root",retainedRoot);set(owner,"prepared",true);set(owner,"dispatchMarked",true);set(owner,"startAccepted",true);
   config=blank(BrokerProtocol.Config.class);
   set(config,"generalAppLease",true);set(config,"generation",GEN);set(config,"profileTarget",target);set(config,"expiresElapsedMs",5000L);
   PublicOwnGroupPolicy.Scope scope=blank(PublicOwnGroupPolicy.Scope.class);set(scope,"sha256",SHA);set(scope,"createdElapsedMs",500L);set(scope,"expiresElapsedMs",5000L);
   set(config,"publicOwnGroupScope",scope);
   request=blank(BrokerProtocol.Request.class);set(request,"requestId",REQ);set(request,"generation",GEN);set(request,"operation","prepare");
   set(request,"packageName",target.packageName);set(request,"profileTargetSha256",target.sha256);set(request,"displayScopeSha256",SHA);set(request,"deadline",deadline);
   set(request,"generalPermission",blank(field(BrokerProtocol.Request.class,"generalPermission").getType()));
  }
  ProfileTaskPolicy.Snapshot snapshot(boolean fresh)throws Exception{
   boolean missing=fresh?missingFresh:missingFirstGlobal;
   List<ProfileTaskPolicy.Root> list=new ArrayList<>();
   BackgroundOwnedSingleTask.Task observed=fresh?afterRoot:beforeRoot;
   list.add(new ProfileTaskPolicy.Root(ROOT,DISPLAY,0,observed.activities,observed.visible,observed.base,observed.top,
    missing?new int[0]:new int[]{LEAF},missing?new int[0]:new int[]{10},missing?new String[0]:new String[]{HOME},
    missing?new int[0][0]:new int[][]{{0,0,700,1200}}));
   if(fresh&&foreignFresh)list.add(new ProfileTaskPolicy.Root(703,DISPLAY,10,1,true,HOME,HOME,new int[]{704},new int[]{10},new String[]{HOME},new int[][]{{0,0,700,1200}}));
   return new ProfileTaskPolicy.Snapshot(list);
  }
  String call()throws Exception{
   try{return (String)ProfileOwnedTask.class.getMethod("initializationLaunchState",long.class,BrokerProtocol.Config.class,BrokerProtocol.Request.class).invoke(owner,deadline,config,request);}
   catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw new AssertionError(t);}
  }
  void bounded(){need(snapshots<=2&&pauses<=1&&effects==0,"extra read/pause or effect");}
  @SuppressWarnings("unchecked")Map<String,Object> diagnostic()throws Exception{return (Map<String,Object>)get(owner,"initializationLaunchPermissionReadDiagnostics");}
 }
 static void deny(String name,Change change,String code)throws Exception{
  test(name,()->{Fixture f=new Fixture();change.apply(f);refusal(()->f.call(),code);f.bounded();});
 }
 static void shape(String name,Change change)throws Exception{deny(name,change,null);}
 static void after(String name,Change change,String code)throws Exception{
  deny(name,f->{f.onPause=change;},code);
 }

 public static void main(String[]args)throws Exception{
  if(args.length==2&&"baseline".equals(args[0])){
   test("actual025_first_permission_exit_reproduces_original_refusal",()->{Fixture f=new Fixture();
    refusal(()->f.owner.initializationState(f.deadline),"PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
    need(f.snapshots==1&&f.permissions==1&&f.pauses==0&&get(f.owner,"leaf")==null,"baseline failure changed");f.bounded();});
   finish("ACTUAL025_BASELINE",args[1]);return;
  }
  test("original_owner_exact_cookie_exit_one_full_replacement",()->{
   Fixture f=new Fixture();need("APP_READY".equals(f.call()),"no ready result");
   need(f.snapshots==2&&f.roots==2&&f.children==2&&f.permissions==1&&f.pauses==1&&f.histories==1,"complete read counts");
   need(f.guards>=4&&f.rechecks>=4,"fresh active/installation guards");
   need(get(f.owner,"leaf")==f.beforeLeaf&&get(f.owner,"root")==f.retainedRoot,"live capability was replaced");
   need(Boolean.TRUE.equals(get(f.owner,"initializationRecentResampleUsed")),"shared once budget not consumed");
   need(Boolean.FALSE.equals(get(f.owner,"generalLaunchPermissionRead")),"read marker escaped");
   Map<String,Object>d=f.diagnostic();need("REPLACEMENT_COMPLETE".equals(d.get("stage"))&&Boolean.TRUE.equals(d.get("replacement_complete")),"missing complete diagnostic");
   for(String k:Arrays.asList("deadline_extended","discarded_sample_accepted","permissions_changed_proven","input_replayed","allows_input_or_cleanup","serialized_evidence_is_authority"))
    need(Boolean.FALSE.equals(d.get(k)),"diagnostic authority "+k);
   need(((Number)d.get("original_deadline_elapsed_ms")).longValue()==f.deadline,"changed deadline");
   need(f.owner.firstPermissionReadMismatch().equals(f.mismatch),"first real mismatch lost");
   need(!f.owner.cleanupKnown(),"read supplied cleanup");f.bounded();
  });
  test("candidate_legacy_initialization_unchanged",()->{Fixture f=new Fixture();
   refusal(()->f.owner.initializationState(f.deadline),"PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
   need(f.snapshots==1&&f.pauses==0&&f.diagnostic()==null,"legacy retry widened");f.bounded();});
  test("non_general_initialization_unchanged",()->{Fixture f=new Fixture();set(f.config,"generalAppLease",false);
   refusal(()->f.call(),"PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");need(f.snapshots==1&&f.pauses==0&&f.diagnostic()==null,"non-General widened");f.bounded();});
  test("already_retained_pair_uses_unchanged_sampler",()->{Fixture f=new Fixture();set(f.owner,"leaf",f.beforeLeaf);
   need("APP_READY".equals(f.call())&&f.snapshots==2&&f.diagnostic()==null,"retained path changed");
   need(!((Boolean)get(f.owner,"initializationRecentResampleUsed")),"new once bit used outside new path");f.bounded();});
  test("changed_signal_private_final_not_text_authority",()->{
   need(Modifier.isFinal(ProfilePermissionTransient.ReadChanged.class.getModifiers()),"changed type not final");
   for(Constructor<?> c:ProfilePermissionTransient.ReadChanged.class.getDeclaredConstructors())
    need(Modifier.isPrivate(c.getModifiers())||c.isSynthetic()&&!Modifier.isPublic(c.getModifiers()),"public changed constructor");
   Fixture f=new Fixture();Exception exact=new ProfileTaskPolicy.Refusal("PROFILE_PERMISSION_ROOT_CHANGED_DURING_READ");f.firstError=exact;
   need(refusal(()->f.call(),exact.getMessage())==exact,"message-only error replaced");
   need(f.snapshots==1&&f.pauses==0&&f.diagnostic()==null,"message granted replacement");f.bounded();
  });
  deny("null_config",f->f.config=null,"PROFILE_INITIALIZATION_LAUNCH_CONFIG_REQUIRED");
  for(String n:Arrays.asList("prepared","dispatchMarked","startAccepted"))
   deny("owner_"+n+"_false",f->set(f.owner,n,false),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  for(String n:Arrays.asList("retiring","identityUnknown","leafRemoveAttempted","leafRemoved","rootDeleteAttempted","rootRemoved"))
   deny("owner_"+n+"_true",f->set(f.owner,n,true),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("null_request",f->f.request=null,"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("null_scope",f->set(f.config,"publicOwnGroupScope",null),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("null_history",f->set(f.owner,"publicHistory",null),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("physical_display",f->set(f.owner,"display",0),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("null_permission_context",f->set(f.request,"generalPermission",null),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  for(String n:Arrays.asList("requestId","generation","operation","packageName","profileTargetSha256","displayScopeSha256"))
   deny("request_"+n+"_changed",f->set(f.request,n,"different"),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("config_generation_changed",f->set(f.config,"generation","different"),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");
  deny("config_target_missing",f->set(f.config,"profileTarget",null),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");

  deny("original_request_deadline_cannot_grow",f->f.deadline++,"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("platform_deadline_differs",f->f.platformDeadline++,"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("config_expiry_shorter",f->set(f.config,"expiresElapsedMs",3999L),"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("expired_before_read",f->f.now=f.deadline,"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("clock_before_scope",f->f.now=499,"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("scope_read_reentry",f->set(f.owner,"generalLaunchPermissionRead",true),"PROFILE_INITIALIZATION_LAUNCH_READ_REENTERED");
  deny("fixed_owner_read_deadline_changed",f->set(f.owner,"generalLaunchPermissionDeadline",4001L),"PROFILE_INITIALIZATION_LAUNCH_DEADLINE");
  deny("shared_read_budget_already_used",f->set(f.owner,"initializationRecentResampleUsed",true),"PROFILE_INITIALIZATION_RESAMPLE_EXHAUSTED");
  for(String n:Arrays.asList("id","display","user","parent","uid"))
   shape("after_root_"+n+"_changed",f->set(f.afterRoot,n,((Number)get(f.afterRoot,n)).intValue()+1));
  for(String n:Arrays.asList("id","display","user","parent","uid"))
   shape("after_leaf_"+n+"_changed",f->set(f.afterLeaf,n,((Number)get(f.afterLeaf,n)).intValue()+1));
  shape("after_root_binder_changed",f->set(f.afterRoot,"token",new Object()));
  shape("after_leaf_binder_changed",f->set(f.afterLeaf,"token",new Object()));
  shape("before_root_missing_owned_cookie",f->set(f.beforeRoot,"cookies",Arrays.asList(new Object(),f.launchCookie)));
  shape("before_leaf_wrong_launch_cookie",f->set(f.beforeLeaf,"cookies",Collections.singletonList(new Object())));
  shape("after_root_wrong_cookie",f->set(f.afterRoot,"cookies",Collections.singletonList(new Object())));
  shape("after_root_kept_launch_cookie",f->set(f.afterRoot,"cookies",Arrays.asList(f.rootCookie,f.launchCookie)));
  shape("after_leaf_kept_launch_cookie",f->set(f.afterLeaf,"cookies",Collections.singletonList(f.launchCookie)));
  shape("root_and_leaf_tokens_alias",f->set(f.beforeLeaf,"token",f.rootToken));
  shape("before_global_leaf_missing",f->f.missingFirstGlobal=true);
  shape("before_root_permission_uid_changed",f->set(f.beforeRoot,"topUid",PERMISSION_UID+1));
  shape("before_leaf_permission_uid_changed",f->set(f.beforeLeaf,"topUid",PERMISSION_UID+1));
  shape("after_root_target_uid_changed",f->set(f.afterRoot,"topUid",UID+1));
  shape("after_leaf_target_uid_changed",f->set(f.afterLeaf,"topUid",UID+1));
  for(String n:Arrays.asList("activities","running","visible")){
   shape("after_root_"+n+"_changed",f->set(f.afterRoot,n,n.equals("activities")?Integer.valueOf(2):Boolean.FALSE));
   shape("after_leaf_"+n+"_changed",f->set(f.afterLeaf,n,n.equals("activities")?Integer.valueOf(2):Boolean.FALSE));
  }
  for(String n:Arrays.asList("intentComponent","base","real","orig"))
   shape("after_leaf_"+n+"_changed",f->set(f.afterLeaf,n,"ctrip.android.view/example.Different"));
  shape("after_root_home_changed",f->set(f.afterRoot,"top","ctrip.android.view/example.Different"));
  shape("after_leaf_home_changed",f->set(f.afterLeaf,"top","ctrip.android.view/example.Different"));
  shape("before_root_base_changed",f->set(f.beforeRoot,"base","ctrip.android.view/example.Different"));
  shape("before_leaf_base_changed",f->set(f.beforeLeaf,"base","ctrip.android.view/example.Different"));
  after("fresh_root_binder_changed",f->{f.afterRoot=copy(f.afterRoot);set(f.afterRoot,"token",new Object());},"PROFILE_PERMISSION_ROOT_CHANGED_DURING_READ");
  after("fresh_leaf_binder_changed",f->{f.afterLeaf=copy(f.afterLeaf);set(f.afterLeaf,"token",new Object());},"PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
  after("fresh_global_foreign_root",f->f.foreignFresh=true,"PROFILE_FOREIGN_ROOT_ON_DISPLAY");
  after("fresh_global_missing_leaf",f->f.missingFresh=true,"PROFILE_LEAF_NOT_IN_COMPLETE_GLOBAL_SNAPSHOT");
  after("fresh_children_empty",f->f.emptyFresh=true,"PROFILE_PERMISSION_LEAF_CHANGED_DURING_READ");
  after("retirement_after_rejection",f->set(f.owner,"retiring",true),"PROFILE_GENERAL_LAUNCH_COOKIE_BINDING_CHANGED");
  after("identity_unknown_after_rejection",f->set(f.owner,"identityUnknown",true),"PROFILE_GENERAL_LAUNCH_COOKIE_BINDING_CHANGED");
  after("retained_leaf_replaced",f->set(f.owner,"leaf",f.afterLeaf),"PROFILE_GENERAL_LAUNCH_COOKIE_BINDING_CHANGED");
  after("expired_during_pause",f->f.now=f.deadline,"PROFILE_PERMISSION_READ_DEADLINE");
  after("clock_rollback_during_pause",f->f.now=999,"PROFILE_PERMISSION_READ_DEADLINE");
  deny("only_20ms_remains_no_pause",f->{f.onPermission=x->x.now=x.deadline-20;},"PROFILE_PERMISSION_READ_DEADLINE");
  after("installation_identity_changed",f->f.actual=new ProfileTarget(f.target.profile,UID,"ctrip.android.view",HOME,2,Collections.singletonMap("base",SHA),Collections.singleton(SHA)),"PROFILE_INSTALLATION_IDENTITY_CHANGED");

  test("first_stable_target_read_has_no_retry",()->{Fixture f=new Fixture();f.beforeRoot=f.afterRoot;f.beforeLeaf=copy(f.afterLeaf);
   set(f.beforeLeaf,"cookies",Collections.singletonList(f.launchCookie));
   need("APP_READY".equals(f.call())&&f.snapshots==1&&f.pauses==0&&f.histories==1,"stable first read repeated");
   need(f.diagnostic()==null&&!((Boolean)get(f.owner,"initializationRecentResampleUsed")),"stable read consumed budget");f.bounded();});
  test("unverified_permission_proof_still_refused",()->{Fixture f=new Fixture();f.nullPermissionProof=true;
   refusal(()->f.call(),"PROFILE_PERMISSION_PROOF_UNAVAILABLE");need(f.snapshots==1&&f.pauses==0,"unverified proof retried");f.bounded();});
  test("fresh_original_refusal_no_second_replacement",()->{Fixture f=new Fixture();Exception exact=new ProfileTaskPolicy.Refusal("PROFILE_FIXTURE_FRESH_REFUSED");f.freshError=exact;
   need(refusal(()->f.call(),exact.getMessage())==exact,"fresh error identity changed");need(f.snapshots==2&&f.pauses==1,"fresh failure retried");
   need("REPLACEMENT_REFUSED".equals(f.diagnostic().get("stage"))&&!((Boolean)get(f.owner,"generalLaunchPermissionRead")),"failed read marked complete");f.bounded();});
  test("fresh_history_refusal_no_bypass",()->{Fixture f=new Fixture();Exception exact=new ProfileTaskPolicy.Refusal("PROFILE_FIXTURE_HISTORY_REFUSED");f.historyError=exact;
   need(refusal(()->f.call(),exact.getMessage())==exact,"history error replaced");
   need(f.histories==1&&f.snapshots==2&&f.pauses==1,"history skipped/repeated");f.bounded();});
  test("current_guard_failure_preserved",()->{Fixture f=new Fixture();IllegalArgumentException exact=new IllegalArgumentException("FIXTURE_CURRENT_GUARD_REFUSED");
   f.onPermission=x->x.guardError=exact;
   try{f.call();throw new AssertionError("guard ignored");}catch(IllegalArgumentException e){need(e==exact,"guard error replaced");}
   need(f.snapshots==1&&f.pauses==0&&"REPLACEMENT_REFUSED".equals(f.diagnostic().get("stage")),"guard failure retried");f.bounded();});
  test("new_request_cannot_reissue_original_owner_budget",()->{Fixture f=new Fixture();need("APP_READY".equals(f.call()),"setup failed");
   set(f.request,"requestId","00000000-0000-4000-8000-000000000028");
   refusal(()->f.call(),"PROFILE_INITIALIZATION_LAUNCH_SCOPE");need(f.snapshots==2&&f.pauses==1,"reissued owner read");f.bounded();});
  finish("CANDIDATE",args[0]);
 }
 static void finish(String mode,String output)throws Exception{
  Map<String,Object> r=new LinkedHashMap<>();r.put("schema","hepta.ctrip026.actual-owner-transient-qualification.v1");r.put("pass",true);r.put("mode",mode);
  r.put("passed",results.size());r.put("checks",results);r.put("actual_owner_class_loaded",true);r.put("actual_transient_class_loaded",true);
  r.put("fixture_scope","Synthetic in-process task snapshots, immutable-record fixtures and platform callbacks; original production owner/transient, root/global/recents parsers and methods execute. No Android framework or phone business run.");
  r.put("phone_operations",0);r.put("model_forwards",0);r.put("input_replay",false);r.put("android_device_validation","pending");
  Path jar=Paths.get(ProfileOwnedTask.class.getProtectionDomain().getCodeSource().getLocation().toURI());
  byte[] d=java.security.MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(jar));StringBuilder h=new StringBuilder();for(byte b:d)h.append(String.format("%02x",b&255));
  r.put("actual_jar_sha256",h.toString());r.put("actual_jar_bytes",Files.size(jar));
  Files.write(Paths.get(output),(new org.json.JSONObject(r).toString(2)+"\n").getBytes(StandardCharsets.UTF_8));
  System.out.println("QUALIFICATION "+mode+" "+results.size()+" PASS");
 }
}
