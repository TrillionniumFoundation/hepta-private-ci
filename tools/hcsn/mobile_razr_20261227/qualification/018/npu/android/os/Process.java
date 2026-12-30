package android.os;
/** HOST-only platform identity; excluded from candidate JAR. */
public final class Process { public static int myUid(){return 10481;} public static int myPid(){return 12345;} public static int myTid(){return (int)Thread.currentThread().getId()+1000;} }
