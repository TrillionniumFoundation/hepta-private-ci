package org.trillionnium.hepta.background;
import java.util.*;import java.util.function.LongSupplier;import android.os.SystemClock;
/** HOST route and lexical lifetime checks; not a full device census test. */
public final class CurrentHistoryReadTest extends CurrentHistoryTestBase {
 static class History implements ProfileOwnedTask.PublicRecentHistory{
  final boolean fixed,fail;int observed;BackgroundTaskOrganizer.PublicTaskRead captured;
  final RuntimeException marker=new RuntimeException("HOST_HISTORY_FAILURE");
  History(boolean fixed,boolean fail){this.fixed=fixed;this.fail=fail;}
  public void observe(String raw,ProfileInstallation t,BackgroundOwnedSingleTask.Task r,BackgroundOwnedSingleTask.Task l,int d,long n){throw new AssertionError("legacy observe");}
  public Set<Integer> observedIds(){return Collections.emptySet();}public Map<String,Object> evidence(){return Collections.emptyMap();}
  public void observeCurrentParsed(String raw,ProfileTaskPolicy.Recents.Observation parsed,ProfileInstallation t,BackgroundOwnedSingleTask.Task r,BackgroundOwnedSingleTask.Task l,ProfileTaskPolicy.Snapshot global,ProfilePermissionTransient.Proof permission,int display,long began,long until,LongSupplier clock,boolean init)throws Exception{
   observed++;parsed.claim(raw);captured=prefixOwner(global);
   check(raw.equals(RAW)&&began==1000&&until==9000,"original raw/began/request deadline routed unchanged");
   check((captured!=null)==fixed,"production owner prefix route matches revision");
   if(fixed)check(captured.started==began&&captured.deadline()==2500,"same original interval at history consumer");
   if(fail)throw marker;
  }
 }
 static void route(boolean fixed,boolean fail)throws Exception{
  SystemClock.now=1000;Atm atm=new Atm();long[] bound={9000};ProfileTaskPlatform platform=platform(atm,bound,true);History history=new History(fixed,fail);
  ProfileOwnedTask owner=(ProfileOwnedTask)U.allocateInstance(ProfileOwnedTask.class);
  set(owner,ProfileOwnedTask.class,"platform",platform);set(owner,ProfileOwnedTask.class,"publicHistory",history);set(owner,ProfileOwnedTask.class,"target",ProfilePackages.configured.target);set(owner,ProfileOwnedTask.class,"display",1055);
  try{invoke(owner,ProfileOwnedTask.class,"currentRecentsOnce",new Class<?>[]{BackgroundOwnedSingleTask.Task.class,BackgroundOwnedSingleTask.Task.class,ProfilePermissionTransient.Proof.class,boolean.class,long.class,long.class},null,null,null,false,1000L,9000L);check(!fail,"normal history result returned");}
  catch(RuntimeException e){check(fail&&e==history.marker,"exact history exception preserved");}
  check(history.observed==1&&atm.reads==1&&BoundedFrameworkDump.reads==1,"one census and no replay");
  if(fixed)reject("owner exit closes Binder scope",()->history.captured.locations());
 }
 public static void main(String[] args)throws Exception{
  boolean fixed=args.length==1&&args[0].equals("fixed");route(fixed,false);route(fixed,true);
  if(fixed)CurrentHistoryPrefixCases.run();
  System.out.println("{\"schema\":\"hepta.031.actual-class-history-tests.v1\",\"passed\":true,\"revision\":\""+(fixed?"fixed":"baseline")+"\",\"checks\":"+checks+",\"expected_refusals\":"+refusals+",\"phone_operations\":0,\"scope\":\"actual merged routing/prefix lifecycle/deadline and unchanged schedule; Android/PM fixtures; no device or full foreign-census acceptance\"}");
  for(String n:names)System.out.println("PASS "+n);
 }
}
