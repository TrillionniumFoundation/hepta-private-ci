package org.trillionnium.hepta.local;
import java.lang.reflect.*;
import org.json.*;
import org.trillionnium.hepta.background.*;
public final class RecoveredPresentationRegression {
 static final JSONArray checks=new JSONArray();
 static void check(String n,boolean b)throws Exception{checks.put(new JSONObject().put("name",n).put("pass",b));if(!b)throw new AssertionError(n);}
 static Object alloc(Class<?> c)throws Exception{return NotallyViewportRegression.allocate(c);}
 static void set(Object o,String n,Object v)throws Exception{for(Class<?> c=o.getClass();c!=null;c=c.getSuperclass())try{Field f=c.getDeclaredField(n);f.setAccessible(true);f.set(o,v);return;}catch(NoSuchFieldException ignored){}throw new NoSuchFieldException(n);}
 static String field(Object o,String n)throws Exception{Field f=o.getClass().getDeclaredField(n);f.setAccessible(true);return(String)f.get(o);}
 public static void main(String[] args)throws Exception {
  String old=GeneralAppRecoveredPresentation.PREVIOUS_UNKNOWN,known=GeneralAppRecoveredPresentation.CURRENT_VERIFIED;
  String error="NOTALLY_WORKFLOW_STOPPED_SocketTimeoutException",original=old+"\n"+error;
  String fresh=GeneralAppRecoveredPresentation.originalForCurrentRecovery(original,known);
  check("known suppresses only superseded warning",!fresh.contains(old)&&fresh.endsWith("\n"+error));
  check("unknown preserves original",original.equals(GeneralAppRecoveredPresentation.originalForCurrentRecovery(original,"所选应用任务退出尚未确认。")));
  check("in-progress preserves original",original.equals(GeneralAppRecoveredPresentation.originalForCurrentRecovery(original,"正在核验")));
  check("only exact known terminal selects rendering",original.equals(GeneralAppRecoveredPresentation.originalForCurrentRecovery(original,known+" extra")));
  check("unrelated original unchanged","other\nreason".equals(GeneralAppRecoveredPresentation.originalForCurrentRecovery("other\nreason",known)));
  check("warning inside error body retained",("failure\n"+original).equals(GeneralAppRecoveredPresentation.originalForCurrentRecovery("failure\n"+original,known)));
  check("null remains null",GeneralAppRecoveredPresentation.originalForCurrentRecovery(null,known)==null);
  GeneralAppSession.Run run=(GeneralAppSession.Run)alloc(GeneralAppSession.Run.class);set(run,"finishedPresentation",original);
  GeneralAppContract.Lease lease=(GeneralAppContract.Lease)alloc(GeneralAppContract.Lease.class);set(lease,"task","fixture-original-task");
  ProfileInstallation target=(ProfileInstallation)alloc(ProfileTarget.class);set(target,"packageName","com.philkes.notallyx");set(lease,"target",target);
  GeneralAppTarget choice=(GeneralAppTarget)alloc(GeneralAppTarget.class);set(choice,"label","fixture");set(lease,"choice",choice);
  Class<?> permitClass=Class.forName("org.trillionnium.hepta.local.GeneralAppSession$RecoveryPermit");Object permit=alloc(permitClass);set(permit,"lease",lease);
  Class<?> opClass=Class.forName("org.trillionnium.hepta.local.GeneralAppSession$1");Object op=alloc(opClass);set(op,"val$completed",run);set(op,"val$permit",permit);
  Method present=opClass.getDeclaredMethod("present",String.class);present.setAccessible(true);
  String actual=(String)present.invoke(op,known);
  check("actual present uses current verified conclusion",actual.contains(known)&&!actual.contains(old));
  check("actual present retains business error",actual.contains(error));
  check("actual original finishedPresentation immutable",original.equals(field(run,"finishedPresentation")));
  String pending=(String)present.invoke(op,"所选应用任务退出尚未确认。");
  check("actual unknown still exposes old warning",pending.contains(old)&&pending.contains(error));
  set(op,"val$completed",null);String noPrior=(String)present.invoke(op,known);
  check("actual no-completed branch unchanged",noPrior.contains(known)&&!noPrior.contains(error));
  System.out.println(new JSONObject().put("pass",true).put("checks",checks).put("production_class_source",GeneralAppRecoveredPresentation.class.getProtectionDomain().getCodeSource().getLocation().toString()).put("operation_class_source",opClass.getProtectionDomain().getCodeSource().getLocation().toString()).put("original_business_outcome_changed",false));
 }
}
