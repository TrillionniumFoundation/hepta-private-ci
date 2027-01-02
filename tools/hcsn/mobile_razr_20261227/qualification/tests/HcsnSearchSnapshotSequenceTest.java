package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import sun.misc.Unsafe;

/** Data-sequence test of actual private receipt insertion and snapshot methods.
 * No live commit/currentness/AX/GPU/dispatch is simulated or claimed. */
public final class HcsnSearchSnapshotSequenceTest {
  static int checks;
  static void need(boolean v,String why){checks++;if(!v)throw new AssertionError(why);}
  static void set(Object o,String key,Object v)throws Exception{Field f=o.getClass().getDeclaredField(key);f.setAccessible(true);f.set(o,v);}
  static Object allocate(Unsafe u,String name)throws Exception{return u.allocateInstance(Class.forName(name));}
  static String snapshot(Method m,Object request)throws Exception{return ((JSONObject)m.invoke(request)).toString();}
  public static void main(String[] args)throws Exception{
    Field uf=Unsafe.class.getDeclaredField("theUnsafe");uf.setAccessible(true);Unsafe u=(Unsafe)uf.get(null);
    Object r=allocate(u,"org.trillionnium.hepta.local.GeneralAppHcsnSearchProposal$Request");
    Object spec=allocate(u,"org.trillionnium.hepta.local.GeneralAppSearchProposal$Spec");set(spec,"tool","search_flights");
    set(r,"spec",spec);set(r,"modelRunId","11111111111111111111111111111111");
    JSONArray events=new JSONArray();set(r,"events",events);
    float[] state=new float[64];Arrays.fill(state,.5f);set(r,"state",state);
    Method evidence=r.getClass().getDeclaredMethod("evidence");evidence.setAccessible(true);
    Method append=r.getClass().getDeclaredMethod("appendEffectRecord",String.class,String.class,String.class,JSONObject.class,boolean.class);append.setAccessible(true);
    String oid="22222222222222222222222222222222",hash="a".repeat(64);
    JSONObject date=new JSONObject().put("date_selected_and_read_back",true)
      .put("form",new JSONObject().put("cities",new JSONArray().put("上海").put("深圳")));
    append.invoke(r,oid,hash,hash,date,true);
    JSONObject dateSnapshot=(JSONObject)evidence.invoke(r);String frozenDate=dateSnapshot.toString();
    need(frozenDate!=null,"date snapshot serialized");
    // Actual caller order: record date effect, then caller finally adds policy.
    date.put("hcsn_policy",(JSONObject)evidence.invoke(r));
    need(snapshot(evidence,r).equals(frozenDate),"caller finally changed earlier event prefix");
    need(!events.getJSONObject(0).getJSONObject("proof").has("hcsn_policy"),"recursive proof reference");
    JSONObject query=new JSONObject().put("verified",true).put("cards",new JSONArray().put(new JSONObject().put("displayed_price","123")));
    state[0]=.625f;append.invoke(r,"33333333333333333333333333333333",hash,hash,query,true);
    JSONObject querySnapshot=(JSONObject)evidence.invoke(r);String frozenQuery=querySnapshot.toString();
    need(frozenQuery!=null&&querySnapshot.getJSONArray("events").length()==2,"query snapshot serialized");
    need(querySnapshot.getJSONArray("events").getJSONObject(0).toString().equals(dateSnapshot.getJSONArray("events").getJSONObject(0).toString()),"date prefix changed at query");
    state[1]=.75f;set(r,"terminalVerified",true);
    JSONObject finish=(JSONObject)evidence.invoke(r);String frozenFinish=finish.toString();
    need(frozenFinish!=null&&finish.getBoolean("terminal_goal_verified"),"finish data snapshot");
    need(finish.getJSONArray("events").toString().equals(querySnapshot.getJSONArray("events").toString()),"prefix changed at finish");
    date.getJSONObject("form").getJSONArray("cities").put(0,"caller mutation");
    query.getJSONArray("cards").getJSONObject(0).put("displayed_price","caller mutation");
    date.getJSONObject("hcsn_policy").getJSONArray("events").put(new JSONObject().put("caller_only",true));
    need(snapshot(evidence,r).equals(frozenFinish),"caller nested mutation escaped into production events");
    need(dateSnapshot.toString().equals(frozenDate)&&querySnapshot.toString().equals(frozenQuery),"earlier snapshots changed");
    finish.getJSONArray("events").getJSONObject(1).getJSONObject("proof").put("verified",false);
    need(snapshot(evidence,r).equals(frozenFinish),"returned snapshot mutated production events");
    need(query.getBoolean("verified"),"snapshot modified caller proof");
    System.out.println(new JSONObject().put("status","PASS").put("checks",checks)
      .put("actual_methods","Request.appendEffectRecord + Request.evidence")
      .put("sequence","date effect record -> caller finally policy -> query effect record -> finish snapshot")
      .put("fixture_data_only",true).put("live_commit_or_authority_tested",false).put("phone_or_gpu_execution",false));
  }
}
