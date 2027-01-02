package org.trillionnium.hepta.local;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import org.trillionnium.hepta.background.GeneralAppBudget;
import org.trillionnium.hepta.background.GeneralAppTaskIntent;

/** Candidate integration in the existing General App start path. The original
 * UI budget object, original selection, OWNER, permissionStart and startAttempt
 * are independent of HIA. No JSON ceiling or HOST-selected budget is accepted.
 * This class has not yet been inserted into the actual MainActivity caller. */
final class HiaRuntimeBudgetAdmission {
    private HiaRuntimeBudgetAdmission() { }

    static final class Prepared {
        final GeneralAppTaskIntent intent;
        final TaskAuthorization authorization;
        final HiaScalarInterpreter.Result execution;
        private final String originalCeilingSha256, selectedInstallationSha256;
        private boolean handedOff;
        private Prepared(GeneralAppTaskIntent intent, TaskAuthorization authorization,
                HiaScalarInterpreter.Result execution, GeneralAppBudget ceiling,
                GeneralAppPreferences.Selection originalSelection) {
            this.intent = intent; this.authorization = authorization; this.execution = execution;
            originalCeilingSha256 = ceiling.sha256;
            selectedInstallationSha256 = originalSelection.target.sha256;
        }
        synchronized void handoffOriginalOwner(GeneralAppSession session,
                GeneralAppPreferences.Selection currentOriginalSelection,
                GeneralAppPermissionPreparation.Start permissionStart,
                GeneralAppBudget currentOriginalUiCeiling,
                GeneralAppStartAttempt originalAttempt) {
            HiaScalarInterpreter.need(!handedOff, "original owner handoff already attempted");
            HiaScalarInterpreter.need(session != null && originalAttempt != null,
                    "original session and start attempt required");
            GeneralAppBudget ceiling = canonicalUiCeiling(currentOriginalUiCeiling);
            HiaScalarInterpreter.need(originalCeilingSha256.equals(ceiling.sha256),
                    "original UI budget changed before handoff");
            selection(currentOriginalSelection);
            HiaScalarInterpreter.need(selectedInstallationSha256.equals(currentOriginalSelection.target.sha256),
                    "original UI target changed before handoff");
            HiaScalarInterpreter.need(intent.budget.ttlMs <= ceiling.ttlMs &&
                    intent.budget.maxRounds <= ceiling.maxRounds, "selected initial budget exceeds live UI ceiling");
            // Mark before the original start; an exception cannot establish no dispatch.
            handedOff = true;
            session.start(currentOriginalSelection, intent.owner, permissionStart, intent.budget, originalAttempt);
        }
        Map<String, Object> evidence() {
            Map<String, Object> out = new LinkedHashMap<String, Object>();
            out.put("schema", "hepta.android.hia-runtime-budget-admission.v1");
            out.put("result_abi", HiaInitialBudgetPolicy.ABI);
            out.put("execution_kind", execution.executionKind); out.put("runtime_vm", execution.vmName);
            out.put("core_sha256", execution.coreSha256); out.put("scalar_return", execution.unsignedDecimal());
            out.put("scalar_width", execution.width); out.put("scalar_steps", execution.steps);
            out.put("original_ui_ceiling_sha256", originalCeilingSha256);
            out.put("selected_initial_budget_sha256", intent.budget.sha256);
            out.put("owner_sha256", intent.ownerSha256); out.put("authorization_sha256", authorization.sha256);
            out.put("selected_installation_sha256", selectedInstallationSha256);
            out.put("owner_derived_from_hia_program", false); out.put("native_machine_code_executed", false);
            out.put("active_lease_modified", false); out.put("handoff_attempted", handedOff);
            out.put("task_success_claimed", false); out.put("model_understanding_claimed", false);
            return Collections.unmodifiableMap(out);
        }
    }

    static Prepared prepare(byte[] buildAdmittedCanonicalCore, String[] originalScalarArguments,
            String immutableOwner, GeneralAppBudget originalUiCeiling,
            GeneralAppPreferences.Selection originalSelection) {
        GeneralAppBudget ceiling = canonicalUiCeiling(originalUiCeiling);
        selection(originalSelection);
        // These are the existing typed owner consumers, not a HIA instruction grammar.
        GeneralAppTaskIntent original = GeneralAppTaskIntent.parse(immutableOwner, ceiling);
        TaskAuthorization authorization = TaskAuthorization.parseForGeneralApp(immutableOwner);
        HiaScalarInterpreter.need(authorization.instructionSha256.equals(original.ownerSha256),
                "original typed owner and authorization differ");
        // Execute now, at the caller's runtime; no generated BUDGET_ID exists in r3.
        HiaScalarInterpreter.Result execution = HiaScalarInterpreter.evaluate(
                buildAdmittedCanonicalCore, originalScalarArguments);
        GeneralAppBudget selected = GeneralAppBudget.parse(HiaInitialBudgetPolicy.select(execution, ceiling.id));
        HiaScalarInterpreter.need(selected.ttlMs <= ceiling.ttlMs && selected.maxRounds <= ceiling.maxRounds,
                "runtime choice exceeds original UI budget");
        GeneralAppTaskIntent intent = GeneralAppTaskIntent.parse(immutableOwner, selected);
        HiaScalarInterpreter.need(intent.ownerSha256.equals(original.ownerSha256), "HIA altered original OWNER");
        return new Prepared(intent, authorization, execution, ceiling, originalSelection);
    }

    private static GeneralAppBudget canonicalUiCeiling(GeneralAppBudget source) {
        HiaScalarInterpreter.need(source != null, "actual original UI budget object required");
        GeneralAppBudget canonical = GeneralAppBudget.parse(source.id);
        HiaScalarInterpreter.need(canonical.sha256.equals(source.sha256) &&
                canonical.ttlMs == source.ttlMs && canonical.maxRounds == source.maxRounds,
                "original UI budget object differs from product contract");
        return canonical;
    }
    private static void selection(GeneralAppPreferences.Selection selected) {
        HiaScalarInterpreter.need(selected != null && selected.target != null && selected.target.profile != null &&
                selected.target.profile.userId == 10, "actual original working-profile selection required");
    }
}
