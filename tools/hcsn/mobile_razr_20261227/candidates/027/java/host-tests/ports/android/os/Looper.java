package android.os;
/** HOST TEST PORT ONLY. Used to prove numerical methods refuse the designated UI thread. */
public final class Looper {
    private static final Looper MAIN=new Looper();
    private static volatile Thread mainThread;
    private Looper(){}
    public static void designateCurrentThreadForHostTest(){
        if(mainThread!=null)throw new IllegalStateException("HOST main thread already designated");
        mainThread=Thread.currentThread();
    }
    public static Looper getMainLooper(){return MAIN;}
    public static Looper myLooper(){return Thread.currentThread()==mainThread?MAIN:null;}
}
