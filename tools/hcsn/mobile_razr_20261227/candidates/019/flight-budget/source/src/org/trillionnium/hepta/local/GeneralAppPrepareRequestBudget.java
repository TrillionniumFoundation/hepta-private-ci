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
}
