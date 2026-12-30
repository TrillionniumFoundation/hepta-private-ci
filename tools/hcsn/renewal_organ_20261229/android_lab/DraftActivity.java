package org.hepta.research.draftlab1229;

import android.app.Activity;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TableLayout;
import android.widget.TableRow;
import android.widget.TextView;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.SortedMap;
import java.util.TreeMap;

/** Private, inert draft form. No service resolution or Intent forwarding. */
public final class DraftActivity extends Activity {
    static final class Draft {
        final String service;
        final String method;
        final SortedMap<String,String> parameters;

        Draft(String s, String m, Map<String,String> p) {
            service = s;
            method = m;
            parameters = Collections.unmodifiableSortedMap(new TreeMap<String,String>(p));
        }

        boolean same(Draft other) {
            return other != null && service.equals(other.service)
                    && method.equals(other.method) && parameters.equals(other.parameters);
        }
    }

    private EditText service;
    private EditText method;
    private TableLayout fields;
    private Button save;
    private File file;
    private SQLiteDatabase db;
    private Draft pending;
    private int clicks;
    private boolean failed;
    private boolean reopened;

    private static void check(boolean value) {
        if (!value) throw new IllegalStateException();
    }

    private EditText editor(String hint) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setSingleLine(true);
        e.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        e.setShowSoftInputOnFocus(false);
        e.setSaveEnabled(false);
        return e;
    }

    private void label(String caption, TableRow row) {
        TextView t = new TextView(this);
        t.setText(caption);
        row.addView(t);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(16, 16, 16, 16);
        if (Build.VERSION.SDK_INT >= 26) {
            root.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            root.setImportantForContentCapture(View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
        }
        TextView title = new TextView(this);
        title.setText("Offline synthetic drafts");
        root.addView(title);
        service = editor("Service");
        method = editor("Method");
        root.addView(service);
        root.addView(method);
        ScrollView scroller = new ScrollView(this);
        fields = new TableLayout(this);
        fields.setStretchAllColumns(true);
        fields.setShrinkAllColumns(true);
        TableRow header = new TableRow(this);
        label("Field",header);
        label("Value",header);
        fields.addView(header);
        scroller.addView(fields);
        root.addView(scroller, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,0,1.0f));
        save = new Button(this);
        save.setText("Save local draft");
        save.setEnabled(false);
        save.setSoundEffectsEnabled(false);
        save.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View view) {
                try {
                    commitWidgets();
                } catch (RuntimeException error) {
                    failed = true;
                    save.setEnabled(false);
                }
            }
        });
        root.addView(save);
        setContentView(root);
    }

    void prepare() throws IOException {
        check(file == null && db == null && clicks == 0 && !failed);
        file = File.createTempFile("draft-", ".sqlite", getCacheDir());
        db = SQLiteDatabase.openOrCreateDatabase(file, null);
        db.setForeignKeyConstraintsEnabled(true);
        db.execSQL("CREATE TABLE drafts (idx INTEGER PRIMARY KEY, svc TEXT NOT NULL, op TEXT NOT NULL)");
        db.execSQL("CREATE TABLE args (draft INTEGER NOT NULL REFERENCES drafts(idx), "
                + "seq INTEGER NOT NULL, k TEXT NOT NULL, v TEXT NOT NULL, "
                + "PRIMARY KEY (draft,seq), UNIQUE (draft,k))");
    }

    void fill(Draft row, int index) {
        check(!failed && !reopened && db != null && db.isOpen() && pending == null
                && clicks == index && index < 4 && fields.getChildCount() == 1);
        service.setText(row.service);
        method.setText(row.method);
        for (Map.Entry<String,String> entry : row.parameters.entrySet()) {
            TableRow line = new TableRow(this);
            EditText key = editor("Field");
            EditText value = editor("Value");
            key.setText(entry.getKey());
            value.setText(entry.getValue());
            line.addView(key);
            line.addView(value);
            fields.addView(line);
        }
        pending = row;
        save.setEnabled(true);
    }

    void clickAndVerify(int index) {
        check(save.isAttachedToWindow() && save.isEnabled() && pending != null && clicks == index);
        check(save.performClick());
        check(!failed && pending == null && clicks == index+1 && !save.isEnabled()
                && service.length() == 0 && method.length() == 0 && fields.getChildCount() == 1);
    }

    private void commitWidgets() {
        check(!failed && !reopened && pending != null && db != null && clicks < 4);
        TreeMap<String,String> params = new TreeMap<String,String>();
        for (int i=1; i<fields.getChildCount(); ++i) {
            TableRow line = (TableRow)fields.getChildAt(i);
            check(line.getChildCount() == 2);
            String k = ((EditText)line.getChildAt(0)).getText().toString();
            String v = ((EditText)line.getChildAt(1)).getText().toString();
            check(params.put(k,v) == null);
        }
        Draft shown = new Draft(service.getText().toString(),method.getText().toString(),params);
        check(shown.same(pending));
        db.beginTransaction();
        try {
            db.execSQL("INSERT INTO drafts VALUES (?,?,?)",
                    new Object[]{clicks,shown.service,shown.method});
            int seq = 0;
            for (Map.Entry<String,String> e : shown.parameters.entrySet()) {
                db.execSQL("INSERT INTO args VALUES (?,?,?,?)",
                        new Object[]{clicks,seq++,e.getKey(),e.getValue()});
            }
            db.setTransactionSuccessful();
        } finally {
            db.endTransaction();
        }
        ++clicks;
        pending = null;
        save.setEnabled(false);
        service.setText("");
        method.setText("");
        fields.removeViews(1,fields.getChildCount()-1);
    }

    int clickCount() {
        return clicks;
    }

    private void checkDatabase() {
        Cursor c = db.rawQuery("PRAGMA integrity_check",null);
        try {
            check(c.moveToFirst() && "ok".equals(c.getString(0)) && !c.moveToNext());
        } finally {
            c.close();
        }
        c = db.rawQuery("PRAGMA foreign_key_check",null);
        try {
            check(!c.moveToFirst());
        } finally {
            c.close();
        }
    }

    List<Draft> readBack() {
        check(!failed && !reopened && pending == null && clicks == 4 && db != null);
        db.close();
        check(!db.isOpen());
        db = SQLiteDatabase.openDatabase(file.getAbsolutePath(),null,SQLiteDatabase.OPEN_READONLY);
        check(db.isReadOnly());
        reopened = true;
        checkDatabase();
        List<Draft> rows = new ArrayList<Draft>();
        Cursor tasks = db.rawQuery("SELECT idx,svc,op FROM drafts ORDER BY idx",null);
        try {
            while (tasks.moveToNext()) {
                int idx = tasks.getInt(0);
                check(idx == rows.size());
                TreeMap<String,String> values = new TreeMap<String,String>();
                Cursor args = db.rawQuery("SELECT seq,k,v FROM args WHERE draft=? ORDER BY seq",
                        new String[]{Integer.toString(idx)});
                try {
                    while (args.moveToNext()) {
                        check(args.getInt(0) == values.size());
                        check(values.put(args.getString(1),args.getString(2)) == null);
                    }
                } finally {
                    args.close();
                }
                rows.add(new Draft(tasks.getString(1),tasks.getString(2),values));
            }
        } finally {
            tasks.close();
        }
        check(rows.size() == clicks);
        return rows;
    }

    void dispose() {
        pending = null;
        if (db != null) {
            db.close();
            db = null;
        }
        if (file != null) {
            SQLiteDatabase.deleteDatabase(file);
            check(!file.exists());
            file = null;
        }
    }

    @Override protected void onDestroy() {
        try {
            dispose();
        } catch (RuntimeException ignored) {
            failed = true;
        } finally {
            super.onDestroy();
        }
    }
}
