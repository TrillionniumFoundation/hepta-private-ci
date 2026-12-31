package org.hepta.pixels;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.MotionEvent;
import android.view.PixelCopy;
import java.security.MessageDigest;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class PixelProbe extends Instrumentation {
  static final int N=48,W=432,H=620;
  final Eye eye=new Eye();
  final int[] pixels=new int[W*H];
  BoardActivity activity;
  BoardActivity.Panel board;
  String phase;
  int shots,acts,blocked,retried,recalls;
  int writes,renewals,steps,changes,firstChanges,nextChanges,sameLayout;
  int[] exact=new int[4];
  long nanos;
  Lease model;
  volatile int status=-1;
  volatile Throwable problem;
  String point="boot";
  static void need(boolean ok){if(!ok)throw new IllegalStateException();}
  void main(final Runnable op){
    runOnMainSync(new Runnable(){public void run(){try{op.run();}catch(Throwable t){problem=t;}}});
    need(problem==null&&board.failure==null);
  }
  void open(final int i,final boolean init){
    main(new Runnable(){public void run(){board.open(i,init);}});
  }

  android.app.Presentation display;
  android.hardware.display.VirtualDisplay isolated;
  android.media.ImageReader sink;
  android.view.Window window;
  boolean virtual;
  int pixelFrames,drawFrames,fallback;
  void initDisplay(){
    point="private";
    main(new Runnable(){public void run(){
      try{
        sink=android.media.ImageReader.newInstance(648,840,android.graphics.PixelFormat.RGBA_8888,3);
        sink.setOnImageAvailableListener(new android.media.ImageReader.OnImageAvailableListener(){
          public void onImageAvailable(android.media.ImageReader reader){
            // Drain the unused surface without reading any of its pixels.
            try{android.media.Image image=reader.acquireLatestImage();if(image!=null)image.close();}
            catch(IllegalStateException ignored){}
          }
        },new Handler(Looper.getMainLooper()));
        android.hardware.display.DisplayManager dm=activity.getSystemService(android.hardware.display.DisplayManager.class);
        int flags=android.hardware.display.DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY|
                  android.hardware.display.DisplayManager.VIRTUAL_DISPLAY_FLAG_PRESENTATION;
        isolated=dm.createVirtualDisplay("Private Recall",648,840,160,sink.getSurface(),flags);
        need(isolated!=null&&isolated.getDisplay().isValid());
        need((isolated.getDisplay().getFlags()&android.view.Display.FLAG_PRIVATE)!=0);
        display=new android.app.Presentation(activity,isolated.getDisplay());
        android.widget.FrameLayout frame=new android.widget.FrameLayout(display.getContext());
        BoardActivity.Panel view=activity.new Panel(display.getContext());
        frame.addView(view,new android.widget.FrameLayout.LayoutParams(W,H,android.view.Gravity.CENTER));
        display.setContentView(frame);display.show();
        window=display.getWindow();
        board=view;
        virtual=true;
      }catch(RuntimeException ex){fallback=1;board=activity.panel;}
    }});
  }
  Eye.Scene see()throws Exception{
    point="frame";
    final Bitmap image=Bitmap.createBitmap(W,H,Bitmap.Config.ARGB_8888);
    try{
      if(fallback==0){
        final CountDownLatch ready=new CountDownLatch(1);
        final int old=board.paints;
        main(new Runnable(){public void run(){
          if(!board.isAttachedToWindow()||!board.isShown()||board.getWindowToken()==null){fallback=2;return;}
          board.invalidate();
          board.postOnAnimation(new Runnable(){public void run(){board.postOnAnimation(new Runnable(){public void run(){ready.countDown();}});}});
        }});
        if(fallback==0&&(!ready.await(2,TimeUnit.SECONDS)||board.paints<=old))fallback=3;
      }
      if(fallback==0){
        final CountDownLatch completed=new CountDownLatch(1);
        status=-1;point="copy";
        main(new Runnable(){public void run(){
          int[] p=new int[2];
          board.getLocationInWindow(p);
          Rect r=new Rect(p[0],p[1],p[0]+board.getWidth(),p[1]+board.getHeight());
          need(window!=null&&window.getDecorView()==board.getRootView()&&window==display.getWindow());
          need(board.getDisplay().getDisplayId()==isolated.getDisplay().getDisplayId());
          if(r.width()<=0||r.height()<=0){fallback=4;return;}
          try{
            PixelCopy.request(window,r,image,new PixelCopy.OnPixelCopyFinishedListener(){public void onPixelCopyFinished(int code){status=code;completed.countDown();}},new Handler(Looper.getMainLooper()));
          }catch(IllegalArgumentException ex){fallback=5;}
        }});
        if(fallback==0){
          need(completed.await(4,TimeUnit.SECONDS));
          if(status!=PixelCopy.SUCCESS)fallback=6;
          else pixelFrames++;
        }
      }
      need(fallback==0);
      image.getPixels(pixels,0,W,0,0,W,H);
    }finally{image.recycle();}
    shots++;point="decode";
    return eye.read(pixels,W,H);
  }
  void touch(Eye.Hit button){
    need(button!=null);
    point="touch";
    main(new Runnable(){public void run(){
      float x=button.x*board.getWidth()/(float)W,y=button.y*board.getHeight()/(float)H;
      need(x>0&&y>0&&x<board.getWidth()&&y<board.getHeight());
      long t=SystemClock.uptimeMillis();
      for(int action:new int[]{MotionEvent.ACTION_DOWN,MotionEvent.ACTION_UP}){
        MotionEvent e=MotionEvent.obtain(t,SystemClock.uptimeMillis(),action,x,y,0);
        try{need(board.dispatchTouchEvent(e));}finally{e.recycle();}
      }
    }});
    acts++;
  }
  Eye.Scene check(int want,int version)throws Exception{
    Eye.Scene s=see();
    point="readback";
    need(s.ready()&&s.selected()==want&&s.version==version);
    return s;
  }
  // These are fixtures for the renderer only. Nothing in Lease has access to
  // the fixture, the board, the target order or the instrumentation.
  static int length(int task){return new int[]{2,9,16}[task/4];}
  static int cue(int task,int n){
    int k=task%4,len=length(task);
    if(n+2==len)return k/2;
    if(n+1==len)return k%2;
    return ((n*17+k*53+len*7)^(n*n*41))>>>2&1;
  }
  void displayCue(final int key){
    main(new Runnable(){public void run(){board.cue=key;}});
  }
  int[] observe(int task)throws Exception{
    open(task*4,true);
    Lease.Relay[] live=new Lease.Relay[4];
    for(int arm=0;arm<4;arm++)live[arm]=model.new Relay(arm);
    int[] last=new int[4];
    for(int t=0;t<length(task);t++){
      displayCue(cue(task,t));
      Eye.Scene pulse=see();
      need(pulse.valid&&(pulse.cue==0||pulse.cue==1)&&pulse.status.isEmpty()&&pulse.version==0);
      displayCue(-1);
      check(0,0); // Event and blank physically observed, both precede the next bit.
      long start=System.nanoTime();
      for(int arm=0;arm<4;arm++)last[arm]=live[arm].push(pulse.cue);
      nanos+=System.nanoTime()-start;
    }
    for(Lease.Relay r:live){writes+=r.writes;renewals+=r.renewals;steps+=r.steps;}
    return last;
  }
  int act(int choice,Eye.Scene s)throws Exception{
    int first=choice>>1,next=choice&1;
    final int blockedKey=first;
    main(new Runnable(){public void run(){board.blocked=blockedKey;}});
    int before=acts;
    Eye.Scene incomplete=see();
    need(!incomplete.ready()&&before==acts);blocked++;
    main(new Runnable(){public void run(){board.blocked=-1;board.ignoreOnce=true;}});
    s=check(0,0);touch(s.target[first]);
    s=check(0,0);retried++;
    touch(s.target[first]);
    s=check(first+1,0);touch(s.target[next]);
    int sequence=(first+1)*10+next+1;
    s=check(sequence,0);
    touch(s.target[7]);
    s=check(sequence,1);
    recalls++;
    return s.selected();
  }
  void intake(int task)throws Exception{
    int[] choice=observe(task);
    int[] seen=new int[4];
    Eye.Scene ref=null;
    for(int j=0;j<4;j++){
      if(j>0)open(task*4+j,true);
      Eye.Scene start=check(0,0);
      if(j==0)ref=start;
      else{
        for(int i=0;i<9;i++){
          need(start.target[i].x==ref.target[i].x&&start.target[i].y==ref.target[i].y);
        }
        sameLayout++;
      }
      seen[j]=act(choice[j],start);
    }
    // Evaluate at the end only, once every arm is persisted and visually read back.
    int goal=10*(1+task%4/2)+1+task%2;
    for(int j=0;j<4;j++)if(seen[j]==goal)exact[j]++;
    if(seen[0]!=seen[1])changes++;
    if(seen[0]/10!=seen[1]/10)firstChanges++;
    if(seen[0]%10!=seen[1]%10)nextChanges++;
    need(seen[3]==seen[0]&&seen[1]==seen[2]);
  }
  void verifyStage(int i)throws Exception{
    open(i,false);
    if("read".equals(phase)){check(0,2);return;}
    Eye.Scene s=see();
    need(s.ready()&&s.selected()>=10&&s.version==1);
    if("interrupt".equals(phase)){
      main(new Runnable(){public void run(){board.simulateRollback=true;}});
      touch(s.target[8]);
      check(s.selected(),1);
    }else{
      need("undo".equals(phase));
      touch(s.target[8]);
      s=check(0,2);
      touch(s.target[8]);
      check(0,2);
    }
  }
  String digest()throws Exception{
    MessageDigest m=MessageDigest.getInstance("SHA-256");
    try(SQLiteDatabase db=SQLiteDatabase.openDatabase(getTargetContext().getDatabasePath(BoardActivity.DB).getAbsolutePath(),null,SQLiteDatabase.OPEN_READONLY);
        Cursor r=db.rawQuery("SELECT id,seq,v FROM pick ORDER BY id",null)){
      need(db.isReadOnly()&&db.isDatabaseIntegrityOk());
      for(int i=0;i<N;i++){
        need(r.moveToNext()&&r.getInt(0)==i);
        for(int j=0;j<3;j++)m.update((byte)r.getInt(j));
      }
      need(!r.moveToNext());
    }
    StringBuilder out=new StringBuilder();
    for(byte k:m.digest())out.append(Integer.toHexString((k&255)|256).substring(1));
    return out.toString();
  }
  public void onCreate(Bundle args){super.onCreate(args);phase=args.getString("stage");start();}
  public void onStart(){
    Bundle out=new Bundle();int code=Activity.RESULT_CANCELED;
    try{
      need("ingest".equals(phase)||"interrupt".equals(phase)||"undo".equals(phase)||"read".equals(phase));
      Intent intent=new Intent(getTargetContext(),BoardActivity.class);
      intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS|Intent.FLAG_ACTIVITY_NO_ANIMATION);
      activity=(BoardActivity)startActivitySync(intent);
      board=activity.panel;
      need(activity.getPackageName().equals(getTargetContext().getPackageName()));
      waitForIdleSync();initDisplay();waitForIdleSync();
      need(virtual&&fallback==0);
      if("ingest".equals(phase)){
        point="weights";model=new Lease(getTargetContext().getAssets().open("lease.dat"));
        long t=System.nanoTime();
        point="audit";String digest=model.audit(null);
        out.putString("numeric",digest);
        out.putString("model",Lease.HASH);
        out.putString("audit_us",Long.toString((System.nanoTime()-t)/1000));
        for(int i=0;i<N/4;i++)intake(i);
        out.putString("behavior",writes+"_"+steps+"_"+renewals+"_"+changes+"_"+firstChanges+"_"+nextChanges+"_"+sameLayout+"_"+exact[0]+"_"+exact[1]+"_"+exact[2]+"_"+exact[3]+"_"+(nanos/1000));
      }else for(int i=0;i<N;i++)verifyStage(i);
      need(acts==board.downs&&acts==board.ups&&shots==drawFrames+pixelFrames);
      if("ingest".equals(phase))need(board.applied==N&&board.ignored==N&&recalls==N&&blocked==N);
      if("interrupt".equals(phase))need(board.rolled==N);
      if("undo".equals(phase))need(board.undone==N&&board.replayed==N);
      out.putString("state",digest());out.putString("phase",phase);
      out.putString("counts",shots+"_"+acts+"_"+board.applied+"_"+board.undone+"_"+board.rolled+"_"+board.replayed+"_"+blocked+"_"+retried+"_"+recalls+"_"+pixelFrames+"_"+drawFrames+"_"+(virtual?1:0)+"_"+fallback);
      out.putString("status","VERIFIED");
      code=Activity.RESULT_OK;
    }catch(Throwable t){
      out.putString("diagnostic",point+"_"+t.getClass().getSimpleName()+"_"+shots+"_"+acts+"_"+(status+1));
    }finally{
      if(activity!=null)runOnMainSync(new Runnable(){public void run(){if(display!=null&&display.isShowing())display.dismiss();if(isolated!=null)isolated.release();if(sink!=null)sink.close();activity.finishAndRemoveTask();}});
    }
    finish(code,out);
  }
}