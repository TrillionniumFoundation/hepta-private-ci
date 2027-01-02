package org.trillionnium.hepta.local;

import org.trillionnium.hepta.hcsn.HcsnModel;

/** Executes the exact retrieved production gate source with declared fixtures. */
public final class StartGateReproduction {
    private static int cases;
    private static int calls;
    private static final LocalRuntimeConfig OLD = new LocalRuntimeConfig(true);
    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }
    private static HcsnModel oldModel() {
        calls++;
        return new HcsnModel(LocalRuntimeConfig.MODEL_SHA256);
    }
    private static void rejects(String code, LocalRuntimeConfig config,
            GeneralAppStartModelAdmission.VerifiedRead read, int expectedCalls) throws Exception {
        calls = 0;
        try {
            GeneralAppStartModelAdmission.require(config, read);
            throw new AssertionError("expected original refusal " + code);
        } catch (IllegalStateException failure) {
            require(code.equals(failure.getMessage()), "original refusal code changed");
        }
        require(calls == expectedCalls, "callback invocation boundary changed");
        cases++;
    }
    public static void main(String[] args) throws Exception {
        rejects("HCSN_START_MODEL_CONFIGURATION_REQUIRED", null,
                StartGateReproduction::oldModel, 0);
        rejects("HCSN_START_MODEL_CONFIGURATION_REQUIRED", new LocalRuntimeConfig(false),
                StartGateReproduction::oldModel, 0);
        rejects("HCSN_START_MODEL_CONFIGURATION_REQUIRED", OLD, null, 0);
        calls = 0;
        GeneralAppStartModelAdmission.require(OLD, StartGateReproduction::oldModel);
        require(calls == 1, "matching legacy model read must run once");
        cases++;
        rejects("HCSN_START_EMBEDDED_CHECKPOINT_REQUIRED", OLD,
                () -> { calls++; return new HcsnModel("different-asset"); }, 1);
        rejects("HCSN_START_EMBEDDED_CHECKPOINT_REQUIRED", OLD,
                () -> { calls++; return null; }, 1);
        calls = 0;
        final Exception original = new Exception("fixture callback failure");
        try {
            GeneralAppStartModelAdmission.require(OLD, () -> { calls++; throw original; });
            throw new AssertionError("callback failure swallowed");
        } catch (Exception observed) {
            require(observed == original && calls == 1, "callback exception identity changed");
        }
        cases++;
        require(GeneralAppStartModelAdmission.VerifiedRead.class.getDeclaredMethod("read")
                .getReturnType() == HcsnModel.class, "declared callback model type changed");
        cases++;
        require(cases == 8, "case accounting");
        System.out.println("{\"pass\":true,\"source_gate_cases\":8,\"fixture_collaborators\":true,"
                + "\"actual025_configuration_loaded\":false,\"actual025_jar_executed\":false,"
                + "\"phone_operations\":0}");
    }
}
