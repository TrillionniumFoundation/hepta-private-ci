package org.hepta.gate;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.view.View;
import android.widget.*;
import android.util.Base64;
import java.io.*;
import java.nio.*;
import static org.hepta.gate.ProcessField.*;

/** No Activity, no capture of the screen, no app targeting except itself. */
public final class SpanProbe extends Instrumentation {
    private String op,packet;
    private String result,failed;
    public void onCreate(Bundle args){
        super.onCreate(args);
        op=args.getString("op");packet=args.getString("packet");start();
    }
    private byte[] asset(String n)throws Exception{
        try(InputStream f=getTargetContext().getAssets().open(n)){return ProcessField.read(f);}
    }
    private void checkControls()throws Exception{
        Context ctx=getTargetContext();
        LinearLayout panel=new LinearLayout(ctx);panel.setOrientation(LinearLayout.VERTICAL);panel.setBackgroundColor(0xffffffff);
        TextView words=new TextView(ctx);TextView label=new TextView(ctx);Button action=new Button(ctx);
        words.setText(new String(Base64.decode(packet,Base64.URL_SAFE|Base64.NO_WRAP),UTF).trim().replace('|','\n'));words.setTextSize(14);
        words.setTextColor(0xff314239);label.setTextColor(0xff143444);label.setTextSize(21);label.setText("Pending");
        action.setText(op);panel.addView(label);panel.addView(words);panel.addView(action);
        byte[] weights=asset("process_gates.bin"),bank=asset("span.bin");
        action.setOnClickListener(new View.OnClickListener(){public void onClick(View v){
            try{
                SpanHost.Result r=SpanHost.invoke(ctx.getFilesDir(),weights,bank,
                    (words.getText().toString().replace('\n','|')+"\n").getBytes(UTF),op);
                label.setText(r.label);
                need(label.getText().toString().equals(r.label));
                result=r.receipt;
            }catch(IllegalArgumentException e){label.setText("Request rejected");result="REJECTED";}
            catch(Throwable e){failed=e.getClass().getSimpleName();}
        }});
        need(action.performClick());
        if(failed!=null)return;
        panel.measure(View.MeasureSpec.makeMeasureSpec(900,View.MeasureSpec.EXACTLY),
                      View.MeasureSpec.makeMeasureSpec(2800,View.MeasureSpec.AT_MOST));
        int h=panel.getMeasuredHeight();panel.layout(0,0,900,h);need(h>0&&h<=2800&&label.getHeight()>0&&action.getHeight()>0);
        Bitmap frame=Bitmap.createBitmap(900,h,Bitmap.Config.ARGB_8888);panel.draw(new Canvas(frame));
        int[] line=new int[900];ByteBuffer pix=ByteBuffer.allocate(900*h*4);int nonwhite=0;
        for(int j=0;j<h;j++){
            frame.getPixels(line,0,900,0,j,900,1);
            for(int y:line){pix.putInt(y);if(y!=-1)nonwhite++;}
        }
        frame.recycle();need(nonwhite>100);
        result+=","+hash(label.getText().toString())+","+hash(pix.array());
    }
    public void onStart(){
        Bundle b=new Bundle();
        try{
            runOnMainSync(new Runnable(){public void run(){try{checkControls();}catch(Throwable e){failed=e.getClass().getSimpleName();}}});
            if(failed==null&&result!=null){b.putString("receipt",result);finish(Activity.RESULT_OK,b);return;}
        }catch(Throwable e){failed=e.getClass().getSimpleName();}
        b.putString("failed",failed);finish(Activity.RESULT_CANCELED,b);
    }
}
