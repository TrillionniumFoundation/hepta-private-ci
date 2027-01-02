package org.trillionnium.hepta.tools;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

/** Pure contract for one existing VD; effective WM mode is a different enum. */
final class Vd1059Contract {
 static final String SERIAL="ZY22LS7WZT",BOOT="bb5a93d4-42c9-4b5c-98fa-b56646967ade";
 static final String GEN="a267aa8b-6379-4a5f-a24a-a63fdb6e71cd",NAME="hepta-bg-"+GEN;
 static final String UNIQUE="virtual:com.android.shell,0,"+NAME+",1056";
 static final String[] FIELDS={"displayId","displayGroupId","type","uniqueId","name","ownerUid","ownerPackageName","flags","removeMode"};
 static final long MAX_MS=8000;
 interface Source {
  long now();
  Map<String,Object> identity() throws Exception;
  List<Map<String,Object>> displays() throws Exception;
  int destroy() throws Exception;
  int move() throws Exception;
  int mode() throws Exception;
 }
 static void need(boolean b,String why){if(!b)throw new IllegalStateException("vd1059_readonly: "+why);}
 static int integer(Map<String,Object>d,String key){Object v=d.get(key);need(v instanceof Integer,"integer "+key);return ((Integer)v).intValue();}
 static void identity(Map<String,Object>d){
  need(SERIAL.equals(d.get("serial"))&&BOOT.equals(d.get("boot_id")),"same original hardware and boot");
  need(integer(d,"uid")==0&&integer(d,"pid")>1&&integer(d,"tid")>1,"read-only privileged reader identity");
  need(d.get("start_ticks") instanceof Long&&((Long)d.get("start_ticks")).longValue()>0,"reader start ticks");
 }
 static void displays(List<Map<String,Object>>ds){
  need(ds!=null&&ds.size()==3,"three exact identity reads");
  int[] ids={0,1,1059};String[] physical={"local:4630947043778501779","local:4630947043778501780"};
  for(int i=0;i<3;i++){Map<String,Object>d=ds.get(i);
   need(d.keySet().equals(new LinkedHashSet<String>(Arrays.asList(FIELDS))),"complete display fields");
   need(integer(d,"displayId")==ids[i],"display id/order");
   if(i<2)need(integer(d,"type")==1&&integer(d,"displayGroupId")==i&&physical[i].equals(d.get("uniqueId")),"physical identity");
   else need(integer(d,"type")==5&&integer(d,"displayGroupId")==2&&integer(d,"ownerUid")==0
    &&"com.android.shell".equals(d.get("ownerPackageName"))&&UNIQUE.equals(d.get("uniqueId"))&&NAME.equals(d.get("name"))
    &&integer(d,"flags")==7040&&integer(d,"removeMode")==1,"original VD1059 identity and DisplayInfo mode");
  }
 }
 static void run(Source s,long deadline,Map<String,Object>out)throws Exception{
  long began=s.now();need(deadline>began&&deadline-began<=MAX_MS,"bounded absolute deadline");
  out.put("started_elapsed_ms",began);out.put("deadline_elapsed_ms",deadline);out.put("phase","identity_before");
  Map<String,Object>ib=s.identity();out.put("identity_before",ib);identity(ib);
  List<Map<String,Object>>before=s.displays();out.put("displays_before",before);displays(before);
  need(s.now()<deadline,"deadline before getter");out.put("phase","framework_constants");
  int destroy=s.destroy(),move=s.move();out.put("wm_destroy_constant",destroy);out.put("wm_move_to_primary_constant",move);
  need(destroy==2&&move==1,"actual WindowManager enum differs");out.put("phase","effective_mode_getter");
  out.put("effective_query_attempted",true);int actual=s.mode();out.put("effective_query_returned",true);
  out.put("effective_remove_content_mode",actual);out.put("phase","identity_after");
  List<Map<String,Object>>after=s.displays();out.put("displays_after",after);
  Map<String,Object>ia=s.identity();out.put("identity_after",ia);displays(after);identity(ia);
  need(ib.equals(ia),"reader hardware boot identity changed");need(before.equals(after),"display identity changed during getter");
  need(s.now()<deadline,"deadline after getter");need(actual==destroy,"effective WM mode is not DESTROY");
  out.put("phase","same_identity_effective_destroy_observed");out.put("passed",true);
 }
 private Vd1059Contract(){}
}
