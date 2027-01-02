package org.trillionnium.hepta.background;
import java.lang.reflect.*;import java.util.*;import java.util.function.LongSupplier;
import android.os.SystemClock;import sun.misc.Unsafe;
/** Host framework fixtures; none are production donor entries. */
class CurrentHistoryTestBase {
 static int checks,refusals;static List<String> names=new ArrayList<>();
 interface Action{void run()throws Exception;}
 static void check(boolean v,String n){checks++;if(!v)throw new AssertionError(n);names.add(n);}
 static void reject(String n,Action a)throws Exception{try{a.run();throw new AssertionError("accepted "+n);}catch(Throwable t){if(t instanceof AssertionError)throw (AssertionError)t;if(t instanceof LinkageError)throw (LinkageError)t;checks++;refusals++;names.add(n+":"+t.getClass().getSimpleName());}}
 static Object invoke(Object o,Class<?> c,String n,Class<?>[] ts,Object...args)throws Exception{try{Method m=c.getDeclaredMethod(n,ts);m.setAccessible(true);return m.invoke(o,args);}catch(InvocationTargetException e){Throwable t=e.getTargetException();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw e;}}
 static final Unsafe U;
 static{try{Field f=Unsafe.class.getDeclaredField("theUnsafe");f.setAccessible(true);U=(Unsafe)f.get(null);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
 static void set(Object o,Class<?> c,String n,Object v)throws Exception{Field f=c.getDeclaredField(n);f.setAccessible(true);f.set(o,v);}
 static Object get(Object o,Class<?> c,String n)throws Exception{Field f=c.getDeclaredField(n);f.setAccessible(true);return f.get(o);}
 static String repeat(char c){char[] a=new char[64];Arrays.fill(a,c);return new String(a);}
 static ProfileTarget target(){return new ProfileTarget(new ProfileIdentity(10,10,0,ProfileIdentity.MANAGED),1010367,"ctrip.android.view","ctrip.android.view/ctrip.android.Main",1,Collections.singletonMap("base",repeat('a')),Collections.singleton(repeat('b')));}
 static ProfileTaskPolicy.Activity activity(ProfileInstallation t){return new ProfileTaskPolicy.Activity(t.packageName,t.component,t.fullUid,0,0,0,1,true,true,true,null,null,"/host/base.apk",t.packageName);}
 static android.os.IBinder binder(){return (android.os.IBinder)Proxy.newProxyInstance(CurrentHistoryTestBase.class.getClassLoader(),new Class<?>[]{android.os.IBinder.class},(p,m,a)->{
  if(m.getName().equals("hashCode"))return System.identityHashCode(p);if(m.getName().equals("equals"))return p==a[0];if(m.getName().equals("toString"))return "HOST_BINDER";if(m.getReturnType()==boolean.class)return true;if(m.getReturnType()==int.class)return 0;return null;});}
 public static final class Row{
  public int taskId=1,displayId=0,userId=0,numActivities=0,effectiveUid=10001,parentTaskId=-1;
  public boolean visible=false,isRunning=false,isVisible=false,isFocused=false,isVisibleRequested=false;
  public int[] childTaskIds=new int[0],childTaskUserIds=new int[0];public String[] childTaskNames=new String[0];
  public android.graphics.Rect[] childTaskBounds=new android.graphics.Rect[0];
  public android.content.ComponentName baseActivity=null,topActivity=null,realActivity=null,origActivity=null;
  public android.content.Intent baseIntent=null;public List<Object> launchCookies=new ArrayList<>();
  public android.window.WindowContainerToken token=new android.window.WindowContainerToken(binder());
 }
 public static final class Atm implements android.app.IActivityTaskManager{
  public int reads;public long cost;public List<Object> rows=new ArrayList<>(Collections.singletonList(new Row()));
  public List<?> getAllRootTaskInfos(){reads++;SystemClock.now+=cost;return rows;}
 }
 static final String RAW="ACTIVITY MANAGER RECENT TASKS (dumpsys activity recents)\nmRecentsUid=1000\nmRecentsComponent=host\nmFreezeTaskListReordering=false\nmFreezeTaskListReorderingPendingTimeout=false\n";
 static ProfileTaskPlatform platform(Atm atm,long[] bound,boolean pub)throws Exception{
  ProfileTaskPlatform p=(ProfileTaskPlatform)U.allocateInstance(ProfileTaskPlatform.class);ProfileTarget t=target();
  ProfilePackages.configured=new ProfilePackages.Readback(t,activity(t));ProfilePackages.reads=0;ProfilePackages.cost=0;BoundedFrameworkDump.reads=0;BoundedFrameworkDump.raw=RAW;android.app.ActivityManager.service=()->binder();
  set(p,ProfileTaskPlatform.class,"activityTasks",atm);set(p,ProfileTaskPlatform.class,"expected",t);set(p,ProfileTaskPlatform.class,"packages",new ProfilePackages());
  set(p,ProfileTaskPlatform.class,"deadline",(LongSupplier)()->bound[0]);set(p,ProfileTaskPlatform.class,"publicForeground",pub);return p;
 }
 static BackgroundTaskOrganizer.PublicTaskRead factory(Atm atm,long began,long original,long[] bound)throws Exception{
  return (BackgroundTaskOrganizer.PublicTaskRead)invoke(null,BackgroundTaskOrganizer.class,"currentHistoryTaskRead",new Class<?>[]{Object.class,long.class,long.class,LongSupplier.class},atm,began,original,(LongSupplier)()->bound[0]);
 }
 static Object open(ProfileTaskPlatform p,long began,long original)throws Exception{return invoke(p,ProfileTaskPlatform.class,"openCurrentHistoryRead",new Class<?>[]{long.class,long.class},began,original);}
 static ProfileTaskPolicy.Snapshot claim(Object r)throws Exception{return (ProfileTaskPolicy.Snapshot)invoke(r,r.getClass(),"snapshot",new Class<?>[0]);}
 static void close(Object r)throws Exception{((AutoCloseable)r).close();}
 static BackgroundTaskOrganizer.PublicTaskRead prefixOwner(ProfileTaskPolicy.Snapshot s)throws Exception{
  Object x=get(s,ProfileTaskPolicy.Snapshot.class,"retainedReader");for(Field f:x.getClass().getDeclaredFields()){f.setAccessible(true);Object v=f.get(x);if(v instanceof BackgroundTaskOrganizer.PublicTaskRead)return (BackgroundTaskOrganizer.PublicTaskRead)v;}return null;
 }
 static BackgroundTaskOrganizer.PublicTaskRead.RetiredPrefix prefix(BackgroundTaskOrganizer.PublicTaskRead r,long began)throws Exception{
  return (BackgroundTaskOrganizer.PublicTaskRead.RetiredPrefix)invoke(r,BackgroundTaskOrganizer.PublicTaskRead.class,"claimRetiredPrefix",new Class<?>[]{long.class},began);
 }
 static PublicOwnGroupPhysicalFence.RecentCensus census(String raw)throws Exception{
  PublicOwnGroupPhysicalFence.RecentCensus c=(PublicOwnGroupPhysicalFence.RecentCensus)U.allocateInstance(PublicOwnGroupPhysicalFence.RecentCensus.class);
  set(c,PublicOwnGroupPhysicalFence.RecentCensus.class,"rawSha256",ProfileIdentity.sha(raw));return c;
 }
 static PublicRetiredForeignObservation.CurrentParser parser(String raw){return new PublicRetiredForeignObservation.CurrentParser(){
  public PublicOwnGroupPhysicalFence.RecentCensus parse(String unused){throw new AssertionError("unexpected parse");}
  public String originalRecents(PublicOwnGroupPhysicalFence.RecentCensus o){return raw;}
 };}
 static Throwable otherThread(Action a)throws Exception{Throwable[] t={null};Thread x=new Thread(()->{try{a.run();}catch(Throwable e){t[0]=e;}});x.start();x.join();return t[0];}
}
