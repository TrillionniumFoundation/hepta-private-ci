package org.trillionnium.hepta.local;
/** Explicit HOST currentness and I/O ports. Never packaged for Android. */
public final class InitialReadyHostPorts {
 public static boolean current=true,active=true;public static int currentCalls,activeCalls,originalReads;
 public static void reset(){current=true;active=true;currentCalls=activeCalls=originalReads=0;}
 public static void current(Object p){currentCalls++;if(!current)throw new IllegalStateException("HOST_CURRENT_REFUSED");}
 public static void active(Object r,Object p){activeCalls++;if(!active)throw new IllegalStateException("HOST_ACTIVE_REFUSED");}
 public static String originalRead(){originalReads++;return "WAITING";}
}
