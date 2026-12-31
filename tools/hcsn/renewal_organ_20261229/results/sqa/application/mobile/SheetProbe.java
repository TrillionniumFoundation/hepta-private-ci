package org.hepta.sheet;
import android.app.Activity;
import android.app.Instrumentation;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.os.Bundle;
import java.io.ByteArrayOutputStream;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;

public final class SheetProbe extends Instrumentation {
  static final int N=12276,D=501;
  String phase;
  File path;
  byte[][] sizes=new byte[N][3], a=new byte[N][], b=new byte[N][];
  static void need(boolean x){if(!x)throw new IllegalStateException();}
  static String hex(byte[] v) {
    StringBuilder s=new StringBuilder();
    for(byte x:v){s.append(Character.forDigit((x&255)>>4,16));s.append(Character.forDigit(x&15,16));}
    return s.toString();
  }
  public void onCreate(Bundle args){super.onCreate(args);phase=args.getString("stage");start();}
  boolean changes(int i){return !Arrays.equals(a[i],b[i]);}
  String load()throws Exception {
    byte[] compressed;
    try(InputStream in=getTargetContext().getAssets().open("wire.bin")){
      byte[] buf=new byte[2048];
      ByteArrayOutputStream os=new ByteArrayOutputStream();
      int n;
      while((n=in.read(buf))>0){os.write(buf,0,n);need(os.size()<=1048576);}
      compressed=os.toByteArray();
    }
    try(DataInputStream d=new DataInputStream(new GZIPInputStream(new ByteArrayInputStream(compressed)))){
      need(d.readInt()==0x43414c31);
      int last=0,episodes=0,edits=0;
      for(int i=0;i<N;i++){
        d.readFully(sizes[i]);
        int r=sizes[i][0],c=sizes[i][1],t=sizes[i][2];
        need(r>0&&r<=30&&c>0&&c<=10&&t>0&&t<=8&&(t==1||t==last+1));
        if(t==1)episodes++;
        else need(Arrays.equals(new byte[]{(byte)r,(byte)c,(byte)last},sizes[i-1]));
        last=t;
        int bytes=(r*c+7)/8, tail=(r*c)%8;
        a[i]=new byte[bytes];b[i]=new byte[bytes];
        d.readFully(a[i]);d.readFully(b[i]);
        if(tail!=0)need(((a[i][bytes-1]|b[i][bytes-1])&255)>>tail==0);
        if(changes(i))edits++;
      }
      need(d.read()==-1&&episodes==4257&&edits==D);
    }
    return hex(MessageDigest.getInstance("SHA-256").digest(compressed));
  }
  SQLiteDatabase db(boolean read){
    return SQLiteDatabase.openDatabase(path.getAbsolutePath(),null,read?SQLiteDatabase.OPEN_READONLY:SQLiteDatabase.OPEN_READWRITE);
  }
  void create(){
    need(!path.exists());
    try(SQLiteDatabase sql=getTargetContext().openOrCreateDatabase("cells.db",0,null)){
      sql.beginTransaction();
      try{
        sql.execSQL("CREATE TABLE pick(i INTEGER PRIMARY KEY, shape BLOB NOT NULL, start BLOB NOT NULL, currentset BLOB NOT NULL, version INTEGER NOT NULL)");
        try(SQLiteStatement st=sql.compileStatement("INSERT INTO pick VALUES(?,?,?,?,0)")){
          for(int i=0;i<N;i++){
            st.bindLong(1,i);st.bindBlob(2,sizes[i]);st.bindBlob(3,a[i]);st.bindBlob(4,a[i]);
            need(st.executeInsert()==i);
          }
        }
        sql.setTransactionSuccessful();
      }finally{sql.endTransaction();}
    }
  }
  String check(int stage)throws Exception{
    MessageDigest sum=MessageDigest.getInstance("SHA-256");
    try(SQLiteDatabase sql=db(true);Cursor r=sql.rawQuery("SELECT * FROM pick ORDER BY i",null)){
      need(sql.isReadOnly()&&sql.isDatabaseIntegrityOk());
      for(int i=0;i<N;i++){
        need(r.moveToNext()&&r.getInt(0)==i&&Arrays.equals(r.getBlob(1),sizes[i])&&Arrays.equals(r.getBlob(2),a[i]));
        int v=r.getInt(4);byte[] value=r.getBlob(3);
        need(v==(changes(i)?stage:0)&&Arrays.equals(value,stage==1?b[i]:a[i]));
        sum.update((byte)(i>>8));sum.update((byte)i);sum.update(r.getBlob(1));sum.update((byte)v);sum.update(value);
      }
      need(!r.moveToNext());
    }
    return hex(sum.digest());
  }
  void transition(boolean undo,boolean commit,boolean replay){
    try(SQLiteDatabase sql=db(false)){
      sql.beginTransaction();
      String statement=undo?
        "UPDATE pick SET currentset=start,version=2 WHERE i=? AND version=1 AND currentset=?":
        "UPDATE pick SET currentset=?,version=1 WHERE i=? AND version=0 AND currentset=?";
      int n=0;
      try(SQLiteStatement st=sql.compileStatement(statement)){
        for(int i=0;i<N;i++)if(changes(i)){
          int k=1;
          if(!undo)st.bindBlob(k++,b[i]);
          st.bindLong(k++,i);
          st.bindBlob(k,undo?a[i]:b[i]);
          need(st.executeUpdateDelete()==0);
          st.bindBlob(k,undo?b[i]:a[i]);
          need(st.executeUpdateDelete()==(replay?0:1));
          n++;
          if(!commit&&n==250)break;
        }
        need(n==(commit?D:250));
        if(commit)sql.setTransactionSuccessful();
      }finally{sql.endTransaction();}
    }
  }
  public void onStart(){
    Bundle r=new Bundle();
    try{
      path=getTargetContext().getDatabasePath("cells.db");
      r.putString("wire",load());
      int s;
      if("ingest".equals(phase)){create();s=0;}
      else if("edit".equals(phase)){
        String h=check(0);
        transition(false,false,false);
        need(h.equals(check(0)));
        transition(false,true,false);
        transition(false,true,true);s=1;
      }else if("undo".equals(phase)){
        String h=check(1);
        transition(true,false,false);
        need(h.equals(check(1)));
        transition(true,true,false);
        transition(true,true,true);s=2;
      }else if("read".equals(phase)){s=2;}
      else throw new IllegalArgumentException();
      r.putString("state",check(s));
      r.putString("phase",phase);r.putString("status","REOPENED");
      finish(Activity.RESULT_OK,r);
    }catch(Throwable e){r.putString("failure",e.getClass().getName());finish(Activity.RESULT_CANCELED,r);}
  }
}