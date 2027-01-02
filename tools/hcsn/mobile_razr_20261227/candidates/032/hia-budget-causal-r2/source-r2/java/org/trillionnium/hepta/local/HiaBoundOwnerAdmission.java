package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import org.trillionnium.hepta.background.GeneralAppBudget;
import org.trillionnium.hepta.background.GeneralAppTaskIntent;

/** Build-time-admitted formal artifact plus a separate immutable OWNER request.
 * No HIA evaluation or App semantics are inferred here. This class does not
 * replace the formal verifier or load the emitted object. Only the exact
 * generated artifact binding is accepted; another program needs real upstream
 * admission and a new product build. Ordinary task checks remain downstream. */
final class HiaBoundOwnerAdmission {
    private HiaBoundOwnerAdmission() { }

    static final class Prepared {
        final GeneralAppTaskIntent intent;
        final TaskAuthorization authorization;
        private boolean handedOff;
        private Prepared(GeneralAppTaskIntent intent, TaskAuthorization authorization) {
            this.intent = intent;
            this.authorization = authorization;
        }

        /** This calls the EXISTING original-owner route, not a HIA executor.
         * A failed/unknown original start is never replayed through this object.
         * Caller keeps the original StartAttempt for original recovery/status. */
        synchronized void handoffOriginalOwner(GeneralAppSession session,
                GeneralAppPreferences.Selection selected,
                GeneralAppPermissionPreparation.Start permissionStart,
                GeneralAppStartAttempt originalAttempt) {
            need(!handedOff, "original owner handoff already attempted");
            need(session != null && originalAttempt != null, "original session/start attempt required");
            need(selected != null && selected.target != null && selected.target.profile.userId == 10,
                    "actual explicit user10 selection required");
            need(selected.target.sha256.equals(HiaCompiledOwnerBinding.TARGET_SHA256),
                    "selected installation differs from owner binding");
            // Mark before the original method: exceptions do not prove no dispatch.
            handedOff = true;
            session.start(selected, intent.owner, permissionStart, intent.budget, originalAttempt);
        }

        Map<String, Object> evidence() {
            Map<String, Object> out = new LinkedHashMap<String, Object>();
            out.put("schema", "hepta.android.hia-bound-owner-admission.v1");
            out.put("core_sha256", HiaCompiledOwnerBinding.CORE_SHA256);
            out.put("owner_sha256", intent.ownerSha256);
            out.put("intent_sha256", intent.sha256);
            out.put("authorization_sha256", authorization.sha256);
            out.put("target_sha256", HiaCompiledOwnerBinding.TARGET_SHA256);
            out.put("budget_sha256", intent.budget.sha256);
            out.put("consumer", GeneralAppTaskIntent.BUDGET_SCHEMA);
            out.put("owner_derived_from_hia_program", false);
            out.put("hia_program_executed", false);
            out.put("task_success_claimed", false);
            out.put("model_understanding_claimed", false);
            return Collections.unmodifiableMap(out);
        }
    }

    /** Artifact identity is a fixed product binding, not a user supplied
     * verified=true or a general certificate that can admit arbitrary Core. */
    static Prepared prepare(byte[] originalAssembly, byte[] canonicalCore,
            byte[] emittedObject, String immutableOwner) {
        need(GeneralAppTaskIntent.BUDGET_SCHEMA.equals(HiaCompiledOwnerBinding.CONSUMER),
                "only the actual General App intent consumer is implemented");
        exact(originalAssembly, HiaCompiledOwnerBinding.SOURCE_BYTES,
                HiaCompiledOwnerBinding.SOURCE_SHA256, "formal assembly");
        exact(canonicalCore, HiaCompiledOwnerBinding.CORE_BYTES,
                HiaCompiledOwnerBinding.CORE_SHA256, "admitted Core");
        exact(emittedObject, HiaCompiledOwnerBinding.OBJECT_BYTES,
                HiaCompiledOwnerBinding.OBJECT_SHA256, "Android scalar object");
        GeneralAppBudget budget = GeneralAppBudget.parse(HiaCompiledOwnerBinding.BUDGET_ID);
        // These are the actual unchanged 032 consumers, not copied grammars.
        GeneralAppTaskIntent intent = GeneralAppTaskIntent.parse(immutableOwner, budget);
        need(intent.ownerSha256.equals(HiaCompiledOwnerBinding.OWNER_SHA256), "original owner changed");
        TaskAuthorization authorization = TaskAuthorization.parseForGeneralApp(immutableOwner);
        need(authorization.instructionSha256.equals(intent.ownerSha256), "typed owner binding differs");
        return new Prepared(intent, authorization);
    }

    private static void exact(byte[] value, int bytes, String expected, String label) {
        need(value != null && value.length == bytes, label + " byte bound differs");
        // No caller-owned mutable byte array survives admission or is later loaded.
        need(hash(value.clone()).equals(expected), label + " bytes differ");
    }
    private static String hash(byte[] value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(value);
            StringBuilder out = new StringBuilder(64);
            for (byte b : digest) {
                out.append(Character.forDigit((b >>> 4) & 15, 16));
                out.append(Character.forDigit(b & 15, 16));
            }
            return out.toString();
        } catch (java.security.NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
    private static void need(boolean value, String reason) {
        if (!value) throw new IllegalArgumentException("hia_bound_owner: " + reason);
    }
}
