package android.os;
/** HOST-only deterministic clock; never packaged in the application. */
public final class SystemClock {
    public static long value;
    public static long elapsedRealtime() { return value; }
    public static long uptimeMillis() { return value; }
}
