package org.hepta.research.keylab1230;

import android.app.Activity;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.os.Bundle;
import android.os.SystemClock;
import android.content.Intent;
import android.graphics.Bitmap;
import android.view.InputDevice;
import android.view.MotionEvent;
import java.security.MessageDigest;
import java.util.Arrays;

public final class DraftProbe extends Instrumentation {
    private static final String PIN="d1258fe042b4962b3e5f3548c953b527d111f24159b35d03161a50eaad4daacd";
    private static final int[] MASK={63,6,91,79,102,109,125,7,127,111};
    private static final int[] X={28,44,44,28,11,11,28};
    private static final int[] Y={8,22,52,68,52,22,38};
    private String payload,stage="initial";
    private DraftActivity app;
    private volatile boolean focus;
    private volatile int saved;
    private volatile byte[] output;
    private static void check(boolean b){if(!b)throw new IllegalArgumentException();}
    private static byte[] decode(String s) throws Exception{
        check(s!=null && s.matches("[0-9a-f]{960}"));
        byte[] a=new byte[480];
        for(int j=0;j<480;j++){
            int d=Integer.parseInt(s.substring(2*j,2*j+2),16);check(d<10);a[j]=(byte)d;
        }
        StringBuilder sb=new StringBuilder();
        for(byte v:MessageDigest.getInstance("SHA-256").digest(a)){
            sb.append(Integer.toHexString(256+(v&255)).substring(1));
        }
        check(PIN.equals(sb.toString()));
        return a;
    }
    private static boolean pink(int rgb){
        return ((rgb>>16)&255)>240 && ((rgb>>8)&255)<15 && (rgb&255)>195;
    }
    // No application geometry, layout order or activity state enters the decoder.
    private static int[] find(int[] a,int w,int h,int seq,int target){
        int base=-1;
        for(int y=0;y<=h-214;y++)for(int x=0;x<=w-360;x++){
            int p=y*w+x;
            if(pink(a[p]) && (x==0 || !pink(a[p-1])) && (y==0 || !pink(a[p-w])) &&
                   pink(a[p+12+6*w]) && (a[p+351]&0xffffff)==0x00ffcc){
                if(base!=-1)return null;
                base=p;
            }
        }
        if(base<0 || target<0 || target>9)return null;
        for(int j=0;j<9;j++){
            int rgb=a[base+40+30*j+3*w]&0xffffff;
            if(rgb!=(((seq>>j)&1)==0?0:0xffffff))return null;
        }
        int set=0,chosen=-1;
        for(int i=0;i<10;i++){
            int p=base+8+70*(i%5)+(24+94*(i/5))*w;
            int mask=0;
            for(int j=0;j<7;j++){
                int v=a[p+X[j]+Y[j]*w]&0xffffff;
                if(v==0xfaf9e9)mask|=1<<j;
                else if(v!=0x192e46)return null;
            }
            int d=-1;
            for(int j=0;j<10;j++)if(MASK[j]==mask)d=j;
            if(d<0 || (set&(1<<d))!=0)return null;
            set|=1<<d;
            if(d==target)chosen=p+27+37*w;
        }
        if(chosen<0 || set!=1023)return null;
        return new int[]{chosen%w,chosen/w};
    }
    private boolean ready(){
        runOnMainSync(new Runnable(){public void run(){focus=app.ready();saved=app.count();}});
        return focus;
    }
    private static void touch(UiAutomation ui,long t,int action,int x,int y){
        MotionEvent ev=MotionEvent.obtain(t,SystemClock.uptimeMillis(),action,x,y,0);
        try{ev.setSource(InputDevice.SOURCE_TOUCHSCREEN);check(ui.injectInputEvent(ev,true));}
        finally{ev.recycle();}
    }
    @Override public void onCreate(Bundle b){super.onCreate(b);payload=b.getString("payload");start();}
    @Override public void onStart(){
        Bundle b=new Bundle();
        try{
            stage="payload";
            byte[] input=decode(payload);
            stage="launch";
            Intent page=new Intent(getTargetContext(),DraftActivity.class);
            page.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            app=(DraftActivity)startActivitySync(page);
            UiAutomation ui=getUiAutomation();
            int[] rgb=null;
            for(int i=0;i<input.length;i++){
                final int n=i;
                stage="draw_"+i;
                runOnMainSync(new Runnable(){public void run(){app.next(n);}});
                int[] pos=null;
                long end=SystemClock.elapsedRealtime()+12000;
                while(pos==null && SystemClock.elapsedRealtime()<end){
                    SystemClock.sleep(29);
                    if(!ready())continue;
                    Bitmap pic=ui.takeScreenshot();
                    if(pic==null)continue;
                    int w=pic.getWidth(),h=pic.getHeight();
                    if(rgb==null || rgb.length!=w*h)rgb=new int[w*h];
                    Bitmap soft=pic.getConfig()==Bitmap.Config.HARDWARE?
                              pic.copy(Bitmap.Config.ARGB_8888,false):pic;
                    soft.getPixels(rgb,0,w,0,0,w,h);
                    if(soft!=pic)soft.recycle();
                    pic.recycle();
                    pos=find(rgb,w,h,i,input[i]);
                    if(pos!=null)check(find(rgb,w,h,i^1,input[i])==null);
                }
                check(pos!=null && ready() && saved==i);
                stage="tap_"+i;
                long t=SystemClock.uptimeMillis();
                touch(ui,t,MotionEvent.ACTION_DOWN,pos[0],pos[1]);
                touch(ui,t,MotionEvent.ACTION_UP,pos[0],pos[1]);
                waitForIdleSync();
                stage="saved_"+i;
                check(ready() && saved==i+1);
            }
            stage="reopen";
            runOnMainSync(new Runnable(){public void run(){output=app.reopen();app.finish();}});
            check(Arrays.equals(input,output));
            b.putString("proof","PASS records=480 stale_rejections=480 touches=480 reopened=1 matched=480 sha256="+PIN);
            finish(Activity.RESULT_OK,b);
        }catch(Throwable e){
            b.putString("proof","FAIL stage="+stage+"_"+e.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED,b);
        }
    }
}
