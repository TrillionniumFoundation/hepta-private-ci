package lab.hepta.stem.fbx8d37;

import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.os.Looper;
import android.view.MotionEvent;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import java.util.ArrayDeque;

/** A detached tree. There is no window, input service, activity or persistent database. */
final class AlarmPanel extends LinearLayout implements View.OnClickListener {
    private static final int WIDTH=480, ROW=96;
    private static final String[] LABELS={"Set","Query","Remove","Undo removal","Undo set"};
    private final EditText editor;
    private final LocalButton[] controls=new LocalButton[LABELS.length];
    private final SQLiteDatabase db;
    private final ArrayDeque<Runnable> queue=new ArrayDeque<Runnable>();
    private LocalButton armed;
    private MotionEvent current;
    private int phase,minute,clicks,downCount,upCount,conflicts,accepted,rollbacks;
    private final int[] observedMinutes=new int[10];

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    /** A detached View normally defers posted clicks until attachment. Drain only callbacks
     * posted by this specific button during its local input, on this same main thread. */
    private final class LocalButton extends Button {
        LocalButton(Context ctx) {
            super(ctx);
            setFocusable(false);
            setLongClickable(false);
            setSoundEffectsEnabled(false);
            setHapticFeedbackEnabled(false);
        }
        @Override public boolean post(Runnable job) {
            if (armed==this && current!=null && !isAttachedToWindow()) {
                check(job!=null && queue.size()<16);
                queue.addLast(job);
                return true;
            }
            return super.post(job);
        }
        @Override public boolean onTouchEvent(MotionEvent e) {
            if (armed!=this || current==null || isAttachedToWindow()) return false;
            int action=e.getActionMasked();
            if (action==MotionEvent.ACTION_DOWN) ++downCount;
            else if (action==MotionEvent.ACTION_UP) ++upCount;
            else return false;
            return super.onTouchEvent(e);
        }
    }

