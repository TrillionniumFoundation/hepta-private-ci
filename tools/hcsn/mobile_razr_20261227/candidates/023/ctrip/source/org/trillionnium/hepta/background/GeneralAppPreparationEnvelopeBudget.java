package org.trillionnium.hepta.background;

/** Limits only for new authenticated runtime-handoff preparations.
 * No existing deadline, read freshness, monitor, owner-expiry or cleanup reserve changes. */
public final class GeneralAppPreparationEnvelopeBudget {
    public static final long ORIGINAL_PREPARATION_MS=21500L;
    public static final long RUNTIME_PREPARATION_MS=30000L;
    public static final long RUNTIME_FIRST_MS=18000L;
    private GeneralAppPreparationEnvelopeBudget() { }
    public static long maximumPreparationMillis(String packageName,boolean runtimeHandoff) {
        return runtimeHandoff&&"ctrip.android.view".equals(packageName)
                ?RUNTIME_PREPARATION_MS:ORIGINAL_PREPARATION_MS;
    }
    public static long latestStartedMillis(String packageName,boolean runtimeHandoff) {
        return Long.MAX_VALUE-maximumPreparationMillis(packageName,runtimeHandoff);
    }
    /** Same exact owned target in a retired original record; never new authority. */
    public static long recoveryMaximumMillis(ProfileInstallation target,boolean runtimeHandoff) {
        return runtimeHandoff&&target instanceof ProfileTarget&&target.profile.userId==10
                ?"ctrip.android.view".equals(target.packageName)?RUNTIME_PREPARATION_MS:ORIGINAL_PREPARATION_MS
                :ORIGINAL_PREPARATION_MS;
    }
}
