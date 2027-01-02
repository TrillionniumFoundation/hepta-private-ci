package org.trillionnium.hepta.local;

import org.trillionnium.hepta.hcsn.HcsnModel;

/** Asset admission only: creates no Run, GPU, app resource, or input authority.
 * The production caller supplies the original runtime-bound engine read; no
 * model-file existence test or legacy fallback is used for the embedded asset. */
final class GeneralAppStartModelAdmission {
    interface VerifiedRead { HcsnModel read()throws Exception; }
    private GeneralAppStartModelAdmission(){}
    static void require(LocalRuntimeConfig selected,VerifiedRead originalRuntimeRead)throws Exception{
        if(selected==null||!selected.hcsnConfiguration()||originalRuntimeRead==null)
            throw new IllegalStateException("HCSN_START_MODEL_CONFIGURATION_REQUIRED");
        HcsnModel model=originalRuntimeRead.read();
        if(model==null||!ModelProfile.HCSN_RAZR_EDIT1.sha256.equals(model.sha256)
                ||!LocalRuntimeConfig.MODEL_SHA256.equals(model.sha256))
            throw new IllegalStateException("HCSN_START_EMBEDDED_CHECKPOINT_REQUIRED");
    }
}
