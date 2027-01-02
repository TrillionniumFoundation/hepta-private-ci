package android.util;
public final class Log {
 public static int warnings;public static boolean fail;
 public static int w(String tag,String message,Throwable error){warnings++;if(fail)throw new IllegalStateException("HOST_LOG_UNAVAILABLE");return 0;}
}
