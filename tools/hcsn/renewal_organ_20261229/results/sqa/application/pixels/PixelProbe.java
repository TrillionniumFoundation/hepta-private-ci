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
  static final int N=14,W=432,H=620;
  final Eye eye=new Eye();
  final int[] pixels=new int[W*H];
  BoardActivity activity;
  BoardActivity.Panel board;
  String phase;
  int shots,acts,fixed,blocked,recalls,noMemory,lastOnly,retried,pcerr,draws;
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
  Eye.Scene see()throws Exception{
    point="frame";
    final CountDownLatch ready=new CountDownLatch(1);
    final int old=board.paints;
    main(new Runnable(){public void run(){
      need(board.isAttachedToWindow()&&board.isShown()&&board.getWindowToken()!=null&&board.getWidth()>0&&board.getHeight()>0);
      board.invalidate();
      board.postOnAnimation(new Runnable(){public void run(){board.postOnAnimation(new Runnable(){public void run(){ready.countDown();}});}});
    }});
    need(ready.await(4,TimeUnit.SECONDS)&&board.paints>old);draws++;
    final Bitmap image=Bitmap.createBitmap(W,H,Bitmap.Config.ARGB_8888);
    try{
      final CountDownLatch completed=new CountDownLatch(1);
      status=-1;
      point="copy";
      main(new Runnable(){public void run(){
        int[] p=new int[2];
        board.getLocationInWindow(p);
        Rect r=new Rect(p[0],p[1],p[0]+board.getWidth(),p[1]+board.getHeight());
        need(activity.getWindow().getDecorView()==board.getRootView());
        PixelCopy.request(activity.getWindow(),r,image,new PixelCopy.OnPixelCopyFinishedListener(){public void onPixelCopyFinished(int code){status=code;completed.countDown();}},new Handler(Looper.getMainLooper()));
      }});
      need(completed.await(4,TimeUnit.SECONDS));
      if(status!=PixelCopy.SUCCESS)pcerr++;
      need(status==PixelCopy.SUCCESS);
      image.getPixels(pixels,0,W,0,0,W,H);
    }finally{image.recycle();}
    shots++;
    point="decode";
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
  int expected(int id){return (1+id%7)*10+1+(id+1+3*(id/7))%7;}
  void intake(int i)throws Exception{
    open(i,true);
    Eye.Memory m=new Eye.Memory();
    final int a=i%7,b=(i+1+3*(i/7))%7;
    main(new Runnable(){public void run(){board.cue=a;}});m.feed(see());
    main(new Runnable(){public void run(){board.cue=b;}});m.feed(see());
    main(new Runnable(){public void run(){board.cue=-1;}});
    Eye.Scene s=null;
    for(int j=0;j<1+i%3;j++){s=check(0,0);m.feed(s);}
    // No access to the original cue in this selection step.
    int first=m.choose(0),next=m.choose(1);
    need(first>=0&&next>=0&&first!=next);
    int wanted=(first+1)*10+next+1;
    if(s.cue>=0&&s.cue==first&&s.cue==next)noMemory++;
    if(next==first)lastOnly++;
    // Actual fixed row-major taps into the same private, unsaved draft.
    for(int d:new int[]{first,next})touch(new Eye.Hit(73+137*(d%3),237+140*(d/3),d));
    Eye.Scene blind=see();
    need(blind.ready()&&blind.version==0);
    if(blind.selected()==expected(i))fixed++;
    open(i,false);check(0,0);
    main(new Runnable(){public void run(){board.blocked=first;}});
    int was=acts;
    Eye.Scene missing=see();
    if(missing.ready())throw new IllegalStateException();
    need(was==acts);blocked++;
    main(new Runnable(){public void run(){board.blocked=-1;board.ignoreOnce=true;}});
    s=check(0,0);touch(s.target[first]);
    s=check(0,0);retried++;
    touch(s.target[first]);
    s=check(first+1,0);
    touch(s.target[next]);
    s=check(wanted,0);
    touch(s.target[7]);
    s=check(wanted,1);
    need(s.selected()==expected(i));
    recalls++;
  }
  void verifyStage(int i)throws Exception{
    open(i,false);
    if("read".equals(phase)){check(0,2);return;}
    Eye.Scene s=check(expected(i),1);
    if("interrupt".equals(phase)){
      main(new Runnable(){public void run(){board.simulateRollback=true;}});
      touch(s.target[8]);
      check(expected(i),1);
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
      waitForIdleSync();
      for(int i=0;i<N;i++){
        if("ingest".equals(phase))intake(i);else verifyStage(i);
      }
      need(acts==board.downs&&acts==board.ups&&shots==draws&&pcerr==0);
      if("ingest".equals(phase))need(board.applied==N&&board.ignored==N&&recalls==N&&blocked==N);
      if("interrupt".equals(phase))need(board.rolled==N);
      if("undo".equals(phase))need(board.undone==N&&board.replayed==N);
      out.putString("state",digest());out.putString("phase",phase);
      out.putString("counts",shots+"_"+acts+"_"+board.applied+"_"+board.undone+"_"+board.rolled+"_"+board.replayed+"_"+blocked+"_"+retried+"_"+recalls+"_"+fixed+"_"+lastOnly+"_"+noMemory);
      out.putString("status","VERIFIED");
      code=Activity.RESULT_OK;
    }catch(Throwable t){
      out.putString("diagnostic",point+"_"+t.getClass().getSimpleName()+"_"+shots+"_"+acts+"_"+(status+1));
    }finally{
      if(activity!=null)runOnMainSync(new Runnable(){public void run(){activity.finishAndRemoveTask();}});
    }
    finish(code,out);
  }
}