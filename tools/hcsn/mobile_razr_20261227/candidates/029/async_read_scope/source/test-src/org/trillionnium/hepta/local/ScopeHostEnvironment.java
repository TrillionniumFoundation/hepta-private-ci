package org.trillionnium.hepta.local;
/** Unchanged Android/platform boundaries mocked only for the thread regression. */
public final class ScopeHostEnvironment {
  public static volatile boolean runLive=true,gateReady=true;
  public static String raw;
  public static void requireRun(){if(!runLive)throw new IllegalStateException("FIXTURE_RUN_RETIRED");}
  public static void requireGate(){if(!gateReady)throw new IllegalStateException("FIXTURE_GATE_REVOKED");}
  public static void requireRaw(String value){if(!java.util.Objects.equals(raw,value))throw new IllegalStateException("FIXTURE_ORIGINAL_RAW_CHANGED");}
}
