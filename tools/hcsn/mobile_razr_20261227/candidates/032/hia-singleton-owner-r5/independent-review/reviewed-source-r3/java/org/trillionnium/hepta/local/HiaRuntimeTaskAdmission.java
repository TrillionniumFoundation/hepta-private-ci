package org.trillionnium.hepta.local;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.trillionnium.hepta.background.GeneralAppBudget;
import org.trillionnium.hepta.background.GeneralAppTaskIntent;

/** Pending source integration at the existing manual General App start path.
 * The caller supplies only complete original UI-admitted requests, the actual
 * selected installation and actual original UI ceiling. This class is not a UI
 * approval mechanism. The current single-owner UI supplies a singleton; an
 * independently authorized multi-request UI has not been established in 032.
 *
 * Resolve this choice BEFORE constructing the original owner-specific attempt
 * and permission preparation. Those original objects must then be made for the
 * selected unchanged OWNER by the existing caller. No new resource owner is
 * created here and no original session gate is skipped.
 *
 * Actual 032 compile/MainActivity insertion/Android execution remain pending.
 */
final class HiaRuntimeTaskAdmission {
    private HiaRuntimeTaskAdmission() { }

    private static final class Snapshot {
        final GeneralAppTaskIntent[] intents;
        final TaskAuthorization[] authorizations;
        final String targetSha256, ceilingSha256;
        Snapshot(GeneralAppTaskIntent[] originalUiAdmittedRequests,
                GeneralAppPreferences.Selection originalSelection, GeneralAppBudget originalUiCeiling) {
            HiaScalarInterpreter.need(originalUiAdmittedRequests != null &&
                    originalUiAdmittedRequests.length >= 1 &&
                    originalUiAdmittedRequests.length <= HiaRequestIndexPolicy.MAX_CANDIDATES,
                    "complete original UI request array required");
            HiaScalarInterpreter.need(originalSelection != null && originalSelection.target != null &&
                    originalSelection.target.profile != null && originalSelection.target.profile.userId == 10,
                    "actual original working-profile selection required");
            GeneralAppBudget ceiling = canonicalBudget(originalUiCeiling);
            targetSha256 = originalSelection.target.sha256; ceilingSha256 = ceiling.sha256;
            GeneralAppTaskIntent[] originals = originalUiAdmittedRequests.clone();
            intents = new GeneralAppTaskIntent[originals.length];
            authorizations = new TaskAuthorization[originals.length];
            Set<String> seen = new HashSet<String>();
            for (int i = 0; i < originals.length; i++) {
                GeneralAppTaskIntent source = originals[i];
                HiaScalarInterpreter.need(source != null && source.explicitBudget,
                        "each original complete request requires its explicit UI budget");
                GeneralAppBudget budget = canonicalBudget(source.budget);
                HiaScalarInterpreter.need(budget.ttlMs <= ceiling.ttlMs && budget.maxRounds <= ceiling.maxRounds,
                        "original request exceeds actual UI budget ceiling");
                GeneralAppTaskIntent intent = GeneralAppTaskIntent.parse(source.owner, budget);
                HiaScalarInterpreter.need(intent.sha256.equals(source.sha256) &&
                        intent.ownerSha256.equals(source.ownerSha256), "original typed request changed");
                TaskAuthorization authorization = TaskAuthorization.parseForGeneralApp(source.owner);
                HiaScalarInterpreter.need(authorization.instructionSha256.equals(intent.ownerSha256),
                        "original typed owner and authorization differ");
                HiaScalarInterpreter.need(seen.add(intent.sha256), "duplicate complete request alias");
                intents[i] = intent; authorizations[i] = authorization;
            }
        }
        void requireSame(Snapshot current) {
            HiaScalarInterpreter.need(targetSha256.equals(current.targetSha256) &&
                    ceilingSha256.equals(current.ceilingSha256), "original UI target or ceiling changed");
            HiaScalarInterpreter.need(intents.length == current.intents.length, "original candidate count changed");
            for (int i = 0; i < intents.length; i++) {
                HiaScalarInterpreter.need(intents[i].sha256.equals(current.intents[i].sha256) &&
                        intents[i].owner.equals(current.intents[i].owner) &&
                        authorizations[i].sha256.equals(current.authorizations[i].sha256),
                        "original ordered request candidates changed");
            }
        }
    }

