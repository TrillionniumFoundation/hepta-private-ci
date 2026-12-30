package org.hepta.gate;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import android.util.Base64;
import java.io.*;
import java.util.zip.GZIPInputStream;

public final class GateProbe extends Instrumentation {
    private String op,data;
    public void onCreate(Bundle args){
        super.onCreate(args);
        op=args.getString("op");data=args.getString("packet");start();
    }
    public void onStart(){
        Bundle result=new Bundle();
        try{
            Context app=getTargetContext();byte[] material,input;
            try(InputStream f=app.getAssets().open("process_gates.bin")){
                material=ProcessField.read(f);
            }
            try(InputStream zipped=new GZIPInputStream(new ByteArrayInputStream(Base64.decode(data,Base64.URL_SAFE|Base64.NO_WRAP)))){
                input=ProcessField.read(zipped);
            }
            String receipt;
            try{
                receipt=GateHost.run(app.getFilesDir(),material,input,op);
            }catch(IllegalArgumentException bad){receipt="REJECTED";}
            result.putString("receipt",receipt);
            finish(Activity.RESULT_OK,result);
        }catch(Throwable t){
            result.putString("failure",t.getClass().getName());
            finish(Activity.RESULT_CANCELED,result);
        }
    }
}