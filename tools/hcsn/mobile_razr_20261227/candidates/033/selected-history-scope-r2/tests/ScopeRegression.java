package org.trillionnium.hepta.background;
import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.lang.reflect.*;import java.util.*;import java.util.concurrent.atomic.*;import java.util.function.*;import java.io.*;
public final class ScopeDiscoveryRegression {
 static int checks,refusals;static final List<String> events=new ArrayList<>();
 interface Work{void run()throws Exception;}
 static void need(boolean ok,String code){if(!ok)throw new AssertionError(code);}
 static void check(String name,Work work)throws Exception{work.run();checks++;events.add(name+":PASS");}
 static void refuse(String name,String code,Work work)throws Exception {
  try{work.run();throw new AssertionError(name+": accepted");}
  catch(AssertionError e){throw e;}
  catch(Exception e){need(e.getMessage()!=null&&e.getMessage().contains(code),name+": unexpected "+e);checks++;refusals++;events.add(name+":REFUSED:"+e.getMessage());}
 }
 static Object helper(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,long began,long deadline,LongSupplier clock,
      ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
  Method m=PublicDormantRecentRead.class.getDeclaredMethod("detectSelectedForScope",String.class,ProfileInstallation.class,ProfileTaskPolicy.Snapshot.class,
   long.class,long.class,LongSupplier.class,ProfileTaskPolicy.MonitorRead.Scope.class);m.setAccessible(true);
  try{return m.invoke(null,raw,target,live,began,deadline,clock,monitor);}
  catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)throw(Exception)t;if(t instanceof Error)throw(Error)t;throw e;}
 }
 static Object helper(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live)throws Exception{return helper(raw,target,live,1000L,2400L,()->1100L,null);}
 static ExplicitProfileTarget otherUid(ExplicitProfileTarget t){return new ExplicitProfileTarget(t.profile,t.fullUid+1,t.packageName,t.component,t.versionCode,t.apkHashes,t.signerSha256);}
 static ProfileTaskPolicy.Snapshot live(int root,int display,int user,String name)throws Exception{return ScopeContextProbe.snapshot(root,display,user,name);}
 static ProfileTaskPolicy.Snapshot live()throws Exception{return live(1345,1059,10,ScopeContextProbe.CMP);}
 static ProfileTaskPolicy.MonitorRead.Scope scope(ProfileInstallation target,AtomicLong clock,AtomicLong request)throws Exception{
  return ProfileTaskPolicy.MonitorRead.continuousGeneral(1000L,1000L,5000L,2400L,true).claimScope(target,
   "a267aa8b-6379-4a5f-a24a-a63fdb6e71cd",10481,clock::get,request::get,()->false);
 }
 public static void main(String[]args)throws Exception{
  final ExplicitProfileTarget target=ScopeContextProbe.target(args[0]);
  for(int n=1;n<args.length;n+=2){
   final String raw=new String(Files.readAllBytes(Paths.get(args[n])),StandardCharsets.UTF_8),
       activities=new String(Files.readAllBytes(Paths.get(args[n+1])),StandardCharsets.UTF_8);
   final ProfileTaskPolicy.Snapshot current=live();final Set<Integer> ids=new HashSet<>(current.allIds);
   final String label="raw"+((n+1)/2);
   check(label+" same-read selected discovery",()->{
    need(helper(raw,target,current)==null,"unexpected selected unassigned history");
    need(current.allIds.equals(ids)&&current.leaves.get(3875).parent==1345,"live Snapshot changed");
   });
   final AtomicInteger retainedCalls=new AtomicInteger(),activityCalls=new AtomicInteger();
   ProfileTaskPolicy.Snapshot input=current.withPhysicalActivityReader(until->{
     need(until<=2400L&&until>1100L,"activity deadline changed");activityCalls.incrementAndGet();return activities;
   }).withRetainedReader((original,bound,began,until,clock,parser)->{
     need(bound.same(target)&&began==1000L&&until==2400L&&clock.getAsLong()==1100L,"retained context changed");
     need(original.rawSha256.equals(ProfileIdentity.sha(raw))&&parser instanceof PublicRetiredForeignObservation.CurrentParser,"retained raw scope");
     need(((PublicRetiredForeignObservation.CurrentParser)parser).originalRecents(original)==raw,"not same captured bytes");
     retainedCalls.incrementAndGet();throw new IOException("HOST_RETAINED_INPUT_UNAVAILABLE");
   });
   refuse(label+" original full finish requires retained input","HOST_RETAINED_INPUT_UNAVAILABLE",()->
      PublicDormantRecentRead.physicalScopeSelectedIfPresent(raw,target,input,1000L,2400L,()->1100L,null));
   check(label+" original finish readers consumed exact context",()->need(activityCalls.get()==1&&retainedCalls.get()==1,"read count"));
  }
  final String raw=new String(Files.readAllBytes(Paths.get(args[1])),StandardCharsets.UTF_8);
  final ProfileTaskPolicy.Snapshot current=live();
  refuse("target UID changed","PHYSICAL_HISTORY_CANDIDATE_IDENTITY",()->helper(raw,otherUid(target),current));
  refuse("live child user changed","DORMANT_RECENT_SCOPE_LIVE_JOIN",()->helper(raw,target,live(1345,1059,11,ScopeContextProbe.CMP)));
  refuse("live display changed","DORMANT_RECENT_SCOPE_LIVE_JOIN",()->helper(raw,target,live(1345,1060,10,ScopeContextProbe.CMP)));
  refuse("live root changed","DORMANT_RECENT_SCOPE_LIVE_JOIN",()->helper(raw,target,live(1346,1059,10,ScopeContextProbe.CMP)));
  refuse("live component changed","DORMANT_RECENT_SCOPE_LIVE_JOIN",()->helper(raw,target,live(1345,1059,10,ScopeContextProbe.PKG+"/"+ScopeContextProbe.PKG+".Other")));
  refuse("live leaf absent","DORMANT_RECENT_FULL_CURRENT_IDENTITY",()->helper(raw,target,new ProfileTaskPolicy.Snapshot(Collections.singletonList(new ProfileTaskPolicy.Root(1345,1059,0,1,true,ScopeContextProbe.CMP,ScopeContextProbe.CMP,new int[]{3876},new int[]{10},new String[]{ScopeContextProbe.CMP},new int[][]{{0,0,1080,2400}})))));
  refuse("original request deadline reached","DORMANT_RECENT_READ_STALE",()->helper(raw,target,current,1000L,2400L,()->2400L,null));
  refuse("original 1500ms boundary reached","DORMANT_RECENT_READ_STALE",()->helper(raw,target,current,1000L,5000L,()->2500L,null));
  refuse("clock moved backwards","DORMANT_RECENT_READ_STALE",()->helper(raw,target,current,1000L,2400L,()->999L,null));
  refuse("missing raw input","DORMANT_RECENT_READ_SCOPE",()->helper(null,target,current));
  refuse("clock failure propagated","HOST_CLOCK_UNAVAILABLE",()->helper(raw,target,current,1000L,2400L,()->{throw new IllegalStateException("HOST_CLOCK_UNAVAILABLE");},null));
  final AtomicLong now=new AtomicLong(1100L),request=new AtomicLong(2400L);
  try(ProfileTaskPolicy.MonitorRead.Scope bound=scope(target,now,request)){
   check("original continuous monitor context",()->need(helper(raw,target,current,1000L,2400L,now::get,bound)==null,"monitor discovery"));
   refuse("child deadline exceeds original monitor","PROFILE_MONITOR_CHILD_READ_REBOUND_OR_STALE",()->helper(raw,target,current,1000L,2500L,now::get,bound));
   request.set(1050L);
   refuse("monitor request shrank below current time","PROFILE_MONITOR_READ_DEADLINE",()->helper(raw,target,current,1000L,2400L,now::get,bound));
  }
  request.set(2400L);
  try(ProfileTaskPolicy.MonitorRead.Scope wrong=scope(otherUid(target),now,request)){
   refuse("monitor target binding changed","PROFILE_MONITOR_SCOPE_OWNER_CHANGED",()->helper(raw,target,current,1000L,2400L,now::get,wrong));
  }
  ProfileTaskPolicy.MonitorRead.Scope retired=scope(target,now,request);retired.close();
  refuse("monitor scope closed","PROFILE_MONITOR_SCOPE_RETIRED_OR_THREAD",()->helper(raw,target,current,1000L,2400L,now::get,retired));
  check("original single owned tree remains eligible",()->current.requireOnlyOwned(target,1059,1345,3875));
  final String physical=raw.replace("lastDisplayId=1059","lastDisplayId=0");
  need(!physical.equals(raw),"expected unique owned display row");
  final ProfileTaskPolicy.Snapshot onPhysical=live(1345,0,10,ScopeContextProbe.CMP);
  refuse("physical target cannot become owned background task","PROFILE_",()->{
   helper(physical,target,onPhysical);onPhysical.requireOnlyOwned(target,1059,1345,3875);
  });
  final ProfileTarget legacy=new ProfileTarget(target.profile,target.fullUid,"ctrip.android.view",
      "ctrip.android.view/ctrip.android.view.MainActivity",target.versionCode,target.apkHashes,target.signerSha256);
  check("legacy General discovery unchanged",()->need(helper(raw,legacy,current)==SelectedUnassignedRecents.detect(raw,legacy,current),"legacy difference"));
  final ProfileTaskPolicy.Snapshot broken=current.withPhysicalActivityReader(until->{throw new IOException("HOST_ACTIVITY_UNAVAILABLE");});
  refuse("original Activity reader failure propagated","HOST_ACTIVITY_UNAVAILABLE",()->
      PublicDormantRecentRead.physicalScopeSelectedIfPresent(raw,target,broken,1000L,2400L,()->1100L,null));
  System.out.println("{\"checks\":"+checks+",\"expected_refusals\":"+refusals+",\"complete_phone_or_retained_reader_qualification\":false,\"phone_operations\":0,\"events\":[");
  for(int i=0;i<events.size();i++)System.out.println((i==0?"":",")+ScopeContextProbe.quote(events.get(i)));
  System.out.println("]}");
 }
}
