package org.hepta.sheet;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.os.Bundle;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
public final class SheetProbe extends Instrumentation {
  private static final int N=24;
  private String stage;
  private String[][] rows;
  private Context app;
  private File file;
  private static final String NAME="state.db";
  static void need(boolean x){if(!x)throw new IllegalStateException();}
  static String digest(byte[] raw)throws Exception{
    byte[] d=MessageDigest.getInstance("SHA-256").digest(raw);
    StringBuilder s=new StringBuilder();
    for(byte b:d){s.append(Character.forDigit((b&255)>>4,16));s.append(Character.forDigit((b&15),16));}
    return s.toString();
  }
  public void onCreate(Bundle args){super.onCreate(args);stage=args.getString("stage");start();}
  private String load()throws Exception{
    try(InputStream input=app.getAssets().open("wire.bin")){
      ByteArrayOutputStream buf=new ByteArrayOutputStream();
      byte[] b=new byte[2048];int k;
      while((k=input.read(b))>0){buf.write(b,0,k);need(buf.size()<=65536);}
      byte[] message=buf.toByteArray();
      String[] lines=new String(message,StandardCharsets.US_ASCII).split("\n",-1);
      need(lines.length==11*N+1&&lines[11*N].isEmpty());
      rows=new String[11*N][];
      for(int i=0;i<rows.length;i++){
        String[] a=rows[i]=lines[i].split("\t",-1);
        int t=i%11;
        need(a.length==9&&a[0].equals("C"+String.valueOf(1001+i/11).substring(1))&&a[2].equals("T"+t));
        need(a[1].matches("[a-z ]{1,40}")&&a[1].equals(rows[i-t][1]));
        for(int j=4;j<=6;j++)need(a[j].matches("[a-z0-9 '-]{0,121}"));
        String possible=t==0||t==2?"SET":t==1?"VIEW":t<=5?"ASK":t==7||t==9?"UNDO":"READ";
        need(a[3].equals(possible)||(t<3&&a[3].equals("ASK")));
        need(a[4].isEmpty()==!(a[3].equals("SET")||a[3].equals("VIEW")));
        need(a[5].equals(a[4]));
        need(a[6].isEmpty()==a[7].isEmpty());
        if(t!=6&&t!=10)need(a[6].isEmpty());
        if(t<6)need(a[8].equals("-"));
        if(t>=7&&t<=9)need(a[8].equals("R1"));
      }
      return digest(message);
    }
  }
  SQLiteDatabase open(boolean read){
    return SQLiteDatabase.openDatabase(file.getAbsolutePath(),null,read?SQLiteDatabase.OPEN_READONLY:SQLiteDatabase.OPEN_READWRITE);
  }
  String[] storage(SQLiteDatabase db,String[] a){
    try(Cursor c=db.rawQuery("SELECT value,origin,version FROM draft WHERE key=? AND subject=?",new String[]{a[0],a[1]})){
       need(c.moveToFirst());
       String[] s={c.getString(0),c.getString(1),"R"+c.getInt(2)};
       need(!c.moveToNext());return s;
    }
  }
  void query(SQLiteDatabase db,String[] a){
    String[] s=storage(db,a);
    boolean read=a[3].equals("READ")&&a[8].equals(s[2]);
    String answer=a[3].equals("SET")||a[3].equals("VIEW")?a[4]:"";
    String history=read?s[0]:"";
    String marker=read?s[1]:"";
    need(answer.equals(a[5])&&history.equals(a[6])&&marker.equals(a[7]));
    if(a[3].equals("ASK"))need(answer.isEmpty()&&history.isEmpty()&&marker.isEmpty());
    if(!history.isEmpty())need(marker.equals("T0")||marker.equals("T2"));
    if(a[2].equals("T6")||a[2].equals("T10"))need(read);
    if(a[2].equals("T8"))need(!read);
  }
  int undo(SQLiteDatabase db,String[] a){
    need(a[3].equals("UNDO")&&a[8].equals("R1"));
    try(SQLiteStatement m=db.compileStatement("UPDATE draft SET value=initial,origin=baseOrigin,version=2 WHERE key=? AND subject=? AND version=1")){
      m.bindString(1,a[0]);m.bindString(2,a[1]);return m.executeUpdateDelete();
    }
  }
  void populate(){
    need(!file.exists());
    try(SQLiteDatabase db=app.openOrCreateDatabase(NAME,Context.MODE_PRIVATE,null)){
      db.beginTransaction();
      try{
        db.execSQL("CREATE TABLE draft(key TEXT PRIMARY KEY,subject TEXT NOT NULL,initial TEXT NOT NULL,baseOrigin TEXT NOT NULL,value TEXT NOT NULL,origin TEXT NOT NULL,version INTEGER NOT NULL)");
        for(int i=0;i<N;i++){
          String[] a=rows[11*i];
          String source=a[4].isEmpty()?"":"T0";
          db.execSQL("INSERT INTO draft VALUES(?,?,?,?,?,?,0)",new Object[]{a[0],a[1],a[4],source,a[4],source});
          for(int t=0;t<=6;t++){
            String[] x=rows[11*i+t];
            if(t==2&&x[3].equals("SET"))db.execSQL("UPDATE draft SET value=?,origin='T2',version=1 WHERE key=? AND subject=? AND version=0",
                 new Object[]{x[4],x[0],x[1]});
            query(db,x);
          }
        }
        db.setTransactionSuccessful();
      }finally{db.endTransaction();}
    }
  }
  String check(int t)throws Exception{
    StringBuilder b=new StringBuilder();
    try(SQLiteDatabase db=open(true)){
      need(db.isReadOnly()&&db.isDatabaseIntegrityOk());
      try(Cursor c=db.rawQuery("SELECT key,subject,initial,value,origin,version FROM draft ORDER BY key",null)){
        for(int i=0;i<N;i++){
          need(c.moveToNext());
          String[] row=rows[i*11+t];
          need(row[0].equals(c.getString(0))&&row[1].equals(c.getString(1)));
          need(c.getString(2).equals(rows[11*i][4]));
          query(db,row);
          String[] s=storage(db,row);
          need(s[0].equals(c.getString(3))&&s[1].equals(c.getString(4))&&s[2].equals("R"+c.getInt(5)));
          if(t==10)need(s[0].equals(c.getString(2)));
          b.append(row[0]).append('\t').append(row[1]);
          for(String x:s)b.append('\t').append(x);
          b.append('\n');
        }
        need(!c.moveToNext());
      }
      try(Cursor c=db.rawQuery("SELECT value FROM draft WHERE subject=?",new String[]{"unlisted fictional subject"})){need(!c.moveToFirst());}
    }
    return digest(b.toString().getBytes(StandardCharsets.US_ASCII));
  }
  void restore()throws Exception{
    String h=check(6);
    try(SQLiteDatabase db=open(false)){
      db.beginTransaction();
      try{db.execSQL("UPDATE draft SET value='sentinel'");need(storage(db,rows[0])[0].equals("sentinel"));}
      finally{db.endTransaction();}
    }
    need(h.equals(check(6)));
    try(SQLiteDatabase db=open(false)){
      db.beginTransaction();
      try{
        for(int i=0;i<N;i++){
           int at=11*i;
           int expected=rows[at+2][3].equals("SET")?1:0;
           need(undo(db,rows[at+7])==expected);
           query(db,rows[at+7]);
           query(db,rows[at+8]);
           need(undo(db,rows[at+9])==0);
           query(db,rows[at+9]);
           query(db,rows[at+10]);
        }
        db.setTransactionSuccessful();
      }finally{db.endTransaction();}
    }
  }
  public void onStart(){
    Bundle r=new Bundle();
    try{
      app=getTargetContext();file=app.getDatabasePath(NAME);
      r.putString("wire",load());
      if("ingest".equals(stage)){populate();r.putString("state",check(6));}
      else if("undo".equals(stage)){restore();r.putString("state",check(10));}
      else if("read".equals(stage)){r.putString("state",check(10));}
      else throw new IllegalArgumentException();
      r.putString("phase",stage);r.putString("status","REOPENED");
      finish(Activity.RESULT_OK,r);
    }catch(Throwable t){
      r.putString("failure",t.getClass().getName());
      finish(Activity.RESULT_CANCELED,r);
    }
  }
}