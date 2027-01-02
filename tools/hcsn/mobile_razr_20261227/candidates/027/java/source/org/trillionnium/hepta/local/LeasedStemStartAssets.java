package org.trillionnium.hepta.local;

import android.content.Context;

/** Evidence of two real signed-APK asset reads for one original runtime.
 * This value is not a task, DisplayLease, dispatch, state or cleanup capability. */
final class LeasedStemStartAssets {
    private final LocalModelEngine.RuntimeGeneration runtime;
    private final LocalRuntimeConfig configuration;
    private final String configurationSha256,stemSha256,headSha256;
    private final int stemBytes,headBytes;

    private LeasedStemStartAssets(LocalModelEngine.RuntimeGeneration runtime,
            LocalRuntimeConfig configuration,byte[] stem,byte[] head)throws Exception{
        this.runtime=runtime;this.configuration=configuration;
        configurationSha256=runtime.source.sha();
        stemBytes=stem.length;headBytes=head.length;
        stemSha256=LeasedStemPhoneAssets.hash(stem);
        headSha256=LeasedStemPhoneAssets.hash(head);
        require(runtime);
    }

    static LeasedStemStartAssets read(Context context,
            LocalModelEngine.RuntimeGeneration expected)throws Exception{
        if(expected==null||expected.source==null)
            throw new IllegalStateException("LEASED316_START_ORIGINAL_RUNTIME_REQUIRED");
        LocalRuntimeConfig selected=expected.configuration();
        requireConfiguration(selected);
        byte[] stem=LeasedStemPhoneAssets.stem(context);
        byte[] head=LeasedStemPhoneAssets.head(context);
        return new LeasedStemStartAssets(expected,selected,stem,head);
    }

    static void requireConfiguration(LocalRuntimeConfig selected){
        if(selected==null||!selected.leasedStemPhoneConfiguration()
                ||(selected.profile!=ModelProfile.HCSN_LEASED_PHONE
                    &&selected.profile!=ModelProfile.HCSN_LEASED_PHONE_HTP)
                ||!LeasedStemPhoneConfig.ARCH.equals(selected.profile.architecture)
                ||!LeasedStemPhoneConfig.STEM_SHA.equals(selected.profile.sha256)
                ||selected.profile.bytes!=151768L)
            throw new IllegalStateException("LEASED316_START_EXACT_CONFIGURATION_REQUIRED");
    }

    void require(LocalModelEngine.RuntimeGeneration expected){
        if(expected==null||expected!=runtime||expected.source==null
                ||expected.configuration()!=configuration
                ||!configurationSha256.equals(expected.source.sha())
                ||stemBytes!=151768||headBytes!=7952
                ||!LeasedStemPhoneConfig.STEM_SHA.equals(stemSha256)
                ||!LeasedStemPhoneConfig.HEAD_SHA.equals(headSha256))
            throw new IllegalStateException("LEASED316_START_BUNDLE_RUNTIME_OR_PAYLOAD_DIFFERS");
        requireConfiguration(configuration);
    }
}
