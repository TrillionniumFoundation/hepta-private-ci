package org.trillionnium.hepta.local;

/** Budget allocation for a newly constructed, authenticated preparation request. */
final class GeneralAppPrepareRequestBudget {
    static final long ORIGINAL_PREPARE_CAP_MS = 9500L;
    static final long FLIGHT_PREPARE_CAP_MS = 12000L;
    static final long FOLLOW_UP_RESERVE_MS = 6000L;
    static final long ORIGINAL_SOCKET_CEILING_MS = 10000L;
    static final long ORIGINAL_SOCKET_MARGIN_MS = 500L;

    private GeneralAppPrepareRequestBudget() { }

    private static boolean flight(String packageName, int userId) {
        return userId == 10 && "ctrip.android.view".equals(packageName);
    }

    static long firstRequestCeilingMillis(String packageName, int userId) {
        return flight(packageName, userId) ? FLIGHT_PREPARE_CAP_MS : ORIGINAL_PREPARE_CAP_MS;
    }

    static long prepareCapMillis(String packageName, int userId, long now,
            long preparationDeadline, long resourceExpires) {
        if (!flight(packageName, userId)) return ORIGINAL_PREPARE_CAP_MS;
        long outerDeadline = Math.min(preparationDeadline, resourceExpires);
        if (now < 0 || outerDeadline <= now
                || outerDeadline - now <= FOLLOW_UP_RESERVE_MS) {
            throw new IllegalStateException("GENERAL_PERMISSION_PREPARE_FOLLOW_UP_RESERVE");
        }
        return Math.min(FLIGHT_PREPARE_CAP_MS,
                outerDeadline - now - FOLLOW_UP_RESERVE_MS);
    }

    static long socketCeilingMillis(String operation, String packageName, int userId) {
        return "prepare".equals(operation) && flight(packageName, userId)
                ? FLIGHT_PREPARE_CAP_MS + ORIGINAL_SOCKET_MARGIN_MS
                : ORIGINAL_SOCKET_CEILING_MS;
    }

    /** Immutable envelope for a newly constructed owned runtime preparation. */
    static long preparationDeadlineMillis(long now,long workDeadline,GeneralAppResource resource,boolean runtimeHandoff) {
        if(resource==null)throw new IllegalStateException("GENERAL_PERMISSION_RESOURCE_REQUIRED");
        org.trillionnium.hepta.background.ProfileInstallation target=resource.target();
        if(!runtimeHandoff||!(target instanceof org.trillionnium.hepta.background.ProfileTarget)
                ||!flight(target.packageName,target.profile.userId))
            return GeneralAppPermissionPreparation.preparationDeadline(now,workDeadline);
        long maximum=org.trillionnium.hepta.background.GeneralAppPreparationEnvelopeBudget
                .maximumPreparationMillis(target.packageName,true);
        if(now<0||now>Long.MAX_VALUE-maximum||workDeadline<=now)
            throw new IllegalStateException("GENERAL_PERMISSION_PREPARATION_CLOCK");
        return Math.min(workDeadline,now+maximum);
    }
    static long firstRequestCeilingMillis(String packageName,int userId,boolean runtimeHandoff) {
        return runtimeHandoff&&flight(packageName,userId)
                ?org.trillionnium.hepta.background.GeneralAppPreparationEnvelopeBudget.RUNTIME_FIRST_MS
                :firstRequestCeilingMillis(packageName,userId);
    }
    static long prepareCapMillis(String packageName,int userId,long now,long preparationDeadline,
            long resourceExpires,boolean runtimeHandoff) {
        if(!runtimeHandoff||!flight(packageName,userId))
            return prepareCapMillis(packageName,userId,now,preparationDeadline,resourceExpires);
        long outerDeadline=Math.min(preparationDeadline,resourceExpires);
        if(now<0||outerDeadline<=now||outerDeadline-now<=FOLLOW_UP_RESERVE_MS)
            throw new IllegalStateException("GENERAL_PERMISSION_PREPARE_FOLLOW_UP_RESERVE");
        return Math.min(firstRequestCeilingMillis(packageName,userId,true),outerDeadline-now-FOLLOW_UP_RESERVE_MS);
    }
    static long socketCeilingMillis(String operation,String packageName,int userId,boolean runtimeHandoff) {
        return "prepare".equals(operation)&&runtimeHandoff&&flight(packageName,userId)
                ?firstRequestCeilingMillis(packageName,userId,true)+ORIGINAL_SOCKET_MARGIN_MS
                :socketCeilingMillis(operation,packageName,userId);
    }
}
