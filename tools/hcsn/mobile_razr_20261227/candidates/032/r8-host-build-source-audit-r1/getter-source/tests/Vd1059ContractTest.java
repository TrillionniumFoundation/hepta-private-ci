package org.trillionnium.hepta.tools;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** HOST fake callbacks only: no AndroidSource, app_process, Binder or phone. */
public final class Vd1059ContractTest {
 private Vd1059ContractTest(){}
 static final class Fake implements Vd1059Contract.Source {
  final String fault;int identityCalls,displayCalls,modeCalls,timeCalls;
  Fake(String f){fault=f;}
  public long now(){timeCalls++;return "expired_after".equals(fault)&&timeCalls>=3?3000:1000;}
  public Map<String,Object>identity(){
   identityCalls++;Map<String,Object>d=new LinkedHashMap<String,Object>();
   d.put("serial","serial_after".equals(fault)&&identityCalls==2?"OTHER":Vd1059Contract.SERIAL);
   d.put("boot_id","boot_before".equals(fault)?"different":Vd1059Contract.BOOT);
   d.put("uid","wrong_uid".equals(fault)?10481:0);d.put("pid",123);d.put("tid",123);
   d.put("start_ticks","ticks_after".equals(fault)&&identityCalls==2?456L:455L);return d;
  }
  public List<Map<String,Object>>displays(){
   displayCalls++;List<Map<String,Object>>rows=new ArrayList<Map<String,Object>>();
   for(int i=0;i<3;i++){Map<String,Object>d=new LinkedHashMap<String,Object>();
    d.put("displayId",i==2?1059:i);d.put("displayGroupId","wrong_group".equals(fault)&&i==2?0:i);
    d.put("type",i==2?5:1);d.put("uniqueId",i==2?Vd1059Contract.UNIQUE:"local:46309470437785017"+(i==0?"79":"80"));
    d.put("name",i==2?Vd1059Contract.NAME:"physical"+i);d.put("ownerUid",0);
    d.put("ownerPackageName",i==2?"com.android.shell":null);d.put("flags",i==2?7040:128);d.put("removeMode",i==2?1:0);
    if(displayCalls==2&&(("target_after".equals(fault)&&i==2)||("physical_after".equals(fault)&&i==0)))d.put("uniqueId","different");
    rows.add(d);
   }return rows;
  }
  public int destroy(){return "wrong_enum".equals(fault)?1:2;}
  public int move(){return 1;}
  public int mode()throws IOException{modeCalls++;if("getter_throws".equals(fault))throw new IOException("fixture getter failure");
   return "wm_move".equals(fault)?1:"wm_undefined".equals(fault)?0:2;}
 }
 static int checks,refusals;
 static void check(boolean ok,String name){if(!ok)throw new AssertionError(name);}
 static void refusal(String fault,String needle)throws Exception{
  Fake f=new Fake(fault);Map<String,Object>out=new LinkedHashMap<String,Object>();
  long deadline="expired_before".equals(fault)?1000:"oversize".equals(fault)?10001:2000;
  try{Vd1059Contract.run(f,deadline,out);throw new AssertionError("accepted "+fault);}
  catch(IllegalStateException e){check(e.getMessage().contains(needle),fault+" error");}
  check(!Boolean.TRUE.equals(out.get("passed")),fault+" positive receipt");
  if("wrong_enum".equals(fault)||"wrong_group".equals(fault)||"wrong_uid".equals(fault)||"boot_before".equals(fault)||"expired_before".equals(fault)||"oversize".equals(fault))
   check(f.modeCalls==0,fault+" must precede getter");
  else check(f.modeCalls==1,fault+" getter exactly once");
  checks++;refusals++;
 }
 public static void main(String[]args)throws Exception{
  Fake good=new Fake("");Map<String,Object>out=new LinkedHashMap<String,Object>();Vd1059Contract.run(good,2000,out);
  check(Boolean.TRUE.equals(out.get("passed"))&&good.modeCalls==1&&good.displayCalls==2&&good.identityCalls==2,"positive exact lifecycle");checks++;
  refusal("wm_move","effective WM mode is not DESTROY");refusal("wm_undefined","effective WM mode is not DESTROY");
  refusal("wrong_enum","WindowManager enum");refusal("wrong_group","VD1059 identity");refusal("target_after","VD1059 identity");
  refusal("physical_after","physical identity");refusal("serial_after","hardware and boot");refusal("ticks_after","reader hardware");
  refusal("wrong_uid","privileged reader");refusal("boot_before","hardware and boot");
  refusal("expired_before","absolute deadline");refusal("oversize","absolute deadline");refusal("expired_after","deadline after getter");
  Fake broken=new Fake("getter_throws");Map<String,Object>failed=new LinkedHashMap<String,Object>();
  try{Vd1059Contract.run(broken,2000,failed);throw new AssertionError("getter failure accepted");}
  catch(IOException e){check("fixture getter failure".equals(e.getMessage()),"original getter failure kept");}
  check(broken.modeCalls==1&&Boolean.TRUE.equals(failed.get("effective_query_attempted"))&&!Boolean.TRUE.equals(failed.get("effective_query_returned")),"failed query never replayed");checks++;refusals++;
  System.out.println("{\"schema\":\"hepta.vd1059-getter-host-contract-tests.v1\",\"passed\":true,\"checks\":"+checks+",\"expected_refusals\":"+refusals+",\"phone_calls\":0,\"binder_calls\":0,\"fixture_callbacks_only\":true}");
 }
}
