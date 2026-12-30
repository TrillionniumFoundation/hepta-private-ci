package android.os;
/** HOST-only UI identity; excluded from candidate JAR. */
public final class Looper { private static final Looper MAIN=new Looper(); public static volatile boolean onMain; public static Looper getMainLooper(){return MAIN;} public static Looper myLooper(){return onMain?MAIN:null;} }
