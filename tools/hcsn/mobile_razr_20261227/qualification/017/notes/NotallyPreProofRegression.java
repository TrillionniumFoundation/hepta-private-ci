package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.util.*;
import org.json.*;

/** Real helper/budget/settle/readiness classes; Android/RPC costs are fixtures. */
public final class NotallyPreProofRegression {
 static final JSONArray checks=new JSONArray();
 static void check(String n,boolean b)throws Exception{checks.put(new JSONObject().put("name",n).put("pass",b));if(!b)throw new AssertionError(n);}
 interface Action{void run()throws Exception;}
 static Throwable failure(Action a){try{a.run();throw new AssertionError("expected failure");}catch(AssertionError e){throw e;}catch(Throwable e){return e;}}
 static class Probe implements NotallyPreProofStability.Probe{
  String graph="stable",window="same";int closes;boolean failCompare;
  public boolean same(NotallyPreProofStability.Probe p){if(failCompare)throw new IllegalStateException("compare failed");Probe q=(Probe)p;return graph.equals(q.graph)&&window.equals(q.window);}
  public void close(){closes++;}
 }
 static class Port implements NotallyPreProofStability.Port{
  long clock=1000,seen=-1,paused,cost=15;int reads,currents,cancelAt,clockMode;boolean nullRead,failRead,interrupt;final Probe next=new Probe();
  public long now(){return clock;}
  public void requireCurrent(){if(++currents==cancelAt)throw new IllegalStateException("cancelled");}
  public void pause(long ms)throws Exception{paused+=ms;if(interrupt)throw new InterruptedException("stop");clock+=clockMode==1?-ms:ms;}
  public NotallyPreProofStability.Probe read(long d)throws Exception{reads++;seen=d;clock+=clockMode==2?-1000:cost;if(failRead)throw new java.io.IOException("read failed");return nullRead?null:next;}
 }
 static void helperCases()throws Exception{
  Port p=new Port();Probe first=new Probe();NotallyPreProofStability.requireStable(p,first,17000);
  check("stable closes temporary only",p.next.closes==1&&first.closes==0);check("original deadline and bounded pause",p.seen==17000&&p.paused==125&&p.reads==1);
  for(String m:new String[]{"graph","window","compare","cancel1","cancel2","cancel3","clock1","clock2","reserveBefore","reserveAfter","expiredBefore","null","readFailure","interrupt"}){
   final Port q=new Port();final Probe a=new Probe();
   if(m.equals("graph"))q.next.graph="changed";if(m.equals("window"))q.next.window="changed";if(m.equals("compare"))a.failCompare=true;
   if(m.startsWith("cancel"))q.cancelAt=Integer.parseInt(m.substring(6));if(m.startsWith("clock"))q.clockMode=Integer.parseInt(m.substring(5));
   if(m.equals("reserveBefore"))q.clock=16000;if(m.equals("reserveAfter"))q.cost=15000;if(m.equals("expiredBefore"))q.clock=17000;
   if(m.equals("null"))q.nullRead=true;if(m.equals("readFailure"))q.failRead=true;if(m.equals("interrupt"))q.interrupt=true;
   Throwable e=failure(()->NotallyPreProofStability.requireStable(q,a,17000));boolean produced=q.reads>0&&!q.nullRead&&!q.failRead;
   check(m+" rejects and closes returned temporary",a.closes==0&&q.next.closes==(produced?1:0));
   if(m.equals("graph")||m.equals("window"))check(m+" uses original stale exception",e instanceof GeneralAppObservation.StaleFrame);
   if(m.startsWith("reserve")||m.equals("expiredBefore"))check(m+" uses original deadline exception",e.getClass().getName().equals("org.trillionnium.hepta.local.GeneralAppObservation$CaptureReadDeadline"));
  }
 }
 static void eligibilityCases()throws Exception{
  check("new untyped editor eligible",NotallyPreProofStability.eligible(false,false,"GENERAL_APP_CAPTURE",true,true,false,true,1,false,false,false,false,true));
  for(int i=0;i<13;i++)check("out of scope "+i,!NotallyPreProofStability.eligible(i==0,i==1,i==2?"OTHER":"GENERAL_APP_CAPTURE",i!=3,i!=4,i==5,i!=6,i==7?2:1,i==8,i==9,i==10,i==11,i!=12));
  NotallyPreProofStability.beforeFirstOwnershipRead(null,null,0,null,true,false,"GENERAL_APP_CAPTURE");
  NotallyPreProofStability.beforeFirstOwnershipRead(null,null,0,null,false,true,"GENERAL_APP_CAPTURE");
  NotallyPreProofStability.beforeFirstOwnershipRead(null,null,0,null,false,false,"OTHER");check("production non-target paths do not access Run",true);
 }
 static Object allocate(Class<?> c)throws Exception{Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);}
 static void set(Object o,String n,Object v)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);f.set(o,v);}
 static GeneralAppObservation.Graph graph(GeneralAppSession.Run r)throws Exception{
  GeneralAppObservation.Window w=(GeneralAppObservation.Window)allocate(GeneralAppObservation.Window.class);set(w,"id",3677);set(w,"meta","meta");
  GeneralAppObservation.Graph g=(GeneralAppObservation.Graph)allocate(GeneralAppObservation.Graph.class);set(g,"run",r);set(g,"window",w);set(g,"sha256","abc");set(g,"nodes",new LinkedHashMap<String,Object>());return g;
 }
 static NotallyPreProofStability.Probe wrap(GeneralAppObservation.Graph g,boolean own)throws Exception{
  Constructor<?> c=Class.forName("org.trillionnium.hepta.local.NotallyPreProofStability$GraphProbe").getDeclaredConstructor(GeneralAppObservation.Graph.class,boolean.class);c.setAccessible(true);return(NotallyPreProofStability.Probe)c.newInstance(g,own);
 }
 static void graphCases()throws Exception{
  GeneralAppSession.Run r=(GeneralAppSession.Run)allocate(GeneralAppSession.Run.class);GeneralAppObservation.Graph a=graph(r),b=graph(r);NotallyPreProofStability.Probe pa=wrap(a,false),pb=wrap(b,true);
  check("actual GraphProbe and Window.same accept matching origin",pa.same(pb));set(b,"sha256","changed");check("actual hash change rejected",!pa.same(pb));set(b,"sha256","abc");
  set(b.window,"meta","changed");check("actual Window metadata change rejected",!pa.same(pb));set(b.window,"meta","meta");set(b.window,"id",3678);check("actual window identity change rejected",!pa.same(pb));set(b.window,"id",3677);
  set(b,"run",allocate(GeneralAppSession.Run.class));check("actual replaced Run rejected",!pa.same(pb));set(b,"run",r);pa.close();check("borrowed graph remains open",!a.closed);pb.close();check("temporary actual Graph.close executes",b.closed&&!a.closed);check("closed graph rejected",!pa.same(pb));a.close();
 }
 static final long START=743732119L,DEADLINE=743748119L;
 static final String GRAPH="f1d0846115acb7a503adcb0f9f82e8b5118c81c36c5f36e2a363b86e55493685",WINDOW="0baf9e74fab5fa0af985b50250ab05db35a8ed60ca076a95df909fe78deded9d";
 static class Frame implements AutoCloseable{final int id;final long completed;int closes;Frame(int i,long t){id=i;completed=t;}public void close(){closes++;}}
 /** Observed aggregates and exact final-attempt times; settling at 225ms is
  * explicitly assumed because the phone did not record this preflight sample. */
 static class Replay implements GeneralAppObservation.Readiness<Frame>,NotallyPreProofStability.Port{
  long clock=START;final boolean pre;int attempts,rpcs,complete,accepted,temporaryClosed;final List<Frame> frames=new ArrayList<>();final NotallyNewEditorReadiness ready=new NotallyNewEditorReadiness(DEADLINE);
  Replay(boolean p){pre=p;}public long now(){return clock;}public void requireCurrent(){}public void pause(long m){if(m>125)throw new AssertionError();clock+=m;}
  String state(){return clock-START<225?"moving":"stable";}
  public NotallyPreProofStability.Probe read(long d){if(d!=DEADLINE)throw new AssertionError();clock+=15;final String s=state();return new NotallyPreProofStability.Probe(){public boolean same(NotallyPreProofStability.Probe p){throw new AssertionError();}public void close(){temporaryClosed++;}public String toString(){return s;}};}
  void preflight()throws Exception{final String a=state();NotallyPreProofStability.requireStable(this,new NotallyPreProofStability.Probe(){public boolean same(NotallyPreProofStability.Probe b){return a.equals(b.toString());}public void close(){throw new AssertionError("borrowed");}},DEADLINE);}
  void graphRead(long cost){GeneralAppObservation.requireGraphReadBudget(clock,DEADLINE,false);clock+=cost;GeneralAppObservation.requireGraphReadBudget(clock,DEADLINE,false);}
  void rpc(long cost){rpcs++;clock+=cost;}
  public Frame read()throws Exception{
   attempts++;Frame f;
   try{
    if(attempts==1){clock+=17;throw new GeneralAppObservation.StaleFrame("fixture transient root");}if(attempts==4)clock+=2;graphRead(15);if(pre)preflight();
    if(attempts==2){rpc(3135);graphRead(20);clock+=9;throw new GeneralAppObservation.StaleFrame("GENERAL_APP_GRAPH_CHANGED");}
    rpc(attempts==3?2959:2992);graphRead(attempts==3?15:11);rpc(attempts==3?3059:3179);clock+=3;GeneralAppObservation.requireGraphReadBudget(clock,DEADLINE,false);graphRead(30);
    complete++;f=new Frame(complete,clock);frames.add(f);clock+=36;
   }catch(Exception e){ready.readFailed();throw e;}
   boolean returned=false;try{
    if(!ready.observe(String.format("%032x",f.id),GRAPH,WINDOW,971,3677,3845,"ab34cd5",1228,f.completed,clock))throw new GeneralAppObservation.StaleFrame("GENERAL_APP_NOTALLY_NEW_EDITOR_STABILITY_PENDING");
    accepted++;returned=true;return f;
   }finally{if(!returned)f.close();}
  }
  public void rejected(GeneralAppObservation.StaleFrame e,int count){}
  JSONObject evidence()throws Exception{return new JSONObject().put("attempts",attempts).put("ownership_calls",rpcs).put("complete_observations",complete).put("accepted",accepted).put("elapsed_ms",clock-START).put("original_cap_ms",DEADLINE-START).put("temporary_closed",temporaryClosed).put("input_calls",0);}
 }
 static JSONObject replayCases()throws Exception{
  Replay old=new Replay(false);Throwable e=failure(()->GeneralAppObservation.settleObservation(old,DEADLINE));check("original settle loop reproduces CaptureReadDeadline",e.getClass().getName().equals("org.trillionnium.hepta.local.GeneralAppObservation$CaptureReadDeadline"));
  check("original observed aggregate 15890ms and incomplete second observation",old.clock-START==15890&&old.complete==1&&old.accepted==0&&old.rpcs==5);check("first full observation closed on pending",old.frames.get(0).closes==1);
  Replay fixed=new Replay(true);Frame result=GeneralAppObservation.settleObservation(fixed,DEADLINE);
  check("two complete observations and all four ownership RPCs retained",fixed.complete==2&&fixed.accepted==1&&fixed.rpcs==4);
  check("16000ms cap and 1000ms reserve unchanged",fixed.clock<DEADLINE-1000&&fixed.clock-START==13212);
  check("temporary graphs and rejected full frame close",fixed.temporaryClosed==3&&fixed.frames.get(0).closes==1&&result.closes==0);result.close();check("returned full observation remains caller owned",result.closes==1);
  return new JSONObject().put("baseline",old.evidence()).put("candidate",fixed.evidence()).put("interpolated_transition_ms",225).put("transition_time_is_fixture_assumption",true).put("new_phone_execution",false);
 }
 public static void main(String[] args)throws Exception{
  helperCases();eligibilityCases();graphCases();JSONObject replay=replayCases();String source=NotallyPreProofStability.class.getProtectionDomain().getCodeSource().getLocation().toString();
  check("helper and original Observation loaded from actual candidate JAR",source.equals(GeneralAppObservation.class.getProtectionDomain().getCodeSource().getLocation().toString()));
  System.out.println(new JSONObject().put("pass",true).put("check_count",checks.length()).put("checks",checks).put("replay",replay).put("production_class_source",source).put("readiness_class_source",NotallyNewEditorReadiness.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("phone_calls",0).put("actual_captureOnce_android_environment_executed",false).put("business_success_claimed",false));
 }
}
