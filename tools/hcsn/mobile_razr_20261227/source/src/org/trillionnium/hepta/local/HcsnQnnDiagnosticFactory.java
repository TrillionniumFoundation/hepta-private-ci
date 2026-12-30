package org.trillionnium.hepta.local;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedNpuProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider;

/** Separate diagnostic entry points with different typed engines and HIA guards.
 * Explicit admission selects one typed entry; no automatic mode choice or fallback. */
final class HcsnQnnDiagnosticFactory {
    private HcsnQnnDiagnosticFactory() {}
    static HcsnQnnAppProvider strictDiagnostic(HiaCheckedNpuProvider.CurrentTask original,
            HcsnModel model,long taskDeadline,String exactApkSha256) {
        return new HcsnQnnAppProvider(original,model,taskDeadline,exactApkSha256);
    }
    static HcsnQnnRetireDrainAppProvider retireAndDrainDiagnostic(HiaCheckedRetireDrainNpuProvider.CurrentTask original,
            HcsnModel model,long taskDeadline,String exactApkSha256) {
        return HcsnQnnRetireDrainAppProvider.createDiagnostic(original,model,taskDeadline,exactApkSha256);
    }
}
