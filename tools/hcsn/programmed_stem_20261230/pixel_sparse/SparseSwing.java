package lab.hepta.eye;

import java.util.ArrayList;
import java.util.Arrays;
import javax.swing.SwingUtilities;

/** Desktop-only harness. No controller receives this class or the Surface. */
public final class SparseSwing {
    private static final String[] NAMES={
        "OLD","DICT","NO_EDIT","SCRIPT","FIXED","FIXED_DICT","EARLY","EARLY_DICT","TEN","SINGLE"
    };
    private static final int[] OLD={Eye.FULL,Eye.DIRECT,Eye.NO_EDIT,Eye.SCRIPT};
    private static final String[] CASES={"raw","first4","permanent","reordered","hidden","occluded"};
    private static final long ORIGINAL=0x51cce55L;
    private static final long[] PRIOR={701,247709,470191,935727,719459,792431};

    static final class Surface implements Lab.Surface {
        final Desktop canvas;
        final int mode;
        final boolean track;
        final StringBuilder clicks=new StringBuilder();
        int[] first;
        final ArrayList<int[]> list=new ArrayList<int[]>();
        Surface(Desktop c,int mode,boolean track) {
            this.canvas=c;this.mode=mode;this.track=track;
        }
        public void show(Lab lab) {canvas.show(lab);}
        public void press(int x,int y) {
            canvas.press(x,y);
            clicks.append((char)('a'+(y-80)/40*4+x/40));
        }
        private static long glyph(int[] image,int x,int y) {
            long code=0;
            for(int i=0;i<35;i++) {
                int p=(y+8+i/5*4)*160+x+12+i%5*4;
                code=2*code+((image[p]&255)>128?1:0);
            }
            return code;
        }
        private static void draw(int[] image,int x,int y,long mask) {
            for(int i=0;i<35;i++) {
                int rgb=(mask&(1L<<(34-i)))==0?0xff203245:0xffd9f1ff;
                int p=(y+6+i/5*4)*160+x+10+i%5*4;
                for(int h=0;h<4;h++) Arrays.fill(image,p+h*160,p+h*160+4,rgb);
            }
        }
        public void capture(int[] out) {
            canvas.capture(out);
            int n=clicks.length();
            if(mode==1 && n>=1 && n<=4 || mode==2) {
                for(int j=0;j<4;j++) {
                    long g=glyph(out,40*j,40);
                    if(g==Lens.MASK[0]) draw(out,40*j,40,Lens.MASK[1]);
                    else if(g==Lens.MASK[1]) draw(out,40*j,40,Lens.MASK[0]);
                }
            }
            if(mode==3 && n==1) first=out.clone();
            if(mode==3 && n==2) System.arraycopy(first,0,out,0,out.length);
            if(mode==4) draw(out,40,0,0L);
            if(mode==5 && n==1) draw(out,0,80,0L);
            if(track) list.add(out.clone());
        }
    }
    static int[][] frame(Surface s,int index) {
        int[] f=s.list.get(index);
        return new int[][]{f,f,f};
    }
    static boolean erased(Sparse e) {
        return e.terminal() && e.scrubbed() && e.request()==null && e.reverse();
    }
    static String lifecycle(Surface s,String goal,int arm) {
        // Replay measurements from real successful fresh-board trials.
        if(s.list.size()<3) return "000000000";
        int[][] a=frame(s,0),b=frame(s,1),c=frame(s,2);
        Sparse e=new Sparse(arm,goal);
        Sparse.Ticket t=e.request(),u=e.request();
        boolean order=e.deliver(t,a)==Sparse.IGNORED && e.seen==0;
        int tap=e.deliver(u,a);
        boolean repeat=tap>=0 && e.deliver(u,b)==Sparse.IGNORED && e.seen==1 && e.edits==0;
        Sparse.Ticket pending=e.request();
        e.cancel();e.cancel();
        boolean cancelled=erased(e) && e.deliver(pending,b)==Sparse.IGNORED &&
            e.seen==1 && e.edits==0 && erased(e);
        Sparse f=new Sparse(arm,goal);
        Sparse.Ticket first=f.request();
        boolean cross=f.deliver(pending,b)==Sparse.IGNORED && f.seen==0 &&
            f.deliver(first,a)==tap;
        f.step(b);
        int edits=f.edits;
        Sparse.Ticket old=f.request();
        f.cancel();
        boolean modified=edits==1 && f.deliver(old,c)==Sparse.IGNORED &&
            f.edits==edits && f.seen==2 && erased(f);
        Sparse g=new Sparse(arm,goal);
        boolean replay=true;
        for(int i=0;i<s.list.size();i++) {
            int expected=i<s.clicks.length()?s.clicks.charAt(i)-'a':Sparse.DONE;
            replay &= g.step(frame(s,i))==expected;
        }
        boolean terminal=erased(g) && g.step(a)==Sparse.IGNORED && g.seen==s.list.size();
        Sparse h=new Sparse(arm,goal);
        boolean oldContent=h.step(a)==tap && h.step(a)==Sparse.STOP && erased(h);
        Sparse m=new Sparse(arm,goal);
        boolean invalid=m.step(new int[][]{a[0]})==Sparse.STOP && erased(m);
        StringBuilder r=new StringBuilder();
        for(boolean v:new boolean[]{order,repeat,cancelled,cross,modified,replay,terminal,oldContent,invalid})
            r.append(v?'1':'0');
        return r.toString();
    }
    private static void run(Desktop canvas,String set,long seed,int round,boolean suite,int transform) {
        for(int mode=0;mode<5;mode++) for(int noise=0;noise<2;noise++) {
            if(transform!=0 && (mode!=1 || noise!=0)) continue;
            for(int i=0;i<8;i++) {
                long current=seed+31L*i+(suite?1000L*mode:0);
                String goal=Lens.TARGET[i];
                for(int j=0;j<NAMES.length;j++) {
                    boolean track=transform==0 && mode==1 && noise==0 &&
                        set.equals("fresh") && j>=4 && j<=7;
                    Surface s=new Surface(canvas,transform,track);
                    int[] v=j<4 ? Lab.trial(s,current,OLD[j],mode,noise,goal)
                                : Lab.trialSparse(s,current,j-4,mode,noise,goal);
                    Lab.need(v[3]==s.clicks.length());
                    String checks=track?lifecycle(s,goal,j-4):"-";
                    System.out.println("T\t"+set+"\t"+mode+"\t"+noise+"\t"+CASES[transform]+
                        "\t"+round+"\t"+i+"\t"+NAMES[j]+"\t"+s.clicks+"\t"+
                        Arrays.toString(v)+"\t"+checks);
                }
            }
        }
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==2 && "true".equals(System.getProperty("java.awt.headless")));
        long fresh=Long.parseLong(args[0]), replay=Long.parseLong(args[1]);
        SwingUtilities.invokeAndWait(()->{
            Desktop canvas=Desktop.testCanvas();
            Lab.need(!canvas.isDisplayable() && canvas.getParent()==null);
            for(long seed:new long[]{ORIGINAL,701L,247709L})
                System.out.println("S\t"+Lab.suite(canvas,seed,false));
            for(int i=0;i<8;i++) {
                run(canvas,"audit",ORIGINAL+65537L*i,i,false,0);
                run(canvas,"fresh",fresh+65537L*i,i,false,0);
                for(int t=1;t<CASES.length;t++)
                    run(canvas,"overlay",fresh+65537L*i,i,false,t);
            }
            for(int i=0;i<PRIOR.length;i++) run(canvas,"prior",PRIOR[i],i,true,0);
            run(canvas,"replay",replay,0,true,0);
        });
    }
}