    static final class Prepared {
        final GeneralAppTaskIntent intent;
        final TaskAuthorization authorization;
        final HiaScalarInterpreter.Result execution;
        final int selectedIndex;
        private final Snapshot original;
        private boolean handedOff;
        private Prepared(Snapshot original, HiaScalarInterpreter.Result execution, int index) {
            this.original = original; this.execution = execution; selectedIndex = index;
            intent = original.intents[index]; authorization = original.authorizations[index];
        }
        synchronized void handoffOriginalOwner(GeneralAppSession session,
                GeneralAppTaskIntent[] currentOriginalUiRequests,
                GeneralAppPreferences.Selection currentOriginalSelection,
                GeneralAppPermissionPreparation.Start permissionStart,
                GeneralAppBudget currentOriginalUiCeiling,
                GeneralAppStartAttempt originalAttemptForSelectedOwner) {
            HiaScalarInterpreter.need(!handedOff, "original owner handoff already attempted");
            HiaScalarInterpreter.need(session != null && originalAttemptForSelectedOwner != null,
                    "original session and selected-owner start attempt required");
            original.requireSame(new Snapshot(currentOriginalUiRequests,
                    currentOriginalSelection, currentOriginalUiCeiling));
            // The unchanged original start first checks attempt.requireOwner,
            // idle/mode, named target, authorization, launch domain and runtime.
            // Any exception after this boundary must not cause a second start.
            handedOff = true;
            session.start(currentOriginalSelection, intent.owner, permissionStart,
                    intent.budget, originalAttemptForSelectedOwner);
        }
        Map<String, Object> evidence() {
            Map<String, Object> out = new LinkedHashMap<String, Object>();
            List<String> requests = new ArrayList<String>();
            for (GeneralAppTaskIntent candidate : original.intents) requests.add(candidate.sha256);
            out.put("schema", "hepta.android.hia-runtime-task-admission.v1");
            out.put("result_abi", HiaRequestIndexPolicy.ABI);
            out.put("core_sha256", execution.coreSha256); out.put("scalar_return", execution.unsignedDecimal());
            out.put("execution_kind", execution.executionKind); out.put("runtime_vm", execution.vmName);
            out.put("original_ordered_request_sha256", Collections.unmodifiableList(requests));
            out.put("selected_index", selectedIndex); out.put("selected_intent_sha256", intent.sha256);
            out.put("owner_sha256", intent.ownerSha256); out.put("authorization_sha256", authorization.sha256);
            out.put("selected_installation_sha256", original.targetSha256);
            out.put("original_ui_ceiling_sha256", original.ceilingSha256);
            out.put("selected_initial_budget_sha256", intent.budget.sha256);
            out.put("candidate_authority_created_by_program", false);
            out.put("native_machine_code_executed", false); out.put("active_lease_modified", false);
            out.put("handoff_attempted", handedOff); out.put("task_success_claimed", false);
            return Collections.unmodifiableMap(out);
        }
    }

    static Prepared prepare(byte[] buildAdmittedCanonicalCore, String[] originalScalarArguments,
            GeneralAppTaskIntent[] originalUiAdmittedRequests,
            GeneralAppBudget originalUiCeiling, GeneralAppPreferences.Selection originalSelection) {
        Snapshot original = new Snapshot(originalUiAdmittedRequests, originalSelection, originalUiCeiling);
        HiaScalarInterpreter.Result execution = HiaScalarInterpreter.evaluate(
                buildAdmittedCanonicalCore, originalScalarArguments);
        return new Prepared(original, execution,
                HiaRequestIndexPolicy.select(execution, original.intents.length));
    }
    private static GeneralAppBudget canonicalBudget(GeneralAppBudget source) {
        HiaScalarInterpreter.need(source != null, "actual original UI budget object required");
        GeneralAppBudget canonical = GeneralAppBudget.parse(source.id);
        HiaScalarInterpreter.need(canonical.sha256.equals(source.sha256) &&
                canonical.ttlMs == source.ttlMs && canonical.maxRounds == source.maxRounds,
                "original UI budget differs from product contract");
        return canonical;
    }
}
