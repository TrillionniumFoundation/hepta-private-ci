package org.hepta.pixels;
import android.app.Activity;
import android.os.Bundle;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.view.View;
import android.view.MotionEvent;
import android.view.Gravity;
import android.widget.FrameLayout;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import java.util.Random;

public final class BoardActivity extends Activity {
  static final String DB="picks.db";
  Panel panel;
  SQLiteDatabase db;
  @Override public void onCreate(Bundle b){
    super.onCreate(b);
    db=openOrCreateDatabase(DB,Context.MODE_PRIVATE,null);
    db.execSQL("CREATE TABLE IF NOT EXISTS pick(id INTEGER PRIMARY KEY,seq INTEGER NOT NULL,v INTEGER NOT NULL)");
    FrameLayout frame=new FrameLayout(this);
    frame.setBackgroundColor(Color.rgb(241,245,248));
    panel=new Panel(this);
    frame.addView(panel,new FrameLayout.LayoutParams(432,620,Gravity.CENTER));
    setContentView(frame);
  }
  @Override protected void onDestroy(){if(db!=null)db.close();super.onDestroy();}
  final class Panel extends View {
    final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    final RectF[] rect=new RectF[9];
    final String[] strokes={"abcdef","bc","abdeg","abcdg","bcfg","acdfg","acdefg","abcefg","bcdef"};
    int id=-1,cue=-1,blocked=-1,seq,version,down=-1;
    boolean simulateRollback=false,ignoreOnce=false;
    int applied,undone,replayed,rolled,downs,ups,ignored;
    Throwable failure;
    volatile int paints;
    Panel(Context context){super(context);setClickable(true);}
    void open(int task,boolean init){
      id=task;cue=-1;blocked=-1;down=-1;simulateRollback=false;ignoreOnce=false;
      if(init)db.execSQL("INSERT INTO pick VALUES(?,0,0)",new Object[]{id});
      refresh();
      Random random=new Random(712831L+7919L*(id/4));
      int[] permutation={0,1,2,3,4,5,6,7,8};
      for(int i=8;i>0;i--){
        int j=random.nextInt(i+1),a=permutation[j];
        permutation[j]=permutation[i];permutation[i]=a;
      }
      for(int i=0;i<9;i++){
        float x=17+137*(i%3)+random.nextInt(11),y=184+140*(i/3)+random.nextInt(12);
        rect[permutation[i]]=new RectF(x,y,x+97+random.nextInt(22),y+90+random.nextInt(20));
      }
      invalidate();
    }
    void refresh(){
      try(Cursor c=db.rawQuery("SELECT seq,v FROM pick WHERE id=?",new String[]{Integer.toString(id)})){
        if(!c.moveToFirst())throw new IllegalStateException();
        seq=c.getInt(0);version=c.getInt(1);
        if(c.moveToNext())throw new IllegalStateException();
      }
    }
    void perform(int key){
      if(ignoreOnce){ignoreOnce=false;ignored++;return;}
      if(key<7){if(version==0&&seq<10)seq=10*seq+1+key;return;}
      if(key==7&&seq<10)return;
      boolean save=key==7;
      db.beginTransaction();
      try(SQLiteStatement s=db.compileStatement(save?
         "UPDATE pick SET seq=?,v=1 WHERE id=? AND v=0 AND seq=0":
         "UPDATE pick SET seq=0,v=2 WHERE id=? AND v=1 AND seq=?")){
        s.bindLong(1,save?seq:id);s.bindLong(2,save?id:seq);
        int effected=s.executeUpdateDelete();
        if(simulateRollback){
          if(save||effected!=1)throw new IllegalStateException();
          rolled++;
        }else{
          if(effected==0)replayed++;else if(save)applied++;else undone++;
          db.setTransactionSuccessful();
        }
      }finally{db.endTransaction();}
      refresh();
    }
    int find(float x,float y){
      if(id<0||cue!=-1||blocked!=-1)return -1;
      for(int k=0;k<rect.length;k++)if(rect[k].contains(x*432f/getWidth(),y*620f/getHeight()))return k;
      return -1;
    }
    @Override public boolean onTouchEvent(MotionEvent e){
      int k=find(e.getX(),e.getY());
      if(e.getAction()==MotionEvent.ACTION_DOWN){down=k;downs++;return true;}
      if(e.getAction()==MotionEvent.ACTION_UP){
        ups++;
        if(k>=0&&k==down)try{perform(k);}catch(Throwable x){failure=x;}
        down=-1;invalidate();return true;
      }
      if(e.getAction()==MotionEvent.ACTION_CANCEL)down=-1;
      return true;
    }
    void tile(Canvas c,RectF box,int key,int ink){
      paint.setStyle(Paint.Style.FILL);paint.setColor(ink);
      c.drawRoundRect(box,8,8,paint);
      if(key<0)return;
      float x=box.left,y=box.top,w=box.width(),h=box.height();
      float l=x+.26f*w,r=x+.74f*w,t=y+.16f*h,m=y+.50f*h,b=y+.84f*h;
      String z=strokes[key];paint.setColor(Color.WHITE);
      paint.setStrokeWidth(Math.min(w,h)*.095f);paint.setStrokeCap(Paint.Cap.ROUND);
      if(z.indexOf('a')!=-1)c.drawLine(l,t,r,t,paint);
      if(z.indexOf('b')!=-1)c.drawLine(r,t,r,m,paint);
      if(z.indexOf('c')!=-1)c.drawLine(r,m,r,b,paint);
      if(z.indexOf('d')!=-1)c.drawLine(l,b,r,b,paint);
      if(z.indexOf('e')!=-1)c.drawLine(l,m,l,b,paint);
      if(z.indexOf('f')!=-1)c.drawLine(l,t,l,m,paint);
      if(z.indexOf('g')!=-1)c.drawLine(l,m,r,m,paint);
    }
    void label(Canvas c,String s,float x,float y,int size){
      paint.setColor(Color.rgb(37,53,76));paint.setTextSize(size);
      paint.setTextAlign(Paint.Align.CENTER);paint.setStyle(Paint.Style.FILL);
      c.drawText(s,x,y,paint);
    }
    @Override public void onDraw(Canvas c){
      c.drawColor(Color.rgb(241,245,248));
      if(id<0)return;
      c.save();c.scale(getWidth()/432f,getHeight()/620f);
      label(c,"Recall final two bits",127,26,18);
      label(c,version==0?"Draft":version==1?"Saved":"Undone",302,26,17);
      if(version!=0)tile(c,new RectF(355,10,397,30),-1,version==1?Color.rgb(187,50,102):Color.rgb(233,173,45));
      int muted=Color.rgb(215,222,230);
      tile(c,new RectF(28,55,120,154),cue,cue<0?muted:Color.rgb(131,78,210));
      int u=seq==0?-1:seq<10?seq-1:seq/10-1,v=seq<10?-1:seq%10-1;
      int orange=Color.rgb(222,98,45);
      tile(c,new RectF(184,55,272,154),u,u<0?muted:orange);
      tile(c,new RectF(306,55,394,154),v,v<0?muted:orange);
      label(c,"Cue",74,173,14);label(c,"First",228,173,14);label(c,"Next",350,173,14);
      for(int i=0;i<9;i++){
        int color=(id/4)%2==0?Color.rgb(34,110,206):Color.rgb(26,144,129);
        if(i==blocked)tile(c,rect[i],-1,muted);else tile(c,rect[i],i,color);
        if(i>=7)label(c,i==7?"Apply":"Undo",rect[i].centerX(),rect[i].bottom+17,15);
      }
      c.restore();paints++;
    }
  }
}