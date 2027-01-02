package android.os;
/** HOST-only platform clock; excluded from candidate JAR. */
public final class SystemClock { public static volatile long now=1000; public static long elapsedRealtime(){return now;} }
