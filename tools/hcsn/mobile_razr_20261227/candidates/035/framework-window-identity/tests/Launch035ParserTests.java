import java.lang.reflect.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
public final class Launch035ParserTests {
 interface Action {void run() throws Exception;}
 static Class<?> type; static Method displays,windows,observe; static int checks=0,refusals=0;
 static Object field(Object x,String name)throws Exception{Field f=x.getClass().getDeclaredField(name);f.setAccessible(true);return f.get(x);}
 static Object call(Method m,Object... args)throws Exception{
  try{return m.invoke(null,args);}catch(InvocationTargetException e){Throwable c=e.getCause();if(c instanceof Exception)throw(Exception)c;throw new AssertionError(c);}
 }
 static void need(boolean v,String message){if(!v)throw new AssertionError(message);}
 static void pass(String name,Action a)throws Exception{a.run();checks++;System.out.println("PASS|"+name);}
 static void refuse(String name,String expected,Action a)throws Exception{
  try{a.run();throw new AssertionError("accepted "+name);}catch(Exception e){
   need(e.getClass().getName().equals("org.trillionnium.hepta.background.ProfileTaskPolicy$Refusal"),"wrong class "+e);
   need(expected.equals(e.getMessage()),"wrong refusal "+name+" "+e.getMessage());
  }checks++;refusals++;System.out.println("REFUSE|"+name+"|"+expected);
 }
 static String read(String p)throws Exception{return new String(Files.readAllBytes(Paths.get(p)),StandardCharsets.UTF_8);}
 static Object parsed(String d,String w)throws Exception{Map<?,?> ids=(Map<?,?>)call(displays,d);return call(windows,w,ids.keySet());}
 static Object observed(String d,String w,String target,String owner)throws Exception{
  return call(observe,d,w,Collections.emptyMap(),Collections.emptyMap(),1010490,target,10481,owner);
 }
 static String mutate(String w,String before,String after){need(w.contains(before),"fixture source missing");return w.replace(before,after);}
 public static void main(String[] a)throws Exception{
  need(a.length==7,"mode and three actual input pairs required");
  type=Class.forName("org.trillionnium.hepta.background.PublicRetiredForeignWindows");
  displays=type.getDeclaredMethod("displays",String.class);displays.setAccessible(true);
  windows=type.getDeclaredMethod("windows",String.class,Set.class);windows.setAccessible(true);
  observe=type.getDeclaredMethod("observe",String.class,String.class,Map.class,Map.class,int.class,String.class,int.class,String.class);observe.setAccessible(true);
  String d=read(a[1]),w=read(a[2]),fd=read(a[3]),fw=read(a[4]),cd=read(a[5]),cw=read(a[6]);
  final String identity="mOwnerUid=1000 showForAllUsers=false package=android appop=NONE";
  need(w.contains(identity)&&cw.contains(identity)&&!fw.contains(" package=android "),"actual fixture identities changed");
  if("baseline".equals(a[0])){
   refuse("actual N1 creation snapshot","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(cd,cw));
   refuse("actual N1 failed capture","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,w));
  }else{
   need("candidate".equals(a[0]),"unknown mode");
   pass("actual N1 creation snapshot",()->need(((List<?>)field(parsed(cd,cw),"rows")).size()==29,"creation rows"));
   pass("actual N1 failed capture retains every window",()->{
    List<?> rows=(List<?>)field(parsed(d,w),"rows");need(rows.size()==30,"N1 rows");
    Object android=null;for(Object x:rows)if("android".equals(field(x,"pkg"))){need(android==null,"duplicate framework window");android=x;}
    need(android!=null,"framework window absent");
    need(((Integer)field(android,"uid"))==1000&&((Integer)field(android,"ownerUser"))==0&&((Integer)field(android,"showUser"))==0,"framework UID attribution");
    need(((Integer)field(android,"display"))==0&&((Integer)field(android,"task"))==1350,"protected physical framework task changed");
    need("android/com.android.internal.app.ResolverActivity".equals(field(android,"title")),"framework activity changed");
   });
   pass("whole public WM observation on actual N1",()->observed(d,w,"com.philkes.notallyx","org.trillionnium.hepta.local"));
   for(int uid:new int[]{0,1001,10481,101000,1010490}){
    final String bad=mutate(w,identity,identity.replace("mOwnerUid=1000 ","mOwnerUid="+uid+" "));
    refuse("android cannot use UID "+uid,"RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,bad));
   }
   for(String pkg:new String[]{"Android","androidx","system","null","android."}){
    final String bad=mutate(w,identity,identity.replace("package=android ","package="+pkg+" "));
    refuse("unknown single segment or malformed package "+pkg,"RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,bad));
   }
   final String crossUser=mutate(w,"u0 android/com.android.internal.app.ResolverActivity","u10 android/com.android.internal.app.ResolverActivity");
   refuse("framework exception does not cross show user","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,crossUser));
   final String crossDisplay=mutate(w,"mDisplayId=0 taskId=1350 ","mDisplayId=1 taskId=1350 ");
   refuse("framework exception does not cross physical display","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,crossDisplay));
   final String duplicate=mutate(w,"    "+identity+"\n","    "+identity+"\n    "+identity+"\n");
   refuse("duplicate UID package row","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,duplicate));
   final String missing=mutate(w,"    "+identity+"\n","");
   refuse("missing UID package row","RETIRED_FOREIGN_WM_WINDOW_UID_PACKAGE",()->parsed(d,missing));
   final String leading=mutate(w,identity,identity.replace("mOwnerUid=1000 ","mOwnerUid=01000 "));
   refuse("noncanonical numeric UID","RETIRED_FOREIGN_WM_INTEGER_SHAPE",()->parsed(d,leading));
   refuse("framework package cannot become target identity","RETIRED_FOREIGN_WM_REQUEST_IDENTITY",()->observed(d,w,"android","org.trillionnium.hepta.local"));
   refuse("framework package cannot become owner identity","RETIRED_FOREIGN_WM_REQUEST_IDENTITY",()->observed(d,w,"com.philkes.notallyx","android"));
  }
  pass("fresh actual snapshot retains 31 windows",()->need(((List<?>)field(parsed(fd,fw),"rows")).size()==31,"fresh rows"));
  Object clean=observed(fd,fw,"com.philkes.notallyx","org.trillionnium.hepta.local");
  System.out.println("FRESH_IDENTITY|"+field(clean,"identity"));
  System.out.println("RESULT|"+checks+"|"+refusals+"|phone_operations=0|fixture_authority=false");
 }
}
