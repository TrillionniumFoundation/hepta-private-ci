package org.trillionnium.hepta.local;

import android.content.Context;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.IOException;
import org.trillionnium.hepta.hcsn.HcsnModel;

/** The final checkpoint is embedded in the signed APK. No path/network/model fallback exists. */
final class HcsnRuntimeAssets {
    static final String ASSET="hcsn/hcsn-razr-edit1.weights.bin";
    static final long EDIT_EPOCH=1L;
    private HcsnRuntimeAssets(){}
    static HcsnModel read(Context context)throws IOException{
        if(context==null)throw new IllegalArgumentException("application context required");
        byte[] bytes;
        try(InputStream in=context.getAssets().open(ASSET);
            ByteArrayOutputStream out=new ByteArrayOutputStream(HcsnModel.BYTES)){
            byte[] block=new byte[4096];int count;
            while((count=in.read(block))!=-1){
                if(count==0)continue;
                if(out.size()+count>HcsnModel.BYTES)throw new IOException("embedded HCSN model exceeds pinned size");
                out.write(block,0,count);
            }
            bytes=out.toByteArray();
        }
        if(bytes.length!=HcsnModel.BYTES||bytes.length!=ModelProfile.HCSN_RAZR_EDIT1.bytes)
            throw new IOException("embedded HCSN model size differs");
        try{return HcsnModel.fromBytes(bytes,ModelProfile.HCSN_RAZR_EDIT1.sha256);}
        catch(RuntimeException invalid){throw new IOException("embedded HCSN SHA or numerical ABI differs",invalid);}
    }
}
