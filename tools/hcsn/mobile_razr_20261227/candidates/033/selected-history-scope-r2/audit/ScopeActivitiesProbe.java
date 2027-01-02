package org.trillionnium.hepta.background;
import java.nio.file.*;import java.nio.charset.StandardCharsets;import java.util.*;import java.lang.reflect.*;import java.util.function.LongSupplier;
public final class ScopeContextWithActivities {
 static final String PKG="com.motorola.cn.calculator",CMP=PKG+"/"+PKG+".Calculator";
 static String quote(String s){if(s==null)return"null";return"\""+s.replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n").replace("\r","\\r").replace("\t","\\t")+"\"";}
 static String trace(Throwable t){StringBuilder b=new StringBuilder();for(StackTraceElement x:t.getStackTrace())if(x.getClassName().startsWith("org.trillionnium.hepta."))b.append(x).append(';');return b.toString();}
 interface Op{Object run()throws Exception;}
 static void run(String fixture,String name,Op op){try{Object v=op.run();System.out.println("{\"fixture\":"+quote(fixture)+",\"case\":"+quote(name)+",\"passed\":true,\"value\":"+quote(String.valueOf(v))+"}");}
 catch(Throwable x){Throwable t=x instanceof InvocationTargetException?x.getCause():x;System.out.println("{\"fixture\":"+quote(fixture)+",\"case\":"+quote(name)+",\"passed\":false,\"error\":"+quote(t.toString())+",\"trace\":"+quote(trace(t))+"}");}}
 static ExplicitProfileTarget target(String filename)throws Exception{
  String wire=new String(Files.readAllBytes(Paths.get(filename)),StandardCharsets.UTF_8).trim();
  return ExplicitProfileTarget.fromWire(wire);
 }
 static ProfileTaskPolicy.Snapshot snapshot(int parent,int display,int user,String name)throws Exception {
  return new ProfileTaskPolicy.Snapshot(Collections.singletonList(new ProfileTaskPolicy.Root(parent,display,0,1,true,CMP,CMP,
   new int[]{3875},new int[]{user},new String[]{name},new int[][]{{0,0,1080,2400}})));
 }
 static PublicDormantRecentRead discovery(String raw,ProfileInstallation target,ProfileTaskPolicy.Snapshot live,LongSupplier clock)throws Exception{
  Constructor<PublicDormantRecentRead> c=PublicDormantRecentRead.class.getDeclaredConstructor(String.class,ProfileInstallation.class,ProfileTaskPolicy.Snapshot.class,
   BackgroundOwnedSingleTask.Task.class,BackgroundOwnedSingleTask.Task.class,ProfilePermissionTransient.Proof.class,int.class,long.class,long.class,LongSupplier.class,
   boolean.class,boolean.class,boolean.class,ProfileTaskPolicy.MonitorRead.Scope.class,SelectedUnassignedRecents.class,boolean.class);
  c.setAccessible(true);return c.newInstance(raw,target,live,null,null,null,-1,1000L,2400L,clock,true,false,false,null,null,true);
 }
 static PublicOwnGroupPhysicalFence.OwnedPair owned(ExplicitProfileTarget target,ProfileTaskPolicy.Snapshot live)throws Exception {
  Object cookie=new Object();
  BackgroundOwnedSingleTask.Task root=new BackgroundOwnedSingleTask.Task(1345,1059,0,-1,0,target.fullUid,1,
   new Object(),Collections.singletonList(cookie),null,CMP,CMP,null,null,true,true);
  BackgroundOwnedSingleTask.Task leaf=new BackgroundOwnedSingleTask.Task(3875,1059,10,1345,target.fullUid,target.fullUid,1,
   new Object(),Collections.singletonList(cookie),CMP,CMP,CMP,CMP,null,true,true);
  return PublicOwnGroupPhysicalFence.ownedPair(target,live,root,leaf,1059,null,1100L);
 }
 static boolean history(PublicOwnGroupPhysicalFence.RecentRecord row)throws Exception{Field f=row.getClass().getDeclaredField("historyCandidate");f.setAccessible(true);return f.getBoolean(row);}
 public static void main(String[] args)throws Exception {
  final ExplicitProfileTarget target=target(args[0]);
  if(!target.sha256.equals("7e4186c71abbee9c0dbdb373c4a4196148cebecd1aa66eb423d476078b8337cd"))throw new AssertionError("target pin");
  for(int n=1;n<args.length;n+=2) {
   final String filename=args[n],raw=new String(Files.readAllBytes(Paths.get(filename)),StandardCharsets.UTF_8);
   final String activities=new String(Files.readAllBytes(Paths.get(args[n+1])),StandardCharsets.UTF_8);
   final ProfileTaskPolicy.Snapshot live=snapshot(1345,1059,10,CMP).withPhysicalActivityReader(until->{if(until>2400L)throw new AssertionError("deadline extended");return activities;});
   run(filename,"unscoped_detect",()->SelectedUnassignedRecents.detect(raw,target,live));
   run(filename,"scope_entry",()->PublicDormantRecentRead.physicalScopeSelectedIfPresent(raw,target,live,1000L,2400L,()->1100L,null));
   run(filename,"existing_typed_scope_parser",()->{
    try(PublicDormantRecentRead read=discovery(raw,target,live,()->1100L);
        ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
      PublicOwnGroupPhysicalFence.RecentCensus census=PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,read);
      if(!census.allIds.contains(3875)||history(census.records.get(3875)))throw new AssertionError("active leaf lost or history");
      return "active leaf retained; no owner/action grant";
    }});
   run(filename,"existing_owned_pair_parser",()->{
    PublicOwnGroupPhysicalFence.OwnedPair pair=owned(target,live);
    try(ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
      PublicOwnGroupPhysicalFence.RecentCensus census=PublicOwnGroupPhysicalFence.inspectOwnedRecents(raw,parsed,pair);
      if(!census.allIds.contains(3875)||history(census.records.get(3875)))throw new AssertionError("owned leaf lost or history");
      return "simulated Binder fixture only; no phone authority";
    }});
  }
 }
}
