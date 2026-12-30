package org.hepta.ink;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteStatement;
import android.os.Bundle;
import java.io.File;
import java.io.InputStream;
import java.util.Arrays;
public final class InkProbe extends Instrumentation {
    public void onCreate(Bundle args){super.onCreate(args);start();}
    public void onStart(){
        Bundle r=new Bundle();
        try{
            Context app=getTargetContext();
            Ink net;
            try(InputStream src=app.getAssets().open("inputs.bin")){net=new Ink(src);}
            byte[][] rows=net.all();
            String active=Ink.ids(rows);
            File file=app.getDatabasePath("notebook.db");
            Ink.need(!file.exists());
            SQLiteDatabase d=app.openOrCreateDatabase("notebook.db",Context.MODE_PRIVATE,null);
            try{
                d.execSQL("CREATE TABLE page (id INTEGER PRIMARY KEY, variants BLOB NOT NULL, digit INTEGER NOT NULL)");
                SQLiteStatement put=d.compileStatement("INSERT INTO page VALUES(?,?,?)");
                d.beginTransaction();
                try{
                    for(int i=0;i<rows.length;i++){
                        put.bindLong(1,i);put.bindBlob(2,rows[i]);put.bindLong(3,rows[i][7]);put.executeInsert();
                    }
                    d.setTransactionSuccessful();
                }finally{d.endTransaction();put.close();}
                // Roll back an intentionally invalid draft inside the transaction. The selected child must remain.
                d.beginTransaction();
                try{
                    d.execSQL("UPDATE page SET digit=99");
                }finally{d.endTransaction();}
            }finally{d.close();}
            SQLiteDatabase reader=SQLiteDatabase.openDatabase(file.getPath(),null,SQLiteDatabase.OPEN_READONLY);
            int n=0,total=0;
            byte[][] got=new byte[Ink.N][];
            try{
                Ink.need(reader.isDatabaseIntegrityOk());
                Cursor c=reader.rawQuery("SELECT id,variants,digit FROM page ORDER BY id",null);
                try{
                    while(c.moveToNext()){
                        int i=c.getInt(0),y=c.getInt(2);
                        Ink.need(i==n++);
                        got[i]=c.getBlob(1);
                        Ink.need(Arrays.equals(got[i],rows[i]) && y==rows[i][7]);
                        total+=y;
                    }
                } finally {c.close();}
            } finally {reader.close();}
            Ink.need(n==Ink.N && Ink.ids(got).equals(active));
            String[] h=active.split("-");
            for(int i=0;i<8;i++)r.putString("head"+i,h[i]);
            r.putString("trace",Ink.hex(net.trace.digest()));
            r.putString("muted",Ink.hex(net.muted.digest()));
            r.putString("total",Integer.toString(total));
            r.putString("rows",Integer.toString(n));
            r.putString("status","REOPENED");
            finish(Activity.RESULT_OK,r);
        }catch(Throwable t){
            r.putString("failure",t.getClass().getName());
            finish(Activity.RESULT_CANCELED,r);
        }
    }
}
