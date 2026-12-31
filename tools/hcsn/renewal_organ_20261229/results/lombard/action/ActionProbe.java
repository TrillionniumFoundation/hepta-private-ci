package org.hepta.chromaread;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.PixelCopy;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.io.*;
import java.security.MessageDigest;
import java.security.DigestInputStream;

public final class ActionProbe extends Instrumentation implements PanelFlow.Surface {
  static final int W=432,H=620;
  final int[] pixels=new int[W*H];
  ActionActivity activity;
  ActionActivity.Panel board;
  String phase,point="start";
  int pixelFrames;
  volatile int status=-1;
  volatile Throwable problem;
  android.app.Presentation display;
  android.hardware.display.VirtualDisplay isolated;
  android.media.ImageReader sink;
  android.view.Window window;
  static void need(boolean ok){if(!ok)throw new IllegalStateException();}
  void main(final Runnable op){
    runOnMainSync(new Runnable(){public void run(){try{op.run();}catch(Throwable t){problem=t;}}});
    need(problem==null);
  }
  public void open(final int id,final int length,final int claim){
    point="open";
    main(new Runnable(){public void run(){
      try{board.model.open(id,length,claim);}catch(Exception bad){throw new IllegalStateException(bad);}
      board.invalidate();
    }});
  }
  public void cover(final boolean yes){main(new Runnable(){public void run(){board.model.cover(yes);board.invalidate();}});}
  public void drop(){main(new Runnable(){public void run(){board.model.drop();}});}
  public void roll(){main(new Runnable(){public void run(){board.model.roll();}});}
  void initDisplay(){
    point="private";
    main(new Runnable(){public void run(){
      sink=android.media.ImageReader.newInstance(648,840,android.graphics.PixelFormat.RGBA_8888,3);
      sink.setOnImageAvailableListener(new android.media.ImageReader.OnImageAvailableListener(){
        public void onImageAvailable(android.media.ImageReader reader){
          try{android.media.Image image=reader.acquireLatestImage();if(image!=null)image.close();}
          catch(IllegalStateException ignored){}
        }
      },new Handler(Looper.getMainLooper()));
      android.hardware.display.DisplayManager dm=activity.getSystemService(android.hardware.display.DisplayManager.class);
      int flags=android.hardware.display.DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY|
                android.hardware.display.DisplayManager.VIRTUAL_DISPLAY_FLAG_PRESENTATION;
      isolated=dm.createVirtualDisplay("Private Spectrum",648,840,160,sink.getSurface(),flags);
      need(isolated!=null&&isolated.getDisplay().isValid());
      need((isolated.getDisplay().getFlags()&android.view.Display.FLAG_PRIVATE)!=0);
      display=new android.app.Presentation(activity,isolated.getDisplay());
      android.widget.FrameLayout frame=new android.widget.FrameLayout(display.getContext());
      board=activity.new Panel(display.getContext());
      frame.addView(board,new android.widget.FrameLayout.LayoutParams(W,H,android.view.Gravity.CENTER));
      display.setContentView(frame);display.show();
      window=display.getWindow();
    }});
  }
  public int[] capture()throws Exception{
    point="frame";
    final Bitmap image=Bitmap.createBitmap(W,H,Bitmap.Config.ARGB_8888);
    try{
      final CountDownLatch ready=new CountDownLatch(1);
      final int old=board.paints;
      main(new Runnable(){public void run(){
        need(board.isAttachedToWindow()&&board.isShown()&&board.getWindowToken()!=null);
        board.invalidate();
        board.postOnAnimation(new Runnable(){public void run(){board.postOnAnimation(new Runnable(){public void run(){ready.countDown();}});}});
      }});
      need(ready.await(3,TimeUnit.SECONDS)&&board.paints>old);
      final CountDownLatch completed=new CountDownLatch(1);
      status=-1;point="copy";
      main(new Runnable(){public void run(){
        int[] pos=new int[2];board.getLocationInWindow(pos);
        Rect r=new Rect(pos[0],pos[1],pos[0]+board.getWidth(),pos[1]+board.getHeight());
        need(window!=null&&window.getDecorView()==board.getRootView()&&window==display.getWindow());
        need(board.getDisplay().getDisplayId()==isolated.getDisplay().getDisplayId());
        need(r.width()>0&&r.height()>0);
        PixelCopy.request(window,r,image,new PixelCopy.OnPixelCopyFinishedListener(){
          public void onPixelCopyFinished(int code){status=code;completed.countDown();}
        },new Handler(Looper.getMainLooper()));
      }});
      need(completed.await(4,TimeUnit.SECONDS)&&status==PixelCopy.SUCCESS);
      pixelFrames++;image.getPixels(pixels,0,W,0,0,W,H);
    }finally{image.recycle();}
    point="decode";return pixels;
  }
  public void tap(final int px,final int py){
    point="touch";
    main(new Runnable(){public void run(){
      float x=px*board.getWidth()/(float)W,y=py*board.getHeight()/(float)H;
      need(x>0&&y>0&&x<board.getWidth()&&y<board.getHeight());
      long t=SystemClock.uptimeMillis();
      for(int action:new int[]{MotionEvent.ACTION_DOWN,MotionEvent.ACTION_UP}){
        MotionEvent e=MotionEvent.obtain(t,SystemClock.uptimeMillis(),action,x,y,0);
        try{need(board.dispatchTouchEvent(e));}finally{e.recycle();}
      }
    }});
  }
  @Override public void onCreate(Bundle args){super.onCreate(args);phase=args.getString("stage");start();}
  @Override public void onStart(){
    Bundle out=new Bundle();int result=Activity.RESULT_CANCELED;
    try{
      point="phase";
      need("ingest".equals(phase)||"interrupt".equals(phase)||"undo".equals(phase)||"read".equals(phase));
      point="codec";
      String name=CodecReader.software();need(name!=null);
      CodecReader.Reader media=new CodecReader.Reader(name);
      MessageDigest dg=MessageDigest.getInstance("SHA-256");
      Grid.Report packet;
      try(InputStream f=getTargetContext().getAssets().open("packet.bin");DigestInputStream s=new DigestInputStream(f,dg)){
        packet=Grid.consume(s,media);
      }
      out.putString("packet",PanelFlow.hex(dg.digest()));
      out.putString("media",media.stats());
      need(media.streams==4&&media.full==4&&media.decoded==64&&media.pngCount==4&&media.failures==0);
      point="order";
      PanelFlow.Job[] batch;
      try(InputStream f=getTargetContext().getAssets().open("order.bin");DigestInputStream s=new DigestInputStream(f,dg)){
        batch=PanelFlow.propose(packet.decoded,s);
      }
      out.putString("order",PanelFlow.hex(dg.digest()));
      out.putString("decoded",PanelFlow.hash(packet.decoded.getBytes(java.nio.charset.StandardCharsets.US_ASCII)));
      point="activity";
      Intent intent=new Intent(getTargetContext(),ActionActivity.class);
      intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS|Intent.FLAG_ACTIVITY_NO_ANIMATION);
      activity=(ActionActivity)startActivitySync(intent);
      need(activity.getPackageName().equals(getTargetContext().getPackageName()));
      waitForIdleSync();initDisplay();waitForIdleSync();
      PanelFlow controller=new PanelFlow(this);
      String decisions=controller.run(phase,batch);
      need(controller.touches==board.down&&controller.touches==board.up&&controller.shots==pixelFrames);
      need(controller.saves==activity.committed&&controller.rollbacks==activity.aborted&&controller.undos==activity.reverted);
      out.putString("verdicts",decisions);
      out.putString("counts",controller.stats());
      out.putString("state",activity.receipt());
      out.putString("phase",phase);out.putString("status","VERIFIED");
      result=Activity.RESULT_OK;
    }catch(Throwable t){
      out.putString("diagnostic",point+"_"+t.getClass().getSimpleName()+"_"+pixelFrames+"_"+(status+1));
    }finally{
      if(activity!=null)runOnMainSync(new Runnable(){public void run(){
        if(display!=null&&display.isShowing())display.dismiss();
        if(isolated!=null)isolated.release();if(sink!=null)sink.close();activity.finishAndRemoveTask();
      }});
    }
    finish(result,out);
  }
}
