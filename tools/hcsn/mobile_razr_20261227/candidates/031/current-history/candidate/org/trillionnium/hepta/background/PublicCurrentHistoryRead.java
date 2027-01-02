package org.trillionnium.hepta.background;

/**
 * One lexical current-history census. Its Binder prefix and first raw Recents
 * belong to the same existing 1500 ms interval. This object contains no cached
 * history, input capability, cleanup authority, or replacement deadline.
 */
final class PublicCurrentHistoryRead implements AutoCloseable {
    private final BackgroundTaskOrganizer.PublicTaskRead read;
    private final ProfileTaskPolicy.Snapshot value;
    private final Thread owner=Thread.currentThread();
    private boolean claimed,closed;
    PublicCurrentHistoryRead(BackgroundTaskOrganizer.PublicTaskRead read,
            ProfileTaskPolicy.Snapshot value,long began,long deadline)throws Exception{
        ProfileTaskPolicy.need(read!=null&&value!=null&&read.started==began
                &&read.monitorScope()==null&&read.deadline()<=deadline,
                "PROFILE_CURRENT_HISTORY_PREFIX_BINDING");
        read.locations();
        this.read=read;this.value=value;
    }
    static PublicCurrentHistoryRead open(ProfileOwnedTask.Platform platform,
            long began,long deadline)throws Exception{
        if(!(platform instanceof ProfileTaskPlatform))return null;
        return ((ProfileTaskPlatform)platform).openCurrentHistoryRead(began,deadline);
    }
    ProfileTaskPolicy.Snapshot snapshot()throws Exception{
        ProfileTaskPolicy.need(Thread.currentThread()==owner&&!closed&&!claimed,
                "PROFILE_CURRENT_HISTORY_PREFIX_REPLAY");
        read.locations();
        claimed=true;
        return value;
    }
    @Override public void close(){
        if(Thread.currentThread()!=owner||closed)
            throw new IllegalStateException("PROFILE_CURRENT_HISTORY_PREFIX_RETIRED");
        closed=true;read.close();
    }
}
