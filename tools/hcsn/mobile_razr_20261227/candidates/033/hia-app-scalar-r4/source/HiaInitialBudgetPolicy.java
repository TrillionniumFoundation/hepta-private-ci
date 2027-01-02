package org.trillionnium.hepta.local;

/** Pure result ABI. This method is not a permission grant; the typed adapter
 * supplies the actual original UI GeneralAppBudget object independently. */
final class HiaInitialBudgetPolicy {
    static final String ABI = "hepta.android.hia-runtime-initial-budget-index.v1";
    static final String STANDARD = "standard_5m_20r", EXTENDED = "extended_10m_40r";
    private HiaInitialBudgetPolicy() { }
    static String select(HiaScalarInterpreter.Result actual, String originalUiCeilingId) {
        HiaScalarInterpreter.need(actual != null && "java_scalar_interpreter".equals(actual.executionKind),
                "actual local scalar invocation required");
        HiaScalarInterpreter.need(STANDARD.equals(originalUiCeilingId) || EXTENDED.equals(originalUiCeilingId),
                "original product UI budget ceiling required");
        int candidates = STANDARD.equals(originalUiCeilingId) ? 1 : 2;
        // Negative long bits represent an unsigned u64 value >=2^63, never a valid index.
        HiaScalarInterpreter.need(actual.bits >= 0 && actual.bits < candidates,
                "actual scalar result exceeds original UI budget candidates");
        return actual.bits == 0 ? STANDARD : EXTENDED;
    }
}
