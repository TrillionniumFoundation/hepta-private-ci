package android.os;
/** HOST-only monotonic clock. Not packaged into a candidate or APK. */
public final class SystemClock {public static long now=1000;public static long elapsedRealtime(){return now;}public static long uptimeMillis(){return now;}}
