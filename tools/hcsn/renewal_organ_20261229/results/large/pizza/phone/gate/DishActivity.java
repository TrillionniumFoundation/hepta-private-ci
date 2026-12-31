package org.hepta.dishpanel;

import android.app.Activity;
import android.os.Bundle;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.view.MotionEvent;
import android.view.View;
import android.graphics.Canvas;
import android.graphics.Paint;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

public final class DishActivity extends Activity implements DishBoard.Store {
  static final String DB="choices.db";
  SQLiteDatabase db;
  int staged,confirmed,reverted,aborted;
  @Override public void onCreate(Bundle b){
    super.onCreate(b);
    // No test controls are placed on the default display.
    db=openOrCreateDatabase(DB,Context.MODE_PRIVATE,null);
    db.execSQL("CREATE TABLE IF NOT EXISTS picks(id INTEGER PRIMARY KEY,v INTEGER NOT NULL,seq TEXT NOT NULL)");
  }
  @Override protected void onDestroy(){if(db!=null)db.close();super.onDestroy();}
  @Override public String get(int id){
    try(Cursor c=db.rawQuery("SELECT v,seq FROM picks WHERE id=?",new String[]{Integer.toString(id)})){
      if(!c.moveToFirst())return "";
      String value=Integer.toString(c.getInt(0))+c.getString(1);DishFlow.need(!c.moveToNext());return value;
    }
  }
  @Override public void change(int id,String word,int from,boolean rollback){
    DishFlow.need(DishBoard.bind(id,word)>0&&from>=0&&from<=2&&(!rollback||from==2));
    String command=from==0?"INSERT INTO picks(id,seq,v) VALUES(?,?,1)":
       (from==1?"UPDATE picks SET v=2 WHERE id=? AND seq=? AND v=1":
                "UPDATE picks SET v=3,seq='' WHERE id=? AND seq=? AND v=2");
    db.beginTransaction();
    try(SQLiteStatement stmt=db.compileStatement(command)){
      stmt.bindLong(1,id);stmt.bindString(2,word);
      if(from==0)DishFlow.need(stmt.executeInsert()>=0);
      else DishFlow.need(stmt.executeUpdateDelete()==1);
      if(rollback)aborted++;
      else {db.setTransactionSuccessful();if(from==0)staged++;else if(from==1)confirmed++;else reverted++;}
    }finally{db.endTransaction();}
  }
  String receipt()throws Exception{
    MessageDigest hash=MessageDigest.getInstance("SHA-256");
    try(SQLiteDatabase ro=SQLiteDatabase.openDatabase(getDatabasePath(DB).getAbsolutePath(),null,SQLiteDatabase.OPEN_READONLY);
        Cursor rows=ro.rawQuery("SELECT id,v,seq FROM picks ORDER BY id",null)){
      DishFlow.need(ro.isReadOnly()&&ro.isDatabaseIntegrityOk());
      while(rows.moveToNext()){
        byte[] row=(rows.getInt(0)+"|"+rows.getInt(1)+"|"+rows.getString(2)+"\n").getBytes(StandardCharsets.US_ASCII);
        hash.update(row);
      }
    }
    return DishFlow.hex(hash.digest());
  }
  final class Panel extends View implements DishBoard.Ink{
    final DishBoard model=new DishBoard(DishActivity.this);
    final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
    Canvas canvas;
    volatile int paints;
    int down,up;
    Panel(Context cx){super(cx);setClickable(true);}
    public void box(int x,int y,int w,int h,int round,int color){
      pen.setColor(0xff000000|color);
      canvas.drawRoundRect(x,y,x+w,y+h,round,round,pen);
    }
    public void text(String s,int x,int y,int size,int rgb){
      pen.setColor(0xff000000|rgb);pen.setTextSize(size);pen.setTextAlign(Paint.Align.CENTER);
      canvas.drawText(s,x,y,pen);
    }
    @Override protected void onDraw(Canvas c){
      canvas=c;
      try{c.save();c.scale(getWidth()/432f,getHeight()/620f);model.draw(this);c.restore();paints++;}
      finally{canvas=null;}
    }
    @Override public boolean onTouchEvent(MotionEvent e){
      int x=(int)(e.getX()*432/getWidth()),y=(int)(e.getY()*620/getHeight());
      if(e.getAction()==MotionEvent.ACTION_DOWN){down++;model.press(x,y);return true;}
      if(e.getAction()==MotionEvent.ACTION_UP){
        up++;
        try{model.release(x,y);}catch(Exception bad){throw new IllegalStateException("local store",bad);}
        invalidate();return true;
      }
      return true;
    }
  }
}
