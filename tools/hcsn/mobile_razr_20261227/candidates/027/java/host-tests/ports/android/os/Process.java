package android.os;
/** HOST TEST PORT ONLY. UID and TID are explicit test identities, not Android identities. */
public final class Process {
    private Process(){}
    public static int myUid(){return 10000;}
    public static int myPid(){return Math.toIntExact(java.lang.ProcessHandle.current().pid());}
    @SuppressWarnings("deprecation")
    public static int myTid(){return Math.toIntExact(Thread.currentThread().getId());}
}
