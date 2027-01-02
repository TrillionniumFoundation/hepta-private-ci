package org.trillionnium.hepta.background;
import java.util.concurrent.*;import java.util.concurrent.atomic.*;
/** Reproduce the pinned actual031 missing-task-owner refusal, with no device I/O. */
public final class ExplicitUnlaunchedBaseline032 extends ExplicitUnlaunchedTestBase032{
 public static void main(String[] args)throws Exception{
  Setup s=new Setup();s.request.authenticate(s.config,UID,s.clock.now);
  BackgroundDisplayBroker b=(BackgroundDisplayBroker)U.allocateInstance(BackgroundDisplayBroker.class);
  ProfileDisplayCustody custody=new ProfileDisplayCustody();custody.beforeCreate();custody.unresolved();
  PublicOwnGroupSurfaceRetirement surface=new PublicOwnGroupSurfaceRetirement();surface.request(BEGAN-10);
  surface.run(new PublicOwnGroupSurfaceRetirement.OwnedSurface(){
   public String prepare(){return "FROZEN_FRAMEWORK_IDENTITY";}
   public void detach(PublicOwnGroupSurfaceRetirement.ApiEntry entry){entry.beforeCall();}
  },()->BEGAN-9);
  set(b,"config",s.config);set(b,"dispatchGate",new Object());set(b,"publicAdmissionRetired",new AtomicBoolean(true));
  set(b,"closing",new AtomicBoolean(true));set(b,"cleanupDone",new CountDownLatch(0));set(b,"publicSurfaceRetirement",surface);
  set(b,"retainedReadDeadline",new ThreadLocal<Long>());set(b,"profileCustody",custody);set(b,"retainedWatchdogHoldPublished",true);android.os.SystemClock.now=BEGAN;
  try{call(b,"cleanupRetainedProfile",new Class<?>[]{long.class},s.request.deadline);throw new AssertionError("old no-owner cleanup admitted");}
  catch(java.io.IOException e){check("RETAINED_CLEANUP_ORIGINAL_CUSTODY_UNAVAILABLE".equals(e.getMessage()),"actual031_no_ProfileOwnedTask_refusal");}
  check(custody.retain()&&custody.unknownRetained()&&!custody.known(),"old_live_custody_preserved");report("actual031-baseline");
 }
}
