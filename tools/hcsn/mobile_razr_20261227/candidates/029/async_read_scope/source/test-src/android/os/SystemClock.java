package android.os;
/** Deterministic HOST fixture clock; never a production payload. */
public final class SystemClock {
  public static volatile long now=1000;
  public static long elapsedRealtime(){return now;}
  public static long uptimeMillis(){return now;}
}
