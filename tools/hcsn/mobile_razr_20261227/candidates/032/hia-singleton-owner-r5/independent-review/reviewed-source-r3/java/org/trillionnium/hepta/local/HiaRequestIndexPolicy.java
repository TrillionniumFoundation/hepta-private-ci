package org.trillionnium.hepta.local;

/** Result ABI only. The original product UI supplies the complete, ordered
 * request candidates independently; a scalar cannot create an authorization. */
final class HiaRequestIndexPolicy {
    static final String ABI = "hepta.android.hia-original-request-index.v1";
    static final int MAX_CANDIDATES = 16;
    private HiaRequestIndexPolicy() { }
    static int select(HiaScalarInterpreter.Result actual, int originalCandidateCount) {
        HiaScalarInterpreter.need(actual != null &&
                "java_scalar_interpreter".equals(actual.executionKind), "actual local scalar invocation required");
        HiaScalarInterpreter.need(originalCandidateCount >= 1 && originalCandidateCount <= MAX_CANDIDATES,
                "bounded original UI request array required");
        HiaScalarInterpreter.need(actual.bits >= 0 && actual.bits < originalCandidateCount,
                "actual scalar result is outside original request candidates");
        return (int) actual.bits;
    }
}
