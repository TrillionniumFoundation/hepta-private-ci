package lab.crosscheck;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.drawable.BitmapDrawable;
import android.widget.ImageView;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.view.View;
import android.view.MotionEvent;
import android.os.Bundle;

/** Native Android Views. All data are immutable, in-memory fixtures. No platform clock or timer API. */
public final class StateActivity extends Activity {
    // The third column of the adjacent HTRBR001 fixture, in its physical row order.
    private static final int[] SECONDS={71,96,86,64,86,52,87,73};
    private static final String[] NAMES={"Birch","Cedar","Elm","Fir","Maple","Oak","Spruce","Willow"};
    private static final String[] TABS={"Clock","Timer","Stopwatch"};
    // Three independent display paths over the same nominal fixture.
    private static final int[] BARS={0x47,0x60,0x56,0x40,0x56,0x34,0x57,0x49};
    private static final int[] START={31,57,17,124,306,217,353,61};
    private static final int[] END={102,153,103,188,392,269,440,134};
    private int batch;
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
        String[] fields=code.split(" ");
        setting=fields[0];
        batch=Integer.parseInt(fields[1]);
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
    private boolean has(String... labels) {
        for(String v:labels)if(v.equals(setting))return true;
        return false;
    }
    private int row() {return has("shared_binding")?(item+1)%8:item;}
    private int shift() {return batch==0?0:batch==1?3:1+(7+13*row())%17;}
    private void putStrip() {
        int value=BARS[row()]+shift();
        if(has("image_error","image_alias","joint_text_image","joint_image_journal","joint_all"))value+=3;
        if(has("different_errors"))value+=4;
        int name=NAMES[has("image_alias")?(item+1)%8:item].charAt(0);
        Bitmap b=Bitmap.createBitmap(136,2,Bitmap.Config.ARGB_8888);
        for(int y=0;y<2;y++)for(int x=0;x<136;x++) {
            boolean on=x==0 || (x>=1&&x<8&&((name>>(7-x))&1)!=0) || (x>=9&&x<9+value);
            int color=on?0xff000000:0xffffffff;
            if(has("image_damage")&&y==1&&x==16)color=0xff808080;
            b.setPixel(x,y,color);
        }
        ImageView v=new ImageView(this);
        v.setScaleType(ImageView.ScaleType.FIT_XY);
        v.setImageBitmap(b);
        put(v,16,328,408,24);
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
            text(TABS[tab]+(depth==1?" library":depth==2?" detail":" journal"),16);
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
                int value=SECONDS[row()]+shift();
                if(has("coherent_error","image_alias","journal_alias","joint_text_image",
                       "joint_text_journal","joint_all","different_errors"))value+=3;
                text("Name "+NAMES[item],100);
                text("Seconds "+value,176);
                int second=value+(has("discord")?3:0);
                text("Duration "+(second/60)+":"+(second%60<10?"0":"")+(second%60),252);
                putStrip();
                if(!has("journal_absent"))button("Journal",396,true,()->{depth=3;});
            }
            if(depth==3) {
                int end=END[row()]+shift();
                if(has("journal_error","journal_alias","joint_text_journal","joint_image_journal","joint_all"))end+=3;
                if(has("different_errors"))end+=5;
                text("Source "+NAMES[has("journal_alias")?(item+1)%8:item],100);
                text("Start "+START[row()],176);
                text("End "+end,252);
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
            View t=panel.getChildAt(i);
            if(t.getVisibility()!=View.VISIBLE)continue;
            if(sb.length()>0)sb.append("|");
            String label;
            if(t instanceof ImageView) {
                Bitmap b=((BitmapDrawable)((ImageView)t).getDrawable()).getBitmap();
                StringBuilder payload=new StringBuilder("Strip ");
                for(int y=0;y<b.getHeight();y++)for(int x=0;x<b.getWidth();x++){
                    int pixel=b.getPixel(x,y);
                    payload.append(pixel==0xff000000?'1':pixel==0xffffffff?'0':'?');
                }
                label=payload.toString();
            } else {
                label=((TextView)t).getText().toString();
            }
            sb.append(t instanceof Button?"B":t instanceof ImageView?"P":"T").append(",").append(t.isEnabled()?1:0)
              .append(",").append(label).append(",").append(t.getLeft()).append(",")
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
