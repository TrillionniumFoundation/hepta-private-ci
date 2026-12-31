package org.hepta.intentlab;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.io.*;
import java.nio.*;
import java.security.MessageDigest;
import java.text.SimpleDateFormat;
import java.util.*;
import static org.hepta.intentlab.Route.*;

final class DraftStore {
  final SQLiteDatabase db;
  final List<String[]> items=new ArrayList<>();
  final List<long[]> keys=new ArrayList<>();
  DraftStore(SQLiteDatabase database,Route lex,InputStream is)throws Exception{
    db=database;
    BufferedReader reader=new BufferedReader(new InputStreamReader(is,"UTF-8"));
    String line;
    while((line=reader.readLine())!=null){
      String[] a=line.split("\\t",-1);need(a.length==4);
      keys.add(lex.active(a[1]));items.add(a);
    }
    need(items.size()==16);
  }
  void initialize(){
    db.beginTransaction();
    try{
      db.execSQL("CREATE TABLE meta(rev INTEGER NOT NULL, head INTEGER NOT NULL)");
      db.execSQL("INSERT INTO meta VALUES(0,-1)");
      db.execSQL("CREATE TABLE drafts(id INTEGER PRIMARY KEY, kind INTEGER NOT NULL, target TEXT NOT NULL, body TEXT NOT NULL)");
      db.setTransactionSuccessful();
    }finally{db.endTransaction();}
  }
  static boolean allowed(int c,int permit,String target,String body){
    if(c!=permit || body.length()==0 || body.length()>128 || PatternCheck.control(body))return false;
    if(c==17)return target.matches("[a-z]{1,24}@example\\.invalid");
    if(c==30)return "market".equals(target)||"supplies".equals(target);
    if(c!=9||!target.matches("[0-9]{8}T[0-9]{6}Z"))return false;
    SimpleDateFormat date=new SimpleDateFormat("yyyyMMdd'T'HHmmss'Z'",Locale.US);
    date.setTimeZone(TimeZone.getTimeZone("UTC"));date.setLenient(false);
    try{return date.format(date.parse(target)).equals(target);}
    catch(Exception bad){return false;}
  }
  static class PatternCheck {
    static boolean control(String s){
      for(int i=0;i<s.length();i++)if(Character.isISOControl(s.charAt(i)))return true;
      return false;
    }
  }
  static void controls(){
    need(!allowed(17,30,"kim@example.invalid","ok"));
    need(!allowed(17,17,"kim@external.invalid","ok"));
    need(!allowed(17,17,"kim@example.invalid","bad\nbad"));
    need(!allowed(9,9,"20310230T090000Z","ok"));
    need(!allowed(30,30,"../market","ok"));
    need(!allowed(30,30,"market",""));
    need(!allowed(32,32,"market","remove"));
  }
  String checks()throws Exception{
    MessageDigest d=digest();
    for(int k=0;k<3;k++)for(long[] w:keys){
      int[] s={0};int y=classify(k,w,s);
      d.update((byte)y);
      d.update(ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(s[0]).array());
    }
    return hex(d.digest());
  }
  int[] meta(){
    try(Cursor c=db.rawQuery("SELECT rev,head FROM meta",null)){
      need(c.moveToFirst()&&c.getCount()==1);
      return new int[]{c.getInt(0),c.getInt(1)};
    }
  }
  String state()throws Exception{
    MessageDigest d=digest();
    int n=0;
    try(Cursor c=db.rawQuery("SELECT id,kind,target,body FROM drafts ORDER BY id",null)){
      while(c.moveToNext()){
        String row=c.getInt(0)+"\t"+c.getInt(1)+"\t"+c.getString(2)+"\t"+c.getString(3)+"\n";
        d.update(bytes(row));n++;
      }
    }
    int[] m=meta();
    return m[0]+"_"+m[1]+"_"+n+"_"+hex(d.digest());
  }
  String apply(int oldRev,int oldHead,int newHead,int interruptAfter)throws Exception{
    need(newHead==0||newHead==1);
    db.beginTransaction();
    try{
      if(!Arrays.equals(meta(),new int[]{oldRev,oldHead}))return "STALE";
      db.execSQL("DELETE FROM drafts");
      int written=0;
      for(int i=0;i<items.size();i++){
        String[] a=items.get(i);
        int kind=classify(newHead,keys.get(i),null);
        // The permit travels outside the prompt; it cannot change a prediction.
        if(!allowed(kind,Integer.parseInt(a[0]),a[2],a[3]))continue;
        db.execSQL("INSERT INTO drafts VALUES(?,?,?,?)",new Object[]{i,kind,a[2],a[3]});
        if(++written==interruptAfter)return "INTERRUPTED";
      }
      db.execSQL("UPDATE meta SET rev=?,head=?",new Object[]{oldRev+1,newHead});
      db.setTransactionSuccessful();
      return "APPLIED";
    }finally{db.endTransaction();}
  }
  String run(String phase)throws Exception{
    controls();
    if("base".equals(phase))initialize();
    String before=state();
    if("base".equals(phase))need("APPLIED".equals(apply(0,-1,0,-1)));
    else if("interrupt".equals(phase)){
      need("INTERRUPTED".equals(apply(1,0,1,11))&&before.equals(state()));
    }else if("edit".equals(phase)){
      need("APPLIED".equals(apply(1,0,1,-1)));
      String after=state();
      need("STALE".equals(apply(1,0,1,-1))&&after.equals(state()));
    }else if("undo".equals(phase)){
      need("STALE".equals(apply(2,0,0,-1))&&before.equals(state()));
      need("APPLIED".equals(apply(2,1,0,-1)));
    }else{
      need("verify".equals(phase));
      need("STALE".equals(apply(1,0,1,-1))&&before.equals(state()));
    }
    return before+"_"+state();
  }
}
