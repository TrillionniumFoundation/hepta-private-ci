package org.trillionnium.hepta.local;

/** Start-time asset admission only. Original attempt and Session own handoff. */
final class GeneralAppStartAssetAdmission {
    private GeneralAppStartAssetAdmission(){}

    static void require(LocalModelEngine engine,
            LocalModelEngine.RuntimeGeneration runtime,boolean automatic,
            GeneralAppPreferences.Selection selected)throws Exception{
        if(engine==null||runtime==null)
            throw new IllegalStateException("START_ORIGINAL_ENGINE_RUNTIME_REQUIRED");
        LocalRuntimeConfig configuration=runtime.configuration();
        if(!configuration.leasedStemPhoneConfiguration()){
            // Keep the original gate, callback type, checkpoint and Engine guard.
            GeneralAppStartModelAdmission.require(configuration,()->engine.requireHcsnModel(runtime));
            return;
        }
        requireLeasedSelection(automatic,selected);
        LeasedStemStartAssets proof=engine.requireLeasedStemStartAssets(runtime);
        proof.require(runtime);
    }

    static void requireLeasedSelection(boolean automatic,
            GeneralAppPreferences.Selection selected){
        if(automatic||selected==null||selected.choice==null||selected.target==null
                ||selected.target!=selected.choice.installation
                ||selected.target.profile.userId!=10
                ||!"com.philkes.notallyx".equals(selected.target.packageName)
                ||!GeneralAppNotallyNotes.supports(selected.target))
            throw new IllegalStateException("LEASED316_START_ORIGINAL_MANUAL_NOTALLY_USER10_REQUIRED：请手动选择 NotallyX（工作资料），再开始备忘录任务");
        // MainActivity still calls original requireSaved before handoff; the
        // original Session/resource subsequently verify current installation.
    }
}
