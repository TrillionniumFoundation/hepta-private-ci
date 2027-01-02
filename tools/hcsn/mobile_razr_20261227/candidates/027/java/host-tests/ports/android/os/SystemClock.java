package android.os;
/** HOST TEST PORT ONLY. This is neither Android BOOTTIME nor a suspend test. */
public final class SystemClock {
    private SystemClock(){}
    private static final long START=System.nanoTime();
    public static long elapsedRealtimeNanos(){return System.nanoTime()-START;}
    public static long elapsedRealtime(){return elapsedRealtimeNanos()/1000000L;}
}
