package lab.offline;

import android.app.Activity;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.view.View;
import android.view.MotionEvent;
import android.os.Bundle;

/** Native Android Views. All data are immutable, in-memory fixtures. No platform clock or timer API. */
public final class ReadActivity extends Activity {
    // The third column of the adjacent HTRBR001 fixture, in its physical row order.
    private static final int[] SECONDS={71,96,86,64,86,52,87,73};
    private static final String[] NAMES={"Birch","Cedar","Elm","Fir","Maple","Oak","Spruce","Willow"};
    private static final String[] TABS={"Clock","Timer","Stopwatch"};
    private FrameLayout panel;
    private int depth,tab,item,rotation,phase;
    private boolean pulse;
    private String setting;
    int callbacks;
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        panel=new FrameLayout(this);
        setContentView(panel);
    }
    void start(String code) {
        if (depth!=0) throw new IllegalStateException("not restored");
        setting=code;
        tab=item=rotation=phase=callbacks=0;
        pulse=false;
        draw();
    }
    private void put(View v,int left,int top,int width,int height) {
        FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(width,height);
        p.topMargin=top;p.leftMargin=left;
        panel.addView(v,p);
    }
    private void text(String title,int y) {
        TextView t=new TextView(this);
        t.setText(title);put(t,16,y,436,56);
    }
    private void button(String title,int y,boolean enabled,Runnable action) {
        Button b=new Button(this);
        b.setText(title);
        b.setAllCaps(false);
        b.setEnabled(enabled);
        b.setOnClickListener(v->{callbacks++;action.run();rotation=phase=0;});
        put(b,32,y,392,74);
    }
    private void draw() {
        panel.removeAllViews();
        if(depth==0) {
            text("Time tools",16);
            for (int i=0;i<3;i++) {
                final int actual=(rotation+i)%3;
                button(TABS[actual],104+92*i,true,()->{depth=1;tab=actual;});
            }
        } else {
            text(TABS[tab]+(depth==1?" library":" detail"),16);
            if(depth==1 && tab>0) {
                int start=4*(tab-1);
                for(int i=0;i<4;i++) {
                    int index=(rotation+i)%4;
                    final int actual=start+index;
                    String word=NAMES[actual];
                    if(setting.equals("missing"))word="Unknown";
                    if(setting.equals("duplicate"))word=NAMES[start+index%2];
                    button(word,104+92*i,!setting.equals("disabled"),()->{
                        item=setting.equals("wrong_listener")?start+(index+1)%4:actual;
                        depth=2;
                    });
                }
            }
            if(depth==2) {
                int seconds=SECONDS[item];
                text("Name "+NAMES[item],100);
                if(setting.equals("coherent_error"))seconds+=3;
                text("Seconds "+seconds,176);
                int secondValue=seconds+(setting.equals("discord")?3:0);
                text("Duration "+(secondValue/60)+":"+(secondValue%60<10?"0":"")+(secondValue%60),252);
            }
            button("Back",544,true,()->depth--);
        }
        panel.measure(View.MeasureSpec.makeMeasureSpec(480,View.MeasureSpec.EXACTLY),
                      View.MeasureSpec.makeMeasureSpec(700,View.MeasureSpec.EXACTLY));
        panel.layout(0,0,480,700);
    }
    String observe(boolean refresh) {
        if(refresh && phase==0 && depth<2 && setting.equals("move")) {
            rotation++;phase=1;draw();
        }
        StringBuilder sb=new StringBuilder();
        for(int i=0;i<panel.getChildCount();i++) {
            TextView t=(TextView)panel.getChildAt(i);
            if(t.getVisibility()!=View.VISIBLE)continue;
            if(sb.length()>0)sb.append("|");
            sb.append(t instanceof Button?"B":"T").append(",").append(t.isEnabled()?1:0)
              .append(",").append(t.getText()).append(",").append(t.getLeft()).append(",")
              .append(t.getTop()).append(",").append(t.getRight()).append(",").append(t.getBottom());
        }
        return sb.toString();
    }
    void touch(int x,int y) {
        if(x<0||x>=480||y<0||y>=700)throw new IllegalArgumentException("outside");
        if(!pulse && setting.equals("late") && depth==1 && y<500){
            pulse=true;rotation++;draw();
        }
        for (int type:new int[]{MotionEvent.ACTION_DOWN,MotionEvent.ACTION_UP}) {
            MotionEvent e=MotionEvent.obtain(20L,type==MotionEvent.ACTION_UP?40L:20L,type,x,y,0);
            try { if(!panel.dispatchTouchEvent(e))throw new IllegalStateException("not handled"); }
            finally {e.recycle();}
        }
    }
    void settled() {draw();}
}
