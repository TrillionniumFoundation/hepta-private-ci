// Local API 34 instrumented JVM. All mutations are attached to Android View callbacks.
import android.app.Activity;
import android.os.*;
import android.text.InputType;
import android.util.AtomicFile;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.Arrays;
import org.json.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;
import org.robolectric.android.controller.ActivityController;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,manifest=Config.NONE,qualifiers="w420dp-h720dp-mdpi")
@GraphicsMode(GraphicsMode.Mode.LEGACY)
@SQLiteMode(SQLiteMode.Mode.LEGACY)
@LooperMode(LooperMode.Mode.PAUSED)
public class mobile_next_ui {
    static void require(boolean ok,String reason) {
        if(!ok) throw new IllegalStateException(reason);
    }
    static final int N=6;
    public static class Stock extends Activity {
        final TextView[] titles=new TextView[N], reserves=new TextView[N], totals=new TextView[N];
        final EditText[] fields=new EditText[N];
        final View[] targets=new View[N+2];
        final int[] a=new int[N], b=new int[N], prior=new int[N];
        AtomicFile store;
        byte[] original;
        int writes;
        boolean edited;

        @Override public void onCreate(Bundle saved) {
            super.onCreate(saved);
            String file=getIntent().getStringExtra("stock");
            require(file!=null && file.matches("stock[0-9]{2}\\.tsv"),"fixture only");
            Path p=Path.of(file);
            require(Files.isRegularFile(p,LinkOption.NOFOLLOW_LINKS),"missing stock");
            store=new AtomicFile(p.toAbsolutePath().toFile());
            try { original=store.readFully(); } catch(IOException ex) { throw new IllegalStateException(ex); }
            String[] rows=new String(original,StandardCharsets.US_ASCII).split("\n");
            require(rows.length==N,"rows");
            LinearLayout root=new LinearLayout(this);
            root.setOrientation(LinearLayout.VERTICAL);
            for(int i=0;i<N;i++) {
                String[] r=rows[i].split("\t");
                require(r.length==4 && r[0].matches("[A-Za-z ]{1,16}"),"label");
                a[i]=Integer.parseInt(r[1]);
                b[i]=Integer.parseInt(r[2]);
                prior[i]=Integer.parseInt(r[3]);
                require(a[i]>0 && a[i]<1000 && b[i]>0 && b[i]<1000 && prior[i]>=0 && prior[i]<1000,
                        "out of range");
                if(i==0) edited=prior[i]!=0;
                require(edited==(prior[i]!=0),"mixed journal");
                LinearLayout row=new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                titles[i]=new TextView(this);
                titles[i].setText(r[0]);
                fields[i]=new EditText(this);
                fields[i].setInputType(InputType.TYPE_CLASS_NUMBER);
                fields[i].setText(Integer.toString(a[i]));
                fields[i].setContentDescription(r[0]);
                fields[i].setEnabled(!edited);
                targets[i]=fields[i];
                reserves[i]=new TextView(this);
                reserves[i].setText(Integer.toString(b[i]));
                totals[i]=new TextView(this);
                totals[i].setText(Integer.toString(a[i]+b[i]));
                row.addView(titles[i],140,60);
                row.addView(fields[i],95,60);
                row.addView(reserves[i],65,60);
                row.addView(totals[i],65,60);
                root.addView(row,365,60);
            }
            for(int i=0;i<2;i++) {
                Button button=new Button(this);
                boolean undo=i==1;
                button.setText(undo?"Undo":"Save");
                button.setOnClickListener(v->persist(undo));
                button.setEnabled(undo==edited);
                targets[N+i]=button;
                root.addView(button,200,60);
            }
            setContentView(root);
        }
        void persist(boolean undo) {
            require(undo==edited && writes==0,"callback state");
            StringBuilder s=new StringBuilder();
            int changed=0;
            for(int i=0;i<N;i++) {
                int v=undo?prior[i]:Integer.parseInt(fields[i].getText().toString());
                require(v>0 && v<1000,"bad edit");
                if(v!=a[i]) changed++;
                s.append(titles[i].getText()).append('\t').append(v).append('\t').append(b[i])
                 .append('\t').append(undo?0:a[i]).append('\n');
            }
            require(changed==1,"expected one changed row");
            try {
                require(Arrays.equals(store.readFully(),original),"snapshot changed");
                FileOutputStream f=store.startWrite();
                try { f.write(s.toString().getBytes(StandardCharsets.US_ASCII)); store.finishWrite(f); }
                catch(IOException e) { store.failWrite(f); throw e; }
            } catch(IOException e) { throw new IllegalStateException(e); }
            writes++;
        }
        int[] bounds(View v) {
            int[] p=new int[2];
            v.getLocationInWindow(p);
            require(v.isShown() && v.getWidth()>0 && v.getHeight()>0,"hidden target");
            return new int[]{p[0],p[1],p[0]+v.getWidth(),p[1]+v.getHeight()};
        }
        JSONArray screen() throws JSONException {
            JSONArray dom=new JSONArray();
            for(int i=0;i<targets.length;i++) {
                View v=targets[i];
                JSONObject node=new JSONObject();
                node.put("rect",new JSONArray(bounds(v)));
                node.put("kind",v.getClass().getSimpleName());
                node.put("enabled",v.isEnabled());
                node.put("clickable",v.isClickable());
                if(i<N) {
                    node.put("label",titles[i].getText().toString());
                    require(node.getString("label").contentEquals(v.getContentDescription()),"different label");
                    node.put("stock",Integer.parseInt(fields[i].getText().toString()));
                    node.put("reserve",Integer.parseInt(reserves[i].getText().toString()));
                    node.put("sum",Integer.parseInt(totals[i].getText().toString()));
                } else node.put("label",((Button)v).getText().toString());
                dom.put(node);
            }
            return dom;
        }
        void tap(int slot) {
            require(slot>=0 && slot<targets.length && targets[slot].isEnabled(),"tap outside enabled targets");
            int[] r=bounds(targets[slot]);
            long now=SystemClock.uptimeMillis();
            for(int action:new int[]{MotionEvent.ACTION_DOWN,MotionEvent.ACTION_UP}) {
                MotionEvent event=MotionEvent.obtain(now,now,action,(r[0]+r[2])/2f,(r[1]+r[3])/2f,0);
                try { require(dispatchTouchEvent(event),"touch unhandled"); }
                finally { event.recycle(); }
            }
            Shadows.shadowOf(Looper.getMainLooper()).idle();
        }
        void enter(int slot,int value) {
            require(slot>=0 && slot<N && value>0 && value<1000,"entry");
            tap(slot);
            EditText v=fields[slot];
            require(v.hasFocus(),"missing focus");
            InputConnection ic=v.onCreateInputConnection(new EditorInfo());
            require(ic!=null && ic.setSelection(0,v.length()) && ic.commitText(Integer.toString(value),1),
                    "input connection");
            ic.closeConnection();
            require(v.getText().toString().equals(Integer.toString(value)) && writes==0,"edit failed");
        }
    }
    void emit(Object reply) { System.out.println("\nMOBILE "+reply); System.out.flush(); }
    @Test public void transaction() throws Exception {
        require(Path.of("").toAbsolutePath().getFileName().toString().startsWith("mobile-next-")
                && Files.isRegularFile(Path.of("owned.fixture")),"private fixture required");
        require(Build.VERSION.SDK_INT==34,"sdk");
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
        ActivityController<Stock> driver=null;
        emit("ready 34");
        for(;;) {
            String line=in.readLine();
            require(line!=null && line.length()<32,"invalid command");
            if(line.equals("quit") && driver==null) return;
            if(driver==null && line.matches("open [0-9]{2}")) {
                android.content.Intent intent=new android.content.Intent(RuntimeEnvironment.getApplication(),Stock.class);
                intent.putExtra("stock","stock"+line.substring(5)+".tsv");
                driver=Robolectric.buildActivity(Stock.class,intent).setup();
                Shadows.shadowOf(Looper.getMainLooper()).idle();
                emit(driver.get().screen());
            } else if(driver!=null && line.matches("enter [0-5] [1-9][0-9]{0,2}")) {
                driver.get().enter(line.charAt(6)-'0',Integer.parseInt(line.substring(8)));
                emit(driver.get().screen());
            } else if(driver!=null && line.matches("tap [67]")) {
                driver.get().tap(line.charAt(4)-'0');
                require(driver.get().writes==1,"callback failed");
                emit("written 1");
            } else if(driver!=null && line.equals("close")) {
                driver.pause().stop().destroy();
                driver=null;
                emit("closed");
            } else throw new IllegalStateException("bad command");
        }
    }
}
