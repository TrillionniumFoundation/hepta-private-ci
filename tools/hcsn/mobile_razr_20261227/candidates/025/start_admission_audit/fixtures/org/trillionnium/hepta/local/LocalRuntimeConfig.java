package org.trillionnium.hepta.local;

/** Config predicate fixture: does not implement or load the actual 025 profile. */
final class LocalRuntimeConfig {
    static final String MODEL_SHA256 = "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced";
    private final boolean oldHcsn;
    LocalRuntimeConfig(boolean oldHcsn) { this.oldHcsn = oldHcsn; }
    boolean hcsnConfiguration() { return oldHcsn; }
}
