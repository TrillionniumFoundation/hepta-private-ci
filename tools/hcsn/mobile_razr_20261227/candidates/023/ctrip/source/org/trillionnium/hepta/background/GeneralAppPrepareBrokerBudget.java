package org.trillionnium.hepta.background;

/** First authenticated Ctrip preparation only; no business or input authority. */
public final class GeneralAppPrepareBrokerBudget {
    private static final long PREPARE_MAX_MS = 12000L;
    private static final long FOLLOWUP_RESERVE_MS = 6000L;

    private GeneralAppPrepareBrokerBudget() { }

    static boolean eligible(BrokerProtocol.Request request, BrokerProtocol.Config config) {
        return request != null && config != null && config.generalAppLease
                && config.publicOwnGroupScope != null
                && config.profileTarget instanceof ProfileTarget
                && config.profileTarget.profile.userId == 10
                && "ctrip.android.view".equals(config.profileTarget.packageName)
                && "prepare".equals(request.operation)
                && "ctrip.android.view".equals(request.packageName)
                && request.generalPermission != null
                && "prepare".equals(request.generalPermission.operation)
                && "ctrip.android.view".equals(request.generalPermission.packageName);
    }

    /** The original BrokerState still admits only its first unlaunched request. */
    public static boolean includeFirstPrepare(boolean original, BrokerProtocol.Request request,
                                              BrokerProtocol.Config config) {
        return original || eligible(request, config);
    }

    /** Runs after every original first-request clock/lease/deadline check. */
    public static void requirePrepareBudget(BrokerProtocol.Request request,
                                            BrokerProtocol.Config config,
                                            long now, long expires) throws BrokerProtocol.Refusal {
        if (!"prepare".equals(request.operation)) return;
        if (!eligible(request, config)) throw new BrokerProtocol.Refusal("GENERAL_PREPARE_BUDGET_DOMAIN");
        GeneralAppPermissionRequest permission = request.generalPermission;
        if (now < permission.started || permission.deadline != request.deadline
                || permission.preparationDeadline <= permission.started
                || permission.preparationDeadline - permission.started > GeneralAppPreparationEnvelopeBudget.maximumPreparationMillis(permission.packageName, permission.runtimeHandoff)) {
            throw new BrokerProtocol.Refusal("GENERAL_PREPARE_BUDGET_IDENTITY");
        }
        if (request.deadline <= now) throw new BrokerProtocol.Refusal("REQUEST_EXPIRED");
        if (request.deadline - now > (permission.runtimeHandoff ? GeneralAppPreparationEnvelopeBudget.RUNTIME_FIRST_MS : PREPARE_MAX_MS)) {
            throw new BrokerProtocol.Refusal("REQUEST_DEADLINE_TOO_LONG");
        }
        long outer = Math.min(permission.preparationDeadline, expires);
        if (outer <= now || outer - now <= FOLLOWUP_RESERVE_MS
                || request.deadline > outer - FOLLOWUP_RESERVE_MS) {
            throw new BrokerProtocol.Refusal("GENERAL_PREPARE_FOLLOWUP_RESERVE");
        }
    }
}
