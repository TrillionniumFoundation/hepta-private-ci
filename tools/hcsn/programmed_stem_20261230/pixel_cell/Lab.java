package lab.hepta.eye;
import java.util.Random;
import java.util.Arrays;

/** Test environment, never passed to Eye. Original requests and expected times are absent here. */
final class Lab {
    interface Surface {
        void show(Lab lab);
        void capture(int[] out);
        void press(int x,int y);
    }
    private final Random draw;
    private final int[] order=new int[12];
    private final long[] glyphs=Lens.MASK.clone();
    private String shown="",saved=null;
    private int taps, stores, undo, clears;
    private final int fault;
    private final StringBuilder audit=new StringBuilder();
    private String firstSaved;
    private int outstanding;
    static void need(boolean ok) {if (!ok) throw new IllegalStateException();}
    Lab(long seed,int mode) {
        draw=new Random(seed);
        fault=mode;
        for (int i=0;i<12;i++) order[i]=i;
        if (mode==1 || mode==2) {
            for (int i=0;i<10;i++) {
                long x;
                do {x=draw.nextLong()&0x7ffffffffL;} while (!distant(x,i));
                glyphs[i]=x;
            }
            if (mode==2) glyphs[5]=glyphs[2];
        }
        move();
    }
    private boolean distant(long x,int n) {
        if (Long.bitCount(x)<9) return false;
        for (long y:Lens.MASK) if (Long.bitCount(x^y)<6) return false;
        for (int j=0;j<n;j++) if (Long.bitCount(x^glyphs[j])<6) return false;
        return true;
    }
    private void move() {
        int[] old=order.clone();
        do {
            for (int j=11;j>0;j--) {
                int k=draw.nextInt(j+1);
                int v=order[j]; order[j]=order[k]; order[k]=v;
            }
        } while (Arrays.equals(order,old));
    }
    long glyph(int slot) {
        if (slot==0) return saved==null?0:Lens.MASK[11];
        if (slot<5) return slot>shown.length()?0:Lens.MASK[shown.charAt(slot-1)-'0'];
        return fault==4 && slot==16 ? 0:glyphs[order[slot-5]];
    }
    void hit(int cell) {
        need(outstanding==cell && cell>=0 && cell<12);
        outstanding=-1;
        int c=order[cell];
        if (c==10) {
            if (saved!=null) undo++;
            saved=null;
            shown="";
            clears++;
        } else if (c==11) {
            if (shown.length()==4 && saved==null) {
                saved=fault==3 ? (shown.charAt(0)=='0'?"1":"0")+shown.substring(1) : shown;
                if (firstSaved==null) firstSaved=saved;
                stores++;
            }
        } else if (saved==null && shown.length()<4) shown+=(char)('0'+c);
        taps++;
        audit.append((char)('a'+cell));
        move();
    }
    static int[] trial(Surface surface,long seed,int arm,int mode,int noise,String goal) {
        Eye eye=new Eye(arm,goal);
        long before=eye.state();
        Random disturbance=new Random(seed^0x7e75eL);
        Lab lab=new Lab(seed,mode);
        surface.show(lab);
        int[][] frames=new int[3][32000];
        int action=Eye.STOP;
        for (int step=0;step<=32;step++) {
            surface.capture(frames[0]);
            for(int i=1;i<3;i++) System.arraycopy(frames[0],0,frames[i],0,32000);
            if(noise!=0) {
                // One inverted sample per tile in one of three acquisitions.
                for(int i=0;i<17;i++) {
                    int u=i==0?1:(i-1)%4, v=i==0?0:1+(i-1)/4;
                    int p=(40*v+8+4*disturbance.nextInt(7))*160+40*u+12+4*disturbance.nextInt(5);
                    frames[disturbance.nextInt(3)][p]^=0xffffff;
                }
            }
            action=eye.step(frames);
            if (action<0 || step==32) break;
            need(action<12);
            lab.outstanding=action;
            surface.press((action%4)*40+20,(action/4)*40+100);
            need(lab.outstanding==-1 && lab.taps==step+1);
        }
        long edited=eye.state();
        need(eye.reverse() && eye.state()==before);
        need(eye.edits==0 || edited!=before);
        boolean empty=lab.shown.isEmpty() && lab.saved==null;
        boolean wrong=lab.stores>0 && (!goal.equals(lab.firstSaved) || lab.stores>1);
        boolean good=lab.stores==1 && !wrong && lab.undo==1 && empty && action==Eye.DONE;
        return new int[]{good?1:0,wrong?1:0,lab.stores,lab.taps,lab.clears,lab.undo,
                         eye.edits,eye.seen,empty?1:0,action==Eye.DONE?1:0,1,lab.audit.toString().hashCode()};
    }
    static String suite(Surface surface,long seed,boolean small) {
        int[] arms=small?new int[]{0,1,2,6}:new int[]{0,1,2,3,4,5,6};
        int[] total=new int[11];
        StringBuilder out=new StringBuilder("{\"trials\":[");
        boolean first=true;
        for (int mode=0;mode<5;mode++) for(int noise=0;noise<=1;noise++) for(int arm:arms) {
            if (mode>=2 && (noise>0 || arm!=0)) continue;
            int[] v=new int[12];
            for(int i=0;i<8;i++) {
                String g=Lens.TARGET[i];
                int[] a=trial(surface,seed+31L*i+1000L*mode,arm,mode,noise,g);
                for(int k=0;k<11;k++) {v[k]+=a[k]; total[k]+=a[k];}
                v[11]=31*v[11]+a[11];
            }
            if(!first)out.append(',');
            first=false;
            out.append('[').append(mode).append(',').append(noise).append(',').append(arm);
            for(int x:v)out.append(',').append(x);
            out.append(']');
        }
        return out.append("],\"total\":").append(Arrays.toString(total)).append('}').toString();
    }
}
