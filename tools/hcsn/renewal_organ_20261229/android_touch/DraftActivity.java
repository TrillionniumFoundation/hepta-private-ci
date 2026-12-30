package org.hepta.research.keylab1230;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.view.MotionEvent;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.util.Random;

/** Displays a fresh permuted keypad. The activity is never given an answer. */
public final class DraftActivity extends Activity {
    private static final String[] CODES={"abcdef","bc","abdeg","abcdg","bcfg",
                                      "acdfg","acdefg","abc","abcdefg","abcdfg"};
    private static final int[][] BOX={{15,6,41,11},{42,12,47,35},{42,42,47,65},{15,66,41,71},
                                      {9,42,14,65},{9,12,14,35},{15,36,41,41}};
    private SQLiteDatabase db;
    private static final String NAME="local_keys.db";
    private int seq=-1,down=-1,round=-1;
    private final int[] order=new int[10];
    private final Random r=new Random(672380942L);
    private Keys view;
    private int written=0;
    private static void check(boolean b){if(!b)throw new IllegalStateException();}

    public void onCreate(Bundle state){
        super.onCreate(state);
        db=openOrCreateDatabase(NAME,MODE_PRIVATE,null);
        db.execSQL("CREATE TABLE local_keys(n INTEGER PRIMARY KEY,d INTEGER CHECK(d>=0 AND d<=9))");
        view=new Keys();
        setContentView(view);
    }
    public void next(int i) {
        check(i==seq+1 && written==i);
        seq=i;
        down=-1;
        for(int j=0;j<10;j++){
            int k=r.nextInt(j+1);
            order[j]=order[k];
            order[k]=j;
        }
        view.invalidate();
    }
    public boolean ready(){return view.hasWindowFocus() && view.getWidth()>=360 && view.getHeight()>=214;}
    public int count(){return written;}
    public byte[] reopen(){
        db.close();
        byte[] out=new byte[written];int n=0;
        try(SQLiteDatabase f=SQLiteDatabase.openDatabase(getDatabasePath(NAME).getPath(),null,
                                  SQLiteDatabase.OPEN_READONLY)){
            try(Cursor c=f.rawQuery("PRAGMA integrity_check",null)){
                check(c.moveToFirst() && "ok".equals(c.getString(0)) && !c.moveToNext());
            }
            try(Cursor c=f.rawQuery("SELECT n,d FROM local_keys ORDER BY n",null)){
                while(c.moveToNext()){check(c.getInt(0)==n);out[n++]=(byte)c.getInt(1);}
            }
        }
        check(n==written && deleteDatabase(NAME));
        return out;
    }
    private final class Keys extends View {
        private final Paint brush=new Paint();
        Keys(){super(DraftActivity.this);setLayerType(LAYER_TYPE_SOFTWARE,null);brush.setAntiAlias(false);}
        private void box(Canvas c,int x,int y,int w,int h,int argb){
            brush.setColor(argb);c.drawRect(x,y,x+w,y+h,brush);
        }
        protected void onDraw(Canvas c) {
            c.drawColor(0xff132030);
            if(seq<0)return;
            c.save();
            c.translate((getWidth()-360)/2,(getHeight()-214)/2);
            box(c,0,0,360,214,0xff142d44);
            // A visible challenge records the frame, independent of answer labels.
            box(c,0,0,13,7,0xffff00dd);
            box(c,347,0,13,7,0xff00ffcc);
            for(int j=0;j<9;j++)
                box(c,30+j*30,0,22,7,((seq>>j)&1)!=0?0xffffffff:0xff000000);
            for(int j=0;j<10;j++) {
                int x=8+(j%5)*70,y=24+(j/5)*94;
                box(c,x-3,y-2,62,82,0xff192e46);
                String code=CODES[order[j]];
                for(int k=0;k<7;k++) if(code.indexOf((char)('a'+k))>=0) {
                    int[] b=BOX[k];
                    box(c,x+b[0],y+b[1],b[2]-b[0],b[3]-b[1],0xfffaf9e9);
                }
            }
            c.restore();
        }
        private int hit(MotionEvent e){
            float x=e.getX()-(getWidth()-360)/2,y=e.getY()-(getHeight()-214)/2;
            for(int j=0;j<10;j++){
                float dx=x-8-(j%5)*70,dy=y-24-(j/5)*94;
                if(dx>=0 && dx<56 && dy>=0 && dy<78)return j;
            }
            return -1;
        }
        @Override public boolean onTouchEvent(MotionEvent ev){
            if(!ready() || seq<0 || ev.getPointerCount()!=1)return false;
            int j=hit(ev);
            switch(ev.getActionMasked()){
            case MotionEvent.ACTION_DOWN:
                down=j;round=seq;return j>=0;
            case MotionEvent.ACTION_CANCEL:
                down=-1;return true;
            case MotionEvent.ACTION_UP:
                int was=down;down=-1;
                if(j>=0 && j==was && round==seq && written==seq) {
                    db.execSQL("INSERT INTO local_keys VALUES(?,?)",new Object[]{seq,order[j]});
                    written++;
                }
                return true;
            default:return true;
            }
        }
    }
}
