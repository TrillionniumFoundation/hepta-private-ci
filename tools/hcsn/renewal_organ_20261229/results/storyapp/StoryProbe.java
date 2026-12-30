package org.hepta.story;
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
public final class StoryProbe extends Instrumentation {
    public void onCreate(Bundle args){super.onCreate(args);start();}
    public void onStart(){
        Bundle r=new Bundle();
        try{
            Context app=getTargetContext();
            Story net;
            try(InputStream src=app.getAssets().open("inputs.bin")){net=new Story(src);}
            String[][] rows=net.run();
            String[] active=Story.ids(rows);
            String summary=net.report();
            File file=app.getDatabasePath("story.db");
            Story.need(!file.exists());
            SQLiteDatabase db=app.openOrCreateDatabase("story.db",Context.MODE_PRIVATE,null);
            try{
                db.execSQL("CREATE TABLE page (id INTEGER PRIMARY KEY, a TEXT, b TEXT, c TEXT, d TEXT, e TEXT, f TEXT)");
                db.execSQL("CREATE TABLE selection (mask INTEGER NOT NULL)");
                SQLiteStatement put=db.compileStatement("INSERT INTO page VALUES(?,?,?,?,?,?,?)");
                db.beginTransaction();
                try{
                    db.execSQL("INSERT INTO selection VALUES(?)",new Object[]{net.winner});
                    for(int i=0;i<rows.length;i++){
                        put.bindLong(1,i);
                        for(int j=0;j<Story.K;j++)put.bindString(j+2,rows[i][j]);
                        put.executeInsert();
                    }
                    db.setTransactionSuccessful();
                }finally{db.endTransaction();put.close();}
                db.beginTransaction();
                try{
                    db.execSQL("UPDATE selection SET mask=15");
                    db.execSQL("UPDATE page SET c=e");
                    Story.need(db.compileStatement("SELECT COUNT(*) FROM page WHERE c<>e").simpleQueryForLong()==0);
                }finally{db.endTransaction();}
            }finally{db.close();}
            SQLiteDatabase reader=SQLiteDatabase.openDatabase(file.getPath(),null,SQLiteDatabase.OPEN_READONLY);
            int n=0;
            String[][] got=new String[Story.N][Story.K];
            try{
                Story.need(reader.isDatabaseIntegrityOk());
                int m=(int)reader.compileStatement("SELECT mask FROM selection").simpleQueryForLong();
                Story.need(m==net.winner);
                net.edit(m);
                Cursor c=reader.rawQuery("SELECT id,a,b,c,d,e,f FROM page ORDER BY id",null);
                try{
                    while(c.moveToNext()){
                        int i=c.getInt(0);
                        Story.need(i==n++);
                        for(int j=0;j<Story.K;j++)got[i][j]=c.getString(j+1);
                        Story.need(Arrays.equals(got[i],rows[i]));
                        Story.need(net.answer(net.examples[i]).equals(got[i][2]));
                    }
                }finally{c.close();}
            }finally{reader.close();}
            net.edit(0);
            Story.need(n==Story.N && Arrays.equals(Story.ids(got),active));
            for(int i=0;i<Story.K;i++)r.putString("head"+i,active[i]);
            r.putString("trace",Story.hex(net.diagnostic.digest()));
            r.putString("report",summary);
            r.putString("rows",Integer.toString(n));
            r.putString("replay",Long.toString(net.events));
            r.putString("status","REOPENED");
            finish(Activity.RESULT_OK,r);
        }catch(Throwable t){
            r.putString("failure",t.getClass().getName());
            finish(Activity.RESULT_CANCELED,r);
        }
    }
}
