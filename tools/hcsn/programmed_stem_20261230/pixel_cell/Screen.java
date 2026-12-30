package lab.hepta.eye;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.os.Looper;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import java.util.ArrayDeque;

/** A detached 160 by 200 surface. No activity, window, input service or system gestures. */
final class Screen extends ViewGroup implements Lab.Surface, View.OnClickListener {
    private final ArrayDeque<Runnable> jobs=new ArrayDeque<Runnable>();
    private final Bitmap pixels=Bitmap.createBitmap(160,200,Bitmap.Config.ARGB_8888);
    private final Canvas bitmap=new Canvas(pixels);
    private final Paint paint=new Paint();
    private MotionEvent current;
    private int expected=-1,clicks;
    private Lab lab;
    private final class Tile extends Button {
        final int cell;
        Tile(Context c,int i) {
            super(c);
            cell=i;
            setOnClickListener(Screen.this);
            setLongClickable(false);
            setFocusable(false);
            setSoundEffectsEnabled(false);
            setHapticFeedbackEnabled(false);
            setStateListAnimator(null);
            setBackground(null);
            setPadding(0,0,0,0);
        }
        @Override protected void onDraw(Canvas g){display(g,lab.glyph(cell+5),0,0);}
        @Override public boolean post(Runnable job) {
            if (current!=null && !isAttachedToWindow() && expected==cell) {
                Lab.need(jobs.size()<12);
                jobs.add(job);
                return true;
            }
            return super.post(job);
        }
        @Override public boolean onTouchEvent(MotionEvent e) {
            return current!=null && expected==cell && !isAttachedToWindow() && super.onTouchEvent(e);
        }
    }
    Screen(Context c) {
        super(c);
        setWillNotDraw(false);
        setLayoutDirection(LAYOUT_DIRECTION_LTR);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        setImportantForAutofill(IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        for (int i=0;i<12;i++) addView(new Tile(c,i),new ViewGroup.LayoutParams(40,40));
        measure(MeasureSpec.makeMeasureSpec(160,MeasureSpec.EXACTLY),
                MeasureSpec.makeMeasureSpec(200,MeasureSpec.EXACTLY));
        layout(0,0,160,200);
    }
    @Override protected void onMeasure(int w,int h) {
        int s=MeasureSpec.makeMeasureSpec(40,MeasureSpec.EXACTLY);
        for(int i=0;i<12;i++) getChildAt(i).measure(s,s);
        setMeasuredDimension(160,200);
    }
    @Override protected void onLayout(boolean z,int l,int t,int r,int b) {
        for(int i=0;i<12;i++) {
            int x=(i%4)*40,y=80+(i/4)*40;
            getChildAt(i).layout(x,y,x+40,y+40);
        }
    }
    private void display(Canvas g,long mask,int x,int y) {
        paint.setColor(0xff203245);
        g.drawRect(x+1,y+1,x+39,y+39,paint);
        paint.setColor(0xffd9f1ff);
        for(int i=0;i<35;i++) if ((mask>>(34-i)&1)!=0) {
            int u=x+10+4*(i%5),v=y+6+4*(i/5);
            g.drawRect(u,v,u+4,v+4,paint);
        }
    }
    @Override protected void onDraw(Canvas g) {
        g.drawColor(0xff000000);
        display(g,lab.glyph(0),40,0);
        for(int i=0;i<4;i++) display(g,lab.glyph(i+1),i*40,40);
    }
    private void local() {
        Lab.need(getParent()==null && getWindowToken()==null && !isAttachedToWindow()
                 && Looper.myLooper()==Looper.getMainLooper());
    }
    @Override public void onClick(View v) {
        local();
        Lab.need(current!=null && expected>=0 && v==getChildAt(expected));
        lab.hit(((Tile)v).cell);
        clicks++;
    }
    @Override public boolean shouldDelayChildPressedState(){return false;}
    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        return e!=null && current==e && expected>=0 && !isAttachedToWindow() && super.dispatchTouchEvent(e);
    }
    public void show(Lab t){lab=t;}
    public void capture(int[] data) {
        local();
        draw(bitmap);
        pixels.getPixels(data,0,160,0,0,160,200);
    }
    public void press(int x,int y) {
        local();
        Lab.need(expected<0 && x>=0 && x<160 && y>=80 && y<200 && jobs.isEmpty());
        expected=(x/40)+(y/40-2)*4;
        int n=clicks;
        long start=(n+1L)*20L;
        for(int a=MotionEvent.ACTION_DOWN;a<=MotionEvent.ACTION_UP;a++) {
            current=MotionEvent.obtain(start,start+a*5,a,x,y,0);
            try {
                Lab.need(dispatchTouchEvent(current));
                int k=0;
                while(!jobs.isEmpty()) {
                    Lab.need(++k<=12);
                    jobs.removeFirst().run();
                }
                Lab.need(clicks==n+a);
            } finally {current.recycle(); current=null;}
        }
        expected=-1;
    }
}
