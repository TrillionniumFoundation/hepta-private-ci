package android.os;
public final class SystemClock {
    public static volatile long now;
    public static long elapsedRealtime(){return now;}
    public static long uptimeMillis(){return now;}
    public static long elapsedRealtimeNanos(){return now*1000000L;}
    public static void sleep(long value){now+=value;}
}
