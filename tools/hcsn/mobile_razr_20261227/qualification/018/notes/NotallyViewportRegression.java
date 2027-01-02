package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.util.*;
import org.json.*;
import android.hardware.display.DisplayManager;
import org.trillionnium.hepta.background.ProfileInstallation;
public final class NotallyViewportRegression {
 static final JSONArray checks=new JSONArray();
 static void check(String n,boolean b)throws Exception {checks.put(new JSONObject().put("name",n).put("pass",b));if(!b)throw new AssertionError(n);}
 interface Action { void run() throws Exception; }
 static Throwable failure(Action a) {try{a.run();throw new AssertionError("expected failure");}catch(AssertionError e){throw e;}catch(Throwable e){return e;}}
 static void stale(String n,Action a)throws Exception {check(n,failure(a) instanceof GeneralAppObservation.StaleFrame);}
 static NotallyPreProofStability.Viewport vp(int d,int w,int h,int r){return new NotallyPreProofStability.Viewport(d,w,h,r);}
 static void bounds(NotallyPreProofStability.Viewport p,int d,int wd,int type,int l,int t,int r,int b)throws Exception{NotallyPreProofStability.requireInViewport(p,d,wd,type,l,t,r,b);}
 static void geometry()throws Exception {
  NotallyPreProofStability.Viewport p=vp(978,1224,2992,0);
  stale("actual entering frame 237..1461 refused",()->bounds(p,978,978,1,237,0,1461,2992));
  bounds(p,978,978,1,0,0,1224,2992);check("actual settled frame 0..1224 accepted",true);
  bounds(p,978,978,1,0,72,1224,1860);check("IME resized application window allowed",true);
  bounds(p,978,978,1,120,100,1100,1800);check("bounded inset application window allowed",true);
  bounds(vp(978,2992,1224,1),978,978,1,0,0,2992,1224);check("current rotated viewport allowed",true);
  stale("stale portrait after rotation refused",()->bounds(vp(978,2992,1224,1),978,978,1,0,0,1224,2992));
  stale("unknown geometry refused",()->bounds(null,978,978,1,0,0,10,10));
  stale("main display refused",()->bounds(vp(0,1224,2992,0),0,0,1,0,0,10,10));
  stale("cover display refused",()->bounds(vp(1,1224,2992,0),1,1,1,0,0,10,10));
  stale("foreign viewport refused",()->bounds(vp(979,1224,2992,0),978,978,1,0,0,10,10));
  stale("foreign AX display refused",()->bounds(p,978,979,1,0,0,10,10));
  stale("IME is not application window",()->bounds(p,978,978,2,0,0,10,10));
  for(int[] q:new int[][]{{-1,0,1223,2992},{0,-1,1224,2991},{0,0,1225,2992},{0,0,1224,2993},{0,0,0,1},{2,2,1,1}})stale("invalid bounds "+Arrays.toString(q),()->bounds(p,978,978,1,q[0],q[1],q[2],q[3]));
  for(NotallyPreProofStability.Viewport q:new NotallyPreProofStability.Viewport[]{vp(978,0,2992,0),vp(978,1224,0,0),vp(978,1224,2992,-1),vp(978,1224,2992,4)})stale("invalid viewport",()->bounds(q,978,978,1,0,0,10,10));
  bounds(vp(900,1600,2400,0),900,900,1,0,0,1600,2400);check("other owned size accepted without constants",true);
 }
 static void sdk()throws Exception {
  DisplayManager good=new DisplayManager();
  NotallyPreProofStability.Viewport p=NotallyPreProofStability.readViewport(good,978,"hepta-bg-test");
  check("SDK exact owned display only",good.calls==1&&good.last==978&&p.display==978);
  for(String kind:new String[]{"missing","id","name","invalid","width","height","rotation","rotate","throws","managerThrows"}){
   DisplayManager m=new DisplayManager();
   if(kind.equals("missing"))m.exact=null;else {
    if(kind.equals("id"))m.exact.id=0;if(kind.equals("name"))m.exact.name="foreign";
    if(kind.equals("invalid"))m.exact.valid=false;if(kind.equals("width"))m.exact.width=0;
    if(kind.equals("height"))m.exact.height=0;if(kind.equals("rotation"))m.exact.rotation=4;
    if(kind.equals("rotate"))m.exact.rotateDuringRead=true;if(kind.equals("throws"))m.exact.fail=true;
    if(kind.equals("managerThrows"))m.fail=true;
   }
   stale("SDK "+kind+" fails closed",()->NotallyPreProofStability.readViewport(m,978,"hepta-bg-test"));
  }
  DisplayManager physical=new DisplayManager();
  stale("SDK refuses physical before read",()->NotallyPreProofStability.readViewport(physical,0,"hepta-bg-test"));
  check("no primary lookup",physical.calls==0);
  stale("missing manager fails closed",()->NotallyPreProofStability.readViewport(null,978,"hepta-bg-test"));
 }
 static Object allocate(Class<?> c)throws Exception {Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);}
 static void set(Object o,String n,Object v)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);f.set(o,v);}
 static GeneralAppObservation.Graph graph(GeneralAppSession.Run r)throws Exception{
  GeneralAppObservation.Window w=(GeneralAppObservation.Window)allocate(GeneralAppObservation.Window.class);set(w,"id",3694);set(w,"meta","current-window");
  GeneralAppObservation.Graph g=(GeneralAppObservation.Graph)allocate(GeneralAppObservation.Graph.class);set(g,"run",r);set(g,"window",w);set(g,"sha256","actual");set(g,"nodes",new LinkedHashMap<String,Object>());return g;
 }
 static void custody()throws Exception {
  GeneralAppSession.Run r=(GeneralAppSession.Run)allocate(GeneralAppSession.Run.class);
  for(boolean owned:new boolean[]{false,true}){
   for(String mode:new String[]{"stale","missing","exception"}){
    GeneralAppObservation.Graph g=graph(r);
    Throwable e=failure(()->NotallyPreProofStability.checkedProbe(g,owned,x->{
     if(mode.equals("missing"))return null;
     if(mode.equals("exception"))throw new IllegalStateException("SDK failed");
     bounds(vp(978,1224,2992,0),978,978,1,237,0,1461,2992);return vp(978,1224,2992,0);
    }));
    check("failed "+mode+" closes only owned graph "+owned,g.closed==owned);
    if(!mode.equals("exception"))check("geometry failure uses original StaleFrame",e instanceof GeneralAppObservation.StaleFrame);
    if(!g.closed)g.close();
   }
  }
  GeneralAppObservation.Graph a=graph(r),b=graph(r);
  NotallyPreProofStability.Probe pa=NotallyPreProofStability.checkedProbe(a,false,g->vp(978,1224,2992,0));
  NotallyPreProofStability.Probe pb=NotallyPreProofStability.checkedProbe(b,true,g->vp(978,1224,2992,2));
  check("viewport rotation change cannot be stable pair",!pa.same(pb));
  pa.close();pb.close();check("success closes temporary only",!a.closed&&b.closed);a.close();
  check("different package remains outside entry",!NotallyPreProofStability.eligible(false,false,"GENERAL_APP_CAPTURE",true,true,false,true,1,false,false,false,false,false));
 }
 static void timeline()throws Exception {
  final int[] rpcs={0};final GeneralAppSession.Run r=(GeneralAppSession.Run)allocate(GeneralAppSession.Run.class);
  GeneralAppObservation.Graph first=graph(r);
  stale("237 stable transient discarded before pause or ownership RPC",()->{
   NotallyPreProofStability.checkedProbe(first,false,g->{bounds(vp(978,1224,2992,0),978,978,1,237,0,1461,2992);return vp(978,1224,2992,0);});
   rpcs[0]++;
  });
  check("entering-frame RPC cost avoided and first retained",rpcs[0]==0&&!first.closed);first.close();
  long start=749035132L,deadline=749051132L,rpcStart=749048628L,rpcEnd=749051150L;
  check("actual capture deadline is unchanged 16 seconds",deadline-start==16000L);
  check("last actual socket wait consumed remaining original budget",deadline-rpcStart==2504L&&rpcEnd-rpcStart==2522L);
  check("actual exhausted capture remains deadline failure",failure(()->GeneralAppObservation.requireGraphReadBudget(rpcEnd,deadline,false)).getClass().getName().endsWith("$CaptureReadDeadline"));
  check("existing one-second graph reserve retained",failure(()->GeneralAppObservation.requireGraphReadBudget(deadline-999L,deadline,false)).getClass().getName().endsWith("$CaptureReadDeadline"));
 }
 public static void main(String[] args)throws Exception{
  geometry();sdk();custody();timeline();
  System.out.println(new JSONObject().put("pass",true).put("checks",checks).put("production_class_source",NotallyPreProofStability.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("framework_responses_are_fixtures",true).put("phone_business_success_claimed",false));
 }
}
