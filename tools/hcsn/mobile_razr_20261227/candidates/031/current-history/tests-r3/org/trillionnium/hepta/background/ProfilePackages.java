package org.trillionnium.hepta.background;
final class ProfilePackages {
 static Readback configured; static int reads; static long cost;
 static final class Readback { final ProfileInstallation target;final ProfileTaskPolicy.Activity activity;Readback(ProfileInstallation t,ProfileTaskPolicy.Activity a){target=t;activity=a;} }
 Readback readBound(ProfileInstallation expected,boolean ready,long deadline)throws Exception{
  reads++;android.os.SystemClock.now+=cost;
  if(android.os.SystemClock.now>=deadline)throw new IllegalArgumentException("HOST_PM_DEADLINE");
  return configured;
 }
}