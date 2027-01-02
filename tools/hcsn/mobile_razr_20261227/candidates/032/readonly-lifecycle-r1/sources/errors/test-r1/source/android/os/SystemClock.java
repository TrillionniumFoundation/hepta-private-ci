package android.os;
/** HOST clock fixture; all production deadline methods are unchanged in the donor. */
public final class SystemClock {
 public static volatile long now=100000;
 public static long elapsedRealtime(){return now;}
 public static long uptimeMillis(){return now;}
}
