package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import org.trillionnium.hepta.background.GeneralAppBudget;
import org.trillionnium.hepta.background.GeneralAppTaskIntent;

/** Executes r4 for the existing manual UI's single complete request.
 * The fixed zero argument indexes only that existing request. No new approval,
 * candidate, OWNER, budget or permission is created here. */
final class HiaManualOwnerAdmission {
    private HiaManualOwnerAdmission() { }
    private static final String CORE = "{\"functions\":[{\"blocks\":[{\"id\":\"entry\",\"ops\":[{\"args\":[],\"attrs\":{\"value\":0},\"op\":\"const\",\"out\":[{\"name\":\"offset\",\"type\":\"u32\"}]},{\"args\":[\"seed\",\"offset\"],\"attrs\":{},\"op\":\"int.add.wrap\",\"out\":[{\"name\":\"selection\",\"type\":\"u32\"}]}],\"params\":[{\"name\":\"seed\",\"type\":\"u32\"}],\"term\":{\"op\":\"ret\",\"values\":[\"selection\"]}}],\"effects\":[],\"entry\":\"entry\",\"name\":\"choose_budget\",\"params\":[{\"name\":\"seed\",\"type\":\"u32\"}],\"returns\":[\"u32\"]}],\"module\":\"initial_budget_selector\",\"schema\":\"hepta.hia.program.v8\"}";

    static HiaRuntimeTaskAdmission.Prepared prepare(String owner,
            GeneralAppBudget actualUiCeiling, GeneralAppPreferences.Selection selection) {
        GeneralAppTaskIntent request = GeneralAppTaskIntent.parse(owner, actualUiCeiling);
        HiaRuntimeTaskAdmission.Prepared prepared = HiaRuntimeTaskAdmission.prepare(
                CORE.getBytes(StandardCharsets.UTF_8), new String[]{"0"},
                new GeneralAppTaskIntent[]{request}, actualUiCeiling, selection);
        HiaScalarInterpreter.need(prepared.selectedIndex == 0 &&
                prepared.intent.owner.equals(owner) && prepared.intent.sha256.equals(request.sha256),
                "singleton original request changed");
        return prepared;
    }

    /** The original manual call stack plus its prior Prepared result. */
    static void handoff(GeneralAppSession session,
            GeneralAppPreferences.Selection selection, String owner,
            GeneralAppPermissionPreparation.Start permissionStart,
            GeneralAppBudget budget, GeneralAppStartAttempt attempt,
            HiaRuntimeTaskAdmission.Prepared prepared) {
        try {
            HiaScalarInterpreter.need(prepared != null, "manual HIA preparation missing");
            GeneralAppTaskIntent current = GeneralAppTaskIntent.parse(owner, budget);
            HiaScalarInterpreter.need(prepared.selectedIndex == 0 &&
                    prepared.intent.owner.equals(owner) && prepared.intent.sha256.equals(current.sha256),
                    "original singleton changed before handoff");
            prepared.handoffOriginalOwner(session, new GeneralAppTaskIntent[]{current},
                    selection, permissionStart, budget, attempt);
        } catch (RuntimeException failure) {
            if (attempt != null && (prepared == null ||
                    !Boolean.TRUE.equals(prepared.evidence().get("handoff_attempted")))) {
                attempt.rejectBeforeHandoff(failure);
            }
            throw failure;
        }
    }
}
