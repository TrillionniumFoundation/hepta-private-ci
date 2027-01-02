package org.trillionnium.hepta.background;
import java.util.*;import java.util.function.LongSupplier;import android.os.SystemClock;
/** Actual merged methods, unchanged prefix/schedule, HOST framework fixtures. */
final class CurrentHistoryPrefixCases extends CurrentHistoryTestBase {
 static void run()throws Exception{
  Atm atm=new Atm();long[] bound={10000};SystemClock.now=1100;
  BackgroundTaskOrganizer.PublicTaskRead r=factory(atm,1000,9000,bound);
  check(r.started==1000&&r.deadline()==2500&&atm.reads==1,"original began and 1500ms cap");
  ProfileTaskPolicy.Snapshot s=r.snapshot(true);check(s.hasRetainedReader()&&s.roots.size()==1,"strict snapshot retains same reader");
  BackgroundTaskOrganizer.PublicTaskRead.RetiredPrefix p=prefix(r,1000);
  check(p.before.size()==1&&p.monitorScope()==null,"same raw Binder prefix without monitor authority");
  check(p.consumeCurrentRecents(parser(RAW),census(RAW),1000)==RAW,"exact original raw Recents");
  reject("Recents single claim",()->p.consumeCurrentRecents(parser(RAW),census(RAW),1000));
  reject("Binder single claim",()->prefix(r,1000));reject("snapshot single projection",()->r.snapshot(true));
  check(otherThread(()->p.requireCurrent())!=null,"prefix foreign thread refused");
  r.close();reject("prefix after close",()->p.requireCurrent());reject("double close",()->r.close());
  SystemClock.now=1000;long[] small={1700};BackgroundTaskOrganizer.PublicTaskRead q=factory(new Atm(),1000,1800,small);
  check(q.deadline()==1700,"shorter current deadline");small[0]=1400;check(q.deadline()==1400,"live deadline shrink");small[0]=2000;check(q.deadline()==1400,"no deadline growth");
  SystemClock.now=1400;reject("exact shorter deadline",()->q.locations());q.close();
  long[] normal={10000};SystemClock.now=2500;Atm expired=new Atm();reject("1500ms equality before Binder",()->factory(expired,1000,9000,normal));check(expired.reads==0,"no I/O for expired interval");
  SystemClock.now=999;reject("clock reversed",()->factory(new Atm(),1000,9000,normal));
  SystemClock.now=1000;reject("negative began",()->factory(new Atm(),-1,9000,normal));
  reject("began overflow",()->factory(new Atm(),Long.MAX_VALUE-1499,Long.MAX_VALUE,normal));
  reject("deadline not future",()->factory(new Atm(),1000,1000,normal));
  reject("missing supplier",()->invoke(null,BackgroundTaskOrganizer.class,"currentHistoryTaskRead",new Class<?>[]{Object.class,long.class,long.class,LongSupplier.class},new Atm(),1000L,9000L,null));
  long[] zero={0};reject("retired supplier",()->factory(new Atm(),1000,9000,zero));
  Atm slow=new Atm();slow.cost=1500;SystemClock.now=1000;reject("Binder elapsed cost not rebased",()->factory(slow,1000,9000,normal));check(slow.reads==1,"slow read not retried");
  SystemClock.now=1000;Atm empty=new Atm();empty.rows.clear();reject("empty complete census",()->factory(empty,1000,9000,normal));
  Atm dup=new Atm();dup.rows.add(new Row());reject("duplicate root",()->factory(dup,1000,9000,normal));
  Atm bad=new Atm();((Row)bad.rows.get(0)).childTaskIds=new int[]{3};reject("incomplete arrays",()->factory(bad,1000,9000,normal));
  SystemClock.now=1000;BackgroundTaskOrganizer.PublicTaskRead wrong=factory(new Atm(),1000,9000,normal);wrong.snapshot(true);reject("prefix began mismatch",()->prefix(wrong,1001));wrong.close();
  SystemClock.now=1000;BackgroundTaskOrganizer.PublicTaskRead mismatch=factory(new Atm(),1000,9000,normal);mismatch.snapshot(true);BackgroundTaskOrganizer.PublicTaskRead.RetiredPrefix mp=prefix(mismatch,1000);
  reject("Recents hash mismatch",()->mp.consumeCurrentRecents(parser(RAW+"changed"),census(RAW),1000));mismatch.close();
  platformCases();scheduleCases();
 }
 static void platformCases()throws Exception{
  SystemClock.now=1000;long[] bound={9000};Atm atm=new Atm();ProfileTaskPlatform p=platform(atm,bound,true);Object opened=open(p,1000,9000);
  check(ProfilePackages.reads==1&&atm.reads==1,"actual PM recheck and one Binder");ProfileTaskPolicy.Snapshot s=claim(opened);
  check(s.launchAffinity(ProfilePackages.configured.target)!=null,"actual current PM affinity");check(prefixOwner(s)!=null,"platform lexical prefix");
  reject("helper snapshot replay",()->claim(opened));check(otherThread(()->close(opened))!=null,"helper wrong thread close refused");
  close(opened);reject("helper after close",()->claim(opened));reject("helper double close",()->close(opened));
  SystemClock.now=1000;Atm slowAtm=new Atm();ProfileTaskPlatform slow=platform(slowAtm,bound,true);ProfilePackages.cost=1500;
  reject("PM cost in original interval",()->open(slow,1000,9000));check(slowAtm.reads==0,"no Binder after expired PM");
  SystemClock.now=1000;Atm changedAtm=new Atm();ProfileTaskPlatform changed=platform(changedAtm,bound,true);
  ProfileTarget other=new ProfileTarget(new ProfileIdentity(10,11,0,ProfileIdentity.MANAGED),1010367,"ctrip.android.view","ctrip.android.view/ctrip.android.Main",1,Collections.singletonMap("base",repeat('c')),Collections.singleton(repeat('b')));
  ProfilePackages.configured=new ProfilePackages.Readback(other,activity(other));
  reject("PM identity mismatch preserved",()->open(changed,1000,9000));check(changedAtm.reads==0,"mismatch no Binder");
  SystemClock.now=1000;ProfileTaskPlatform wrong=platform(new Atm(),bound,true);ProfileTarget target=target();
  ProfilePackages.configured=new ProfilePackages.Readback(target,new ProfileTaskPolicy.Activity(target.packageName,target.component,1010368,0,0,0,1,true,true,true,null,null,"/host/base.apk",target.packageName));
  reject("current affinity UID mismatch",()->open(wrong,1000,9000));
  SystemClock.now=1000;Atm privateAtm=new Atm();ProfileTaskPlatform priv=platform(privateAtm,bound,false);
  check(open(priv,1000,9000)==null&&privateAtm.reads==0&&ProfilePackages.reads==0,"private domain legacy fallback");
 }
 static void scheduleCases()throws Exception{
  List<String> calls=new ArrayList<>();PublicRetiredReadSchedule.Source source=new PublicRetiredReadSchedule.Source(){
   public void requireCurrent(){PublicRetiredForeignObservation.clock(1000,2500,SystemClock.now);}
   public String read(PublicRetiredReadSchedule.Part p){calls.add(p.name());SystemClock.now+=10;return p.name();}
  };
  SystemClock.now=1000;PublicRetiredReadSchedule.capture(source,null);
  check(calls.equals(Arrays.asList("RECENTS","ACTIVITIES","WINDOW_DISPLAYS","WINDOW_DETAILS","RECENTS")),"legacy full five-read order");
  calls.clear();SystemClock.now=1000;PublicRetiredReadSchedule.Texts shared=PublicRetiredReadSchedule.capture(source,RAW);
  check(calls.equals(Arrays.asList("WINDOW_DISPLAYS","WINDOW_DETAILS","ACTIVITIES","RECENTS")),"one redundant dump removed");
  check(shared.recentsBefore==RAW&&shared.recentsAfter.equals("RECENTS")&&shared.activities.equals("ACTIVITIES"),"fresh after activities and recents retained");
  SystemClock.now=2500;reject("schedule original expiry retained",()->PublicRetiredReadSchedule.capture(source,RAW));
  PublicRetiredReadSchedule.Source costed=new PublicRetiredReadSchedule.Source(){
   public void requireCurrent(){PublicRetiredForeignObservation.clock(1000,2500,SystemClock.now);}
   public String read(PublicRetiredReadSchedule.Part p){SystemClock.now+=250;return p.name();}
  };
  SystemClock.now=1300;reject("synthetic same 1500ms budget rejects five repeated reads",()->PublicRetiredReadSchedule.capture(costed,null));
  check(SystemClock.now==2550,"old budget-model deadline exceeded without refresh");
  SystemClock.now=1300;PublicRetiredReadSchedule.Texts timely=PublicRetiredReadSchedule.capture(costed,RAW);
  check(SystemClock.now==2300&&timely.recentsBefore==RAW,"same source costs fit after exact duplicate removal");

 }
}