    private AlarmPanel(Context ctx,SQLiteDatabase store) {
        super(ctx);
        db=store;
        setOrientation(VERTICAL);
        setLayoutDirection(LAYOUT_DIRECTION_LTR);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        setImportantForAutofill(IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        editor=new EditText(ctx);
        editor.setShowSoftInputOnFocus(false);
        editor.setFocusable(false);
        editor.setCursorVisible(false);
        editor.setLongClickable(false);
        editor.setSaveEnabled(false);
        addView(editor,new LayoutParams(WIDTH,ROW));
        for (int i=0;i<controls.length;++i) {
            LocalButton b=new LocalButton(ctx);
            b.setText(LABELS[i]);
            b.setOnClickListener(this);
            addView(b,new LayoutParams(WIDTH,ROW));
            controls[i]=b;
        }
        arrange();
    }

    private void arrange() {
        int height=ROW*(controls.length+1);
        measure(MeasureSpec.makeMeasureSpec(WIDTH,MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(height,MeasureSpec.EXACTLY));
        layout(0,0,WIDTH,height);
        detached();
    }
    private void detached() {
        check(Looper.myLooper()==Looper.getMainLooper() && !isAttachedToWindow() &&
              getWindowToken()==null && getParent()==null);
    }
    @Override public boolean shouldDelayChildPressedState() { return false; }
    @Override public boolean dispatchTouchEvent(MotionEvent event) {
        if (event==null || current!=event || armed==null || isAttachedToWindow()) return false;
        return super.dispatchTouchEvent(event);
    }

    private void dispatch(int action,long start,float x,float y) {
        detached();
        MotionEvent local=MotionEvent.obtain(start,start+(action==MotionEvent.ACTION_UP?5:0),
                                             action,x,y,0);
        try {
            current=local;
            check(dispatchTouchEvent(local));
            int guard=0;
            while (!queue.isEmpty()) {
                check(++guard<=16);
                queue.removeFirst().run();
            }
        } finally {
            current=null;
            local.recycle();
        }
    }

    private void press(int index) {
        arrange();
        check(phase==index && armed==null && current==null && queue.isEmpty());
        int prior=clicks;
        armed=controls[index];
        try {
            check(armed.getWidth()==WIDTH && armed.getHeight()==ROW);
            float x=(armed.getLeft()+armed.getRight())/2f;
            float y=(armed.getTop()+armed.getBottom())/2f;
            long stamp=(prior+1L)*20L;
            dispatch(MotionEvent.ACTION_DOWN,stamp,x,y);
            check(clicks==prior);
            dispatch(MotionEvent.ACTION_UP,stamp,x,y);
            check(clicks==prior+1 && downCount==clicks && upCount==clicks);
        } finally {
            armed=null;
        }
    }

    private int observed() {
        try (Cursor q=db.rawQuery("SELECT minute FROM alarms ORDER BY minute",null)) {
            if (!q.moveToFirst()) return -1;
            int value=q.getInt(0);
            check(!q.moveToNext());
            return value;
        }
    }

    private int readEditor() {
        String s=editor.getText().toString();
        check(s.length()==5 && s.startsWith("07:0") && s.charAt(4)>='0' && s.charAt(4)<='9');
        return 420+s.charAt(4)-'0';
    }

    @Override public void onClick(View v) {
        detached();
        check(armed==v && current!=null && current.getActionMasked()==MotionEvent.ACTION_UP);
        check(phase>=0 && phase<controls.length && v==controls[phase]);
        int key=readEditor();
        if (phase==0) {
            check(observed()==-1 && !db.inTransaction());
            minute=key;
            db.execSQL("INSERT INTO alarms(minute) VALUES (?)",new Object[]{minute});
            check(observed()==minute);
        } else {
            check(key==minute);
            if (phase==1) {
                int query=observed();
                check(query==minute);
                observedMinutes[accepted]=query;
            } else if (phase==2) {
                db.beginTransaction();
                check(db.delete("alarms","minute=?",new String[]{Integer.toString(key)})==1);
                check(observed()==-1 && db.inTransaction());
            } else if (phase==3) {
                check(db.inTransaction());
                db.endTransaction(); // No setTransactionSuccessful: roll back the deletion.
                check(!db.inTransaction() && observed()==minute);
                ++rollbacks;
            } else {
                check(db.delete("alarms","minute=?",new String[]{Integer.toString(key)})==1);
                check(observed()==-1 && !db.inTransaction());
            }
        }
        ++clicks;
        phase=(phase+1)%controls.length;
    }

    private String play(LabDigits digits) {
        MotionEvent outside=MotionEvent.obtain(1,1,MotionEvent.ACTION_DOWN,100f,120f,0);
        try { check(!dispatchTouchEvent(outside) && clicks==0 && downCount==0); }
        finally { outside.recycle(); }
        for (int d:digits.predictions) {
            check(phase==0 && observed()==-1 && !db.inTransaction());
            if (d==-1) {
                ++conflicts;
                continue;
            }
            check(d>=0 && d<=9);
            editor.setText("07:0"+d);
            for (int action=0; action<controls.length; ++action) press(action);
            check(observedMinutes[accepted]==420+d);
            ++accepted;
            editor.setText("");
        }
        detached();
        check(accepted==9 && conflicts==1 && rollbacks==accepted && clicks==5*accepted);
        check(observed()==-1 && !db.inTransaction());
        return "\"accepted\":"+accepted+",\"conflicts\":"+conflicts+
            ",\"touch_down\":"+downCount+",\"touch_up\":"+upCount+",\"clicks\":"+clicks+
            ",\"transaction_rollbacks\":"+rollbacks+",\"unarmed_touch_rejected\":true"+
            ",\"minutes\":"+java.util.Arrays.toString(java.util.Arrays.copyOf(observedMinutes,accepted))+
            ",\"detached\":true,\"database_empty\":true";
    }

    static String run(Context ctx,LabDigits digits) {
        check(Looper.myLooper()==Looper.getMainLooper());
        SQLiteDatabase store=SQLiteDatabase.create((SQLiteDatabase.CursorFactory)null);
        try {
            check(":memory:".equals(store.getPath()));
            store.execSQL("PRAGMA temp_store=MEMORY");
            store.execSQL("CREATE TABLE alarms(minute INTEGER PRIMARY KEY CHECK(minute BETWEEN 420 AND 429))");
            return new AlarmPanel(ctx,store).play(digits);
        } finally {
            if (store.inTransaction()) store.endTransaction();
            store.close();
        }
    }
}
