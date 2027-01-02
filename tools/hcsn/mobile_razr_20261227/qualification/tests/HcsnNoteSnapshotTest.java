package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import sun.misc.Unsafe;

/** Actual Notes Request.evidence data isolation, no live task authority. */
public final class HcsnNoteSnapshotTest {
  static int checks;
  static void need(boolean v,String why){checks++;if(!v)throw new AssertionError(why);}
  static void set(Object o,String k,Object v)throws Exception{Field f=o.getClass().getDeclaredField(k);f.setAccessible(true);f.set(o,v);}
  public static void main(String[] args)throws Exception{
    Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);Unsafe u=(Unsafe)f.get(null);
    Class<?> c=Class.forName("org.trillionnium.hepta.local.GeneralAppHcsnNoteProposal$Request");Object r=u.allocateInstance(c);
    set(r,"modelRunId","11111111111111111111111111111111");float[] state=new float[64];Arrays.fill(state,.5f);set(r,"state",state);
    JSONObject item=new JSONObject().put("nested",new JSONObject().put("value","before"));
    JSONArray events=new JSONArray().put(item);set(r,"events",events);
    Method evidence=c.getDeclaredMethod("evidence");evidence.setAccessible(true);
    JSONObject early=(JSONObject)evidence.invoke(r);String frozen=early.toString();
    events.put(new JSONObject().put("later",true));item.getJSONObject("nested").put("value","after");
    need(early.toString().equals(frozen),"Notes earlier evidence aliases mutable events");
    need(early.getJSONArray("events").length()==1,"Notes earlier count changed");
    JSONObject later=(JSONObject)evidence.invoke(r);
    need(later.getJSONArray("events").length()==2,"Notes new events missing");
    need(later.getJSONArray("events").getJSONObject(0).getJSONObject("nested").getString("value").equals("after"),"Notes current nested value missing");
    later.getJSONArray("events").getJSONObject(0).getJSONObject("nested").put("value","snapshot-only");
    need(item.getJSONObject("nested").getString("value").equals("after"),"Notes snapshot mutated stored events");
    need(early.toString().equals(frozen),"Notes new snapshot mutated old snapshot");
    System.out.println(new JSONObject().put("status","PASS").put("checks",checks)
      .put("actual_production_method",c.getName()+".evidence").put("fixture_data_only",true)
      .put("phone_or_gpu_execution",false));
  }
}
