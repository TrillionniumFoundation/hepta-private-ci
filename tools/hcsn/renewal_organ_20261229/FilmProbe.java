package org.hepta.cinema;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.os.Bundle;
import java.io.File;
import java.nio.ByteBuffer;
import java.security.MessageDigest;

public final class FilmProbe extends Instrumentation {
    @Override public void onCreate(Bundle args){super.onCreate(args);start();}
    private static String persist(Film f,Context app,int bank,int phase) throws Exception {
        String name="phase"+phase+".db";
        File file=app.getDatabasePath(name);
        Film.need(!file.exists());
        SQLiteDatabase sql=app.openOrCreateDatabase(name,Context.MODE_PRIVATE,null);
        String produced;
        try {
            sql.execSQL("CREATE TABLE draft(id INTEGER PRIMARY KEY, route INTEGER NOT NULL, answers BLOB NOT NULL)");
            final SQLiteStatement add=sql.compileStatement("INSERT INTO draft VALUES(?,?,?)");
            sql.beginTransaction();
            try {
                produced=f.execute(bank,new Film.Receiver(){
                    public void accept(int i,int route,int[] values) {
                        ByteBuffer b=ByteBuffer.allocate(4*values.length);
                        for(int x:values)b.putInt(x);
                        add.bindLong(1,i);add.bindLong(2,route);add.bindBlob(3,b.array());add.executeInsert();
                    }
                });
                sql.setTransactionSuccessful();
            } finally {sql.endTransaction();add.close();}
        } finally {sql.close();}
        SQLiteDatabase view=SQLiteDatabase.openDatabase(file.getPath(),null,SQLiteDatabase.OPEN_READONLY);
        try {
            Film.need(view.isDatabaseIntegrityOk());
            Cursor c=view.rawQuery("SELECT id,route,answers FROM draft ORDER BY id",null);
            int n=0,changed=0,nonempty=0;
            MessageDigest h=MessageDigest.getInstance("SHA-256");
            try {
                while(c.moveToNext()){
                    Film.need(c.getInt(0)==n && c.getInt(1)==f.route(bank,n));
                    if(c.getInt(1)!=f.parents[n])changed++;
                    byte[] b=c.getBlob(2);
                    Film.need(b.length%4==0);
                    if(b.length>0)nonempty++;
                    Film.word(h,n);Film.word(h,b.length/4);h.update(b);n++;
                }
            } finally {c.close();}
            String observed=Film.hex(h.digest())+"-"+nonempty+"-"+changed;
            Film.need(n==Film.N && observed.equals(produced));
            return observed;
        } finally {view.close();}
    }
    @Override public void onStart(){
        Bundle result=new Bundle();
        try {
            Context app=getTargetContext();
            Film f=new Film(app.getAssets().open("inputs.bin"));
            int[] banks={0,1,2,0};
            String[] r=new String[4];
            for(int i=0;i<4;i++){
                r[i]=persist(f,app,banks[i],i);
                result.putString("epoch"+i,r[i]);
            }
            Film.need(r[0].equals(r[3]));
            result.putString("status","REOPENED");
            finish(Activity.RESULT_OK,result);
        } catch(Throwable t){
            result.putString("failure",t.getClass().getName());
            finish(Activity.RESULT_CANCELED,result);
        }
    }
}
