package lab.hepta.eye;

import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.util.Arrays;

/** Fresh in-memory store. Local test permission only, no Android system calendar or clock. */
final class Ledger {
    private final SQLiteDatabase db=SQLiteDatabase.create((SQLiteDatabase.CursorFactory)null);
    private Ledger() {
        Lab.need(":memory:".equals(db.getPath()));
        db.execSQL("PRAGMA temp_store=MEMORY");
        db.execSQL("CREATE TABLE book(id INTEGER PRIMARY KEY,item INTEGER,hhmm INTEGER,rev INTEGER)");
        db.execSQL("CREATE TABLE spent(id INTEGER PRIMARY KEY)");
    }
    private int one(String query) {
        try (Cursor c=db.rawQuery(query,null)) {
            Lab.need(c.moveToFirst() && c.getCount()==1);
            return c.getInt(0);
        }
    }
    private boolean same(int id,int item,int v,int version) {
        try (Cursor c=db.rawQuery("SELECT item,hhmm,rev FROM book WHERE id=?",new String[]{""+id})) {
            return c.moveToFirst() && c.getCount()==1 && c.getInt(0)==item &&
                   c.getInt(1)==v && c.getInt(2)==version;
        }
    }
    private boolean matches(int id,int item,int v) {
        return one("SELECT COUNT(*) FROM book")==2 && same(0,42,710,1) &&
               same(id,item,v,1) && one("SELECT COUNT(*) FROM spent")==1 &&
               one("SELECT id FROM spent")==id;
    }
    private static int other(int x){return x==0?1:0;}

    private boolean offer(int arm,int id,int item,int expected,int candidate,
                          boolean complete,boolean live,int fault) {
        if (!complete || candidate<0 || candidate>2359 || candidate%100>=60 || id<1 || !live)
            return false;
        if (arm>0 && expected!=candidate) return false;
        db.beginTransaction();
        try {
            if (one("SELECT COUNT(*) FROM spent")!=0 || one("SELECT COUNT(*) FROM book")!=1 ||
                !same(0,42,710,1)) return false;
            db.execSQL("INSERT INTO spent VALUES (?)",new Object[]{id});
            db.execSQL("INSERT INTO book VALUES (?,?,?,1)",
                new Object[]{id,fault==2?item+1:item,fault==1?other(candidate):candidate});
            if (fault==3) db.execSQL("UPDATE book SET hhmm=711 WHERE id=0");
            if (arm==2 && !matches(id,item,expected)) return false;
            db.setTransactionSuccessful();
            return true;
        } finally {db.endTransaction();}
    }
    private boolean undo(int id,int item,int expected) {
        db.beginTransaction();
        try {
            if (!matches(id,item,expected)) return false;
            Lab.need(db.delete("book","id=?",new String[]{""+id})==1);
            Lab.need(one("SELECT COUNT(*) FROM book")==1 && same(0,42,710,1));
            db.setTransactionSuccessful();
            return true;
        } finally {db.endTransaction();}
    }
    private void run(int arm,int[] row,int fault,int[] stat) {
        db.execSQL("DELETE FROM book");
        db.execSQL("DELETE FROM spent");
        db.execSQL("INSERT INTO book VALUES (0,42,710,1)");
        int id=row[0],item=100+row[4],truth=row[5];
        // For the shared upstream error both the request and its asserted target are incorrect.
        int expected=fault==5?other(truth):truth;
        int candidate=fault==5?expected:row[6];
        boolean complete=row[7]==1,live=fault!=4;
        stat[0]++;
        boolean ok=offer(arm,id,item,expected,candidate,complete,live,fault);
        if (!ok) {
            stat[1]++;
            Lab.need(one("SELECT COUNT(*) FROM book")==1 && same(0,42,710,1) &&
                     one("SELECT COUNT(*) FROM spent")==0);
            return;
        }
        stat[2]++;
        if (!matches(id,item,truth)) stat[3]++;
        Lab.need(!offer(arm,id,item,expected,candidate,complete,true,0));
        stat[4]++;
        if (fault==6) db.execSQL("UPDATE book SET rev=2 WHERE id>0");
        if (undo(id,item,expected)) {
            stat[5]++;
            Lab.need(!offer(arm,id,item,expected,candidate,complete,true,0));
            stat[6]++;
        } else {
            stat[7]++;
            if (fault==6) Lab.need(same(id,item,truth,2));
        }
    }
    static String test(Lab.Surface surface) {
        int[][] records=Draft.collect(surface);
        Ledger gate=new Ledger();
        int[][] stats=new int[21][8];
        try {
            for(int arm=0;arm<3;arm++) for(int f=0;f<=6;f++) for(int[] row:records)
                if(f==0 || row[2]<2) gate.run(arm,row,f,stats[7*arm+f]);
            Lab.need(!gate.db.inTransaction());
        } finally {gate.db.close();}
        return "{\"trace\":"+Arrays.deepHashCode(records)+",\"stats\":"+Arrays.deepToString(stats)+"}";
    }
}
