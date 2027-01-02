package org.trillionnium.hepta.local;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.*;
import org.json.*;
import java.util.*;
public final class JdCurrentReadbackRegression {
 static JSONObject fixture,base,receipt,one,two;
 static Method read;
 static org.trillionnium.hepta.background.GeneralAppTarget selected;
 static final JSONArray checks=new JSONArray();
 interface Mutation {void apply(JSONObject b,JSONObject r,JSONObject c)throws Exception;}
 static JSONObject copy(JSONObject o)throws Exception{return new JSONObject(o.toString());}
 static JSONObject row(JSONObject o,String path)throws Exception{
  JSONArray a=o.getJSONArray("nodes");for(int i=0;i<a.length();i++){JSONObject r=a.getJSONObject(i);if(path.equals(r.getString("path")))return r;}
  throw new AssertionError("missing test path "+path);
 }
 static void need(boolean b,String name){if(!b)throw new AssertionError(name);}
 static String call(JSONObject b,JSONObject r,JSONObject c)throws Exception{
  try{Object v=read.invoke(null,b,r,c,"手机支架");need(v instanceof JSONObject,"readback output");return null;}
  catch(InvocationTargetException e){Throwable t=e.getCause();if(t instanceof Exception)return t.getMessage();throw e;}
 }
 static void record(String name,boolean ok,String reason)throws Exception{
  need(ok,name+" "+reason);checks.put(new JSONObject().put("name",name).put("pass",true).put("reason",reason==null?JSONObject.NULL:reason));
 }
 static void reject(String name,Mutation m)throws Exception{
  JSONObject b=copy(base),r=copy(receipt),c=copy(one);m.apply(b,r,c);String error=call(b,r,c);
  record(name,error!=null,error);
 }
 static JSONObject progress(JSONObject b,JSONObject r,JSONObject c,long now,boolean accept)throws Exception{
  GeneralAppReadTaskResult.Progress p=new GeneralAppReadTaskResult.Progress(fixture.getString("task"),fixture.getString("owner"),b.getString("owner_sha256"));
  long end=b.getJSONObject("literal_read_result").getLong("original_deadline_elapsed_ms");
  p.bindSelected(selected,selected.installation,b.getString("generation"),b.getString("authorization_sha256"),b.getInt("display_id"),end);
  if(accept)p.accepted(b,r,"手机支架");
  JSONObject result=p.inspect(c,now,false);
  need(!result.getBoolean("verified"),"readback alone cannot verify search result");
  JSONObject value=result.getJSONObject("literal_postcondition").getJSONObject("jd_query_progress");
  need(!value.getBoolean("submit_accepted_and_bound")&&!value.getBoolean("fresh_current_read_after_submit")&&!value.getBoolean("result_surface_verified"),"no submit or result proof synthesized");
  return value;
 }
 static void rejectProgress(String name,Mutation m,Long now,boolean accept)throws Exception{
  JSONObject b=copy(base),r=copy(receipt),c=copy(one);m.apply(b,r,c);boolean rejected=false;String why=null;
  try{JSONObject p=progress(b,r,c,now==null?c.getJSONObject("literal_read_result").getLong("evaluated_elapsed_ms"):now,accept);rejected=!p.getBoolean("literal_query_readback_verified");why=p.getString("reason");}
  catch(Exception e){rejected=true;why=e.getMessage();}
  record(name,rejected,why);
 }
 public static void main(String[] args)throws Exception{
  fixture=new JSONObject(new String(Files.readAllBytes(Paths.get(args[0])),StandardCharsets.UTF_8));
  JSONObject v=fixture.getJSONObject("values");base=v.getJSONObject("before");receipt=v.getJSONObject("returned");one=v.getJSONObject("after1");two=v.getJSONObject("after2");
  selected=org.trillionnium.hepta.background.GeneralAppTarget.fromWire(new JSONObject(new String(Files.readAllBytes(Paths.get(args[2])),StandardCharsets.UTF_8)).getString("choice_wire"));
  need(selected.installation.sha256.equals(base.getString("target_sha256")),"original selected target");
  boolean candidate="candidate".equals(args[1]);
  Class<?> cls=Class.forName("org.trillionnium.hepta.local.GeneralAppReadTaskResult$JdSearch");
  read=cls.getDeclaredMethod("readback",JSONObject.class,JSONObject.class,JSONObject.class,String.class);read.setAccessible(true);
  for(JSONObject current:new JSONObject[]{one,two}){
   String error=call(base,receipt,current);
   record("actual_current_"+current.getString("observation_id"),candidate?error==null:"JD_QUERY_EDITOR_CONTINUITY_description".equals(error),error);
   JSONObject p=progress(base,receipt,current,current.getJSONObject("literal_read_result").getLong("evaluated_elapsed_ms"),true);
   record("original_progress_"+current.getString("observation_id"),p.getBoolean("literal_query_readback_verified")==candidate
      &&p.getBoolean("literal_query_edit_accepted")&&p.getBoolean("query_chain_current")
      &&receipt.getString("attempt_id").equals(p.getString("query_attempt_id")),null);
  }
  JSONObject stable=copy(one);row(stable,"0/1/0").put("description",row(base,"0/1/0").getString("description"));
  record("legacy_unchanged_description",call(base,receipt,stable)==null,null);
  if(candidate){
   reject("wrong_current_description_value",(b,r,c)->row(c,"0/1/0").put("description","搜索框,不同文字"));
   reject("extra_current_description_suffix",(b,r,c)->row(c,"0/1/0").put("description","搜索框,手机支架额外"));
   reject("wrong_role_prefix",(b,r,c)->row(c,"0/1/0").put("description","付款框,手机支架"));
   reject("unbound_before_description",(b,r,c)->row(b,"0/1/0").put("description","搜索框,未输入"));
   reject("before_hint_value",(b,r,c)->row(b,"0/1/0").put("showing_hint_text",true));
   reject("unobserved_editor_resource",(b,r,c)->{row(b,"0/1/0").put("resource","com.jd.lib.search.feature:id/not_oq");row(c,"0/1/0").put("resource","com.jd.lib.search.feature:id/not_oq");});
   reject("resource_changed",(b,r,c)->row(c,"0/1/0").put("resource","com.jd.lib.search.feature:id/other"));
   reject("ancestor_description_changed",(b,r,c)->row(c,"0/1").put("description","搜索框,手机支架"));
   reject("root_description_changed",(b,r,c)->row(c,"0").put("description","手机支架"));
   reject("leaf_class_changed",(b,r,c)->row(c,"0/1/0").put("class","other"));
   reject("leaf_hint_changed",(b,r,c)->row(c,"0/1/0").put("hint","other"));
   reject("wrong_exact_text",(b,r,c)->row(c,"0/1/0").put("text","手机支架2"));
   reject("current_hint_only",(b,r,c)->row(c,"0/1/0").put("showing_hint_text",true));
   reject("current_disabled",(b,r,c)->row(c,"0/1/0").put("enabled",false));
   reject("current_invisible",(b,r,c)->row(c,"0/1/0").put("visible",false));
   reject("current_password",(b,r,c)->row(c,"0/1/0").put("password",true));
   reject("current_not_editable",(b,r,c)->row(c,"0/1/0").put("editable",false));
   reject("set_text_not_supported",(b,r,c)->row(c,"0/1/0").put("actions",new JSONArray().put(16)));
   reject("empty_bounds",(b,r,c)->row(c,"0/1/0").put("bounds",new JSONArray().put(0).put(0).put(0).put(0)));
   reject("duplicate_query",(b,r,c)->{JSONObject n=copy(row(c,"0/1/0"));n.put("id","n1000").put("path","0/9").put("parent","n1");c.getJSONArray("nodes").put(n);});
   reject("duplicate_path",(b,r,c)->{JSONObject n=copy(row(c,"0/1/0"));n.put("id","n1000");c.getJSONArray("nodes").put(n);});
   reject("node_window_changed",(b,r,c)->row(c,"0/1/0").put("window",9999));
   reject("wrong_return_node",(b,r,c)->r.put("node_id","n9999"));
   reject("source_observation_reused",(b,r,c)->c.put("observation_id",b.getString("observation_id")));
   reject("read_before_return",(b,r,c)->c.put("started_elapsed_ms",r.getLong("finished_elapsed_ms")-1));
   reject("different_window_set",(b,r,c)->c.put("window_set_sha256",String.join("",Collections.nCopies(64,"a"))));
   for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256","package"})
    reject("scope_"+key,(b,r,c)->c.put(key,"different"));
   for(String key:new String[]{"display_id","task_id_android"})
    reject("scope_"+key,(b,r,c)->c.put(key,9999));
   reject("authentication_surface",(b,r,c)->c.getJSONObject("ordinary_authentication_surface_restriction").put("authentication_page",true));
   reject("authentication_scope",(b,r,c)->c.getJSONObject("ordinary_authentication_surface_restriction").put("owner_sha256","different"));
   reject("readonly_authentication",(b,r,c)->c.getJSONObject("read_only_authentication_restriction").put("authentication_page",true));
   rejectProgress("original_task_deadline",(b,r,c)->{},base.getJSONObject("literal_read_result").getLong("original_deadline_elapsed_ms"),true);
   rejectProgress("original_freshness_2500",(b,r,c)->{},one.getLong("finished_elapsed_ms")+2500,true);
   rejectProgress("no_accepted_input",(b,r,c)->{},null,false);
   rejectProgress("accepted_false",(b,r,c)->r.put("accepted",false),null,true);
   rejectProgress("physical_input",(b,r,c)->r.put("physical_input",true),null,true);
   rejectProgress("wrong_literal_digest",(b,r,c)->r.put("text_sha256",String.join("",Collections.nCopies(64,"a"))),null,true);
   rejectProgress("wrong_literal_length",(b,r,c)->r.put("text_utf8_bytes",1),null,true);
   rejectProgress("wrong_source_graph",(b,r,c)->r.put("source_graph_sha256",String.join("",Collections.nCopies(64,"a"))),null,true);
   rejectProgress("final_read_replayed",(b,r,c)->r.getJSONObject("final_input_read").put("input_or_model_replayed",true),null,true);
   rejectProgress("final_proof_renewed",(b,r,c)->r.getJSONObject("final_input_read").put("proof_renewed",true),null,true);
   rejectProgress("final_read_deadline",(b,r,c)->r.getJSONObject("final_input_read").put("read_deadline_elapsed_ms",r.getJSONObject("final_input_read").getLong("finished_elapsed_ms")),null,true);
   rejectProgress("unoffered_edit",(b,r,c)->b.put("editable_nodes",new JSONArray()),null,true);
   rejectProgress("confirmation_required",(b,r,c)->r.put("requires_human_confirmation",true),null,true);
  }
  System.out.println(new JSONObject().put("schema","hepta.jd022.current-readback-regression.v1").put("pass",true).put("mode",args[1]).put("checks",checks).put("check_count",checks.length()).put("phone_calls",0).put("input_dispatches",0).put("business_success_claimed",false).put("device_e2e_qualified",false));
 }
}
