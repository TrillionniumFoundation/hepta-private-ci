package org.trillionnium.hepta.local;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import sun.misc.Unsafe;

/** Invokes the real production Request.evidence without a live phone/Run.
 * Constructor bypass creates data only and supplies no dispatcher authority. */
public final class HcsnSearchSnapshotTest {
  private static int checks;
  private static void need(boolean value,String why) { checks++;if(!value)throw new AssertionError(why); }
  private static void set(Object value,String key,Object v)throws Exception {
    Field f=value.getClass().getDeclaredField(key);f.setAccessible(true);f.set(value,v);
  }
  public static void main(String[] args)throws Exception {
    Field u=Unsafe.class.getDeclaredField("theUnsafe");u.setAccessible(true);Unsafe unsafe=(Unsafe)u.get(null);
    Class<?> cls=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnSearchProposal$Request");
    Object request=unsafe.allocateInstance(cls);
    Class<?> specClass=Class.forName("org.trillionnium.hepta.local.GeneralAppSearchProposal$Spec");
    Object spec=unsafe.allocateInstance(specClass);set(spec,"tool","search_flights");set(request,"spec",spec);
    set(request,"modelRunId","1234567890abcdef1234567890abcdef");
    float[] state=new float[64];Arrays.fill(state,.5f);set(request,"state",state);
    JSONObject nested=new JSONObject().put("owner_literal","原文保留").put("selected",false);
    JSONObject first=new JSONObject().put("kind","authored_snapshot_test").put("nested",nested);
    JSONArray events=new JSONArray().put(first);set(request,"events",events);set(request,"forwardCalls",2);
    Method evidence=cls.getDeclaredMethod("evidence");evidence.setAccessible(true);
    Class<?> outer=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnSearchProposal");
    Method copyProof=outer.getDeclaredMethod("immutableProof",JSONObject.class);copyProof.setAccessible(true);
    JSONObject callerProof=new JSONObject().put("date_selected_and_read_back",true)
      .put("nested",new JSONObject().put("actual_value","before"));
    JSONObject frozenProof=(JSONObject)copyProof.invoke(null,callerProof);first.put("proof",frozenProof);
    JSONObject early=(JSONObject)evidence.invoke(request);String frozen=early.toString();
    callerProof.put("hcsn_policy",new JSONObject().put("later",true));
    callerProof.getJSONObject("nested").put("actual_value","after");
    JSONObject afterCallerMutation=(JSONObject)evidence.invoke(request);
    need(afterCallerMutation.toString().equals(frozen),"caller terminal mutation changed later snapshot prefix");
    need(!frozenProof.has("hcsn_policy"),"caller policy escaped into stored event");
    need(frozenProof.getJSONObject("nested").getString("actual_value").equals("before"),"caller nested proof alias");
    frozenProof.getJSONObject("nested").put("actual_value","event-only-change");
    need(callerProof.getJSONObject("nested").getString("actual_value").equals("after"),"event proof escaped to caller");
    need(early.getJSONArray("events").length()==1,"initial length");
    events.put(new JSONObject().put("kind","later_authored_event"));set(request,"forwardCalls",4);
    nested.put("selected",true).put("owner_literal","later change");first.put("late_key",true);
    state[0]=.625f;
    need(early.toString().equals(frozen),"earlier snapshot changed after append or nested mutation");
    need(early.getJSONArray("events").length()==1,"earlier event count changed");
    need(!early.getJSONArray("events").getJSONObject(0).getJSONObject("nested").getBoolean("selected"),"nested alias");
    need(!early.getJSONArray("events").getJSONObject(0).has("late_key"),"event alias");
    need(early.getInt("actual_gpu_forward_calls")==2,"earlier count changed");
    JSONObject late=(JSONObject)evidence.invoke(request);
    need(late.getJSONArray("events").length()==2,"new snapshot lost event");
    need(late.getInt("actual_gpu_forward_calls")==4,"new snapshot lost count");
    need(late.getJSONArray("events").getJSONObject(0).getJSONObject("nested").getBoolean("selected"),"new nested value absent");
    need(!early.getString("state_sha256").equals(late.getString("state_sha256")),"new state hash absent");
    late.getJSONArray("events").getJSONObject(0).getJSONObject("nested").put("selected",false);
    need(nested.getBoolean("selected"),"snapshot mutation escaped to original events");
    need(early.toString().equals(frozen),"new snapshot mutation reached old snapshot");
    System.out.println(new JSONObject().put("status","PASS").put("checks",checks)
      .put("actual_production_method",cls.getName()+".evidence")
      .put("constructor_bypass_data_only",true).put("phone_or_gpu_execution",false));
  }
}
