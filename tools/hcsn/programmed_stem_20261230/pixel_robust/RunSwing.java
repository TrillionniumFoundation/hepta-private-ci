package lab.hepta.eye;

import java.util.Arrays;
import java.util.ArrayList;
import javax.swing.SwingUtilities;

/** Detached Swing test harness. The controller never sees task state or injection coordinates. */
public final class RunSwing {
    static final long WITNESS=26741525712094413L;
    static final String[] ARMS={"WEIGHT","DICT","NO_EDIT","FIXED","EARLY"};
    static final class Track implements Lab.Surface {
        final Desktop c;
        final ArrayList<int[]> frames=new ArrayList<int[]>();
        Track(Desktop canvas) {c=canvas;}
        public void show(Lab lab) {c.show(lab);}
        public void press(int x,int y) {c.press(x,y);}
        public void capture(int[] out) {c.capture(out);frames.add(out.clone());}
        int[][] frame(int i) {
            int[] f=frames.get(i);
            return new int[][]{f,f,f};
        }
    }
    private static void lifecycle(Track t,int arm,String goal,String actions) {
        Robust e=new Robust(arm,goal);
        Robust.Ticket a=e.request(),b=e.request();
        Lab.need(e.deliver(a,t.frame(0))==Robust.IGNORED && e.seen==0);
        Lab.need(e.deliver(b,t.frame(0))==actions.charAt(0)-'a');
        Lab.need(e.deliver(b,t.frame(1))==Robust.IGNORED && e.seen==1);
        Robust.Ticket pending=e.request();
        e.cancel();e.cancel();
        Lab.need(e.scrubbed() && e.reverse() && e.deliver(pending,t.frame(1))==Robust.IGNORED);
        Robust f=new Robust(arm,goal);
        long state=f.state();
        Lab.need(f.deliver(pending,t.frame(0))==Robust.IGNORED);
        for(int i=0;i<=12;i++) Lab.need(f.step(t.frame(i))==actions.charAt(i)-'a');
        Lab.need(f.edits==10 && f.readbacks==10 && f.state()!=state);
        pending=f.request();
        f.cancel();
        Lab.need(f.scrubbed() && f.reverse() && f.state()==state &&
            f.deliver(pending,t.frame(13))==Robust.IGNORED && f.request()==null);
        Robust g=new Robust(arm,goal);
        for(int i=0;i<t.frames.size();i++) {
            int k=i<actions.length()?actions.charAt(i)-'a':Robust.DONE;
            Lab.need(g.step(t.frame(i))==k);
        }
        Lab.need(g.terminal() && g.scrubbed() && g.step(t.frame(0))==Robust.IGNORED);
        Robust h=new Robust(arm,goal);
        Lab.need(h.step(t.frame(0))>=0 && h.step(t.frame(0))==Robust.STOP && h.scrubbed());
        Robust m=new Robust(arm,goal);
        Lab.need(m.step(new int[][]{t.frame(0)[0]})==Robust.STOP && m.scrubbed());
    }
    private static PixelFault run(Desktop c,long seed,String goal,int arm,int mode,int noise,
            String group,int fault,int index,int col,int value,boolean check) {
        Track t=check?new Track(c):null;
        PixelFault view=new PixelFault(check?t:c,fault,index,col,value);
        int[] v=arm<3 ? Lab.trialRobust(view,seed,arm,mode,noise,goal) :
            Lab.trialSparse(view,seed,arm==3?Sparse.FIXED:Sparse.EARLY,mode,noise,goal);
        String seq=view.actions.toString();
        Lab.need(v[3]==seq.length() && v[7]==seq.length()+1);
        if(fault==PixelFault.SINGLE) Lab.need(view.changes==1);
        if(check) lifecycle(t,arm,goal,seq);
        String trace="-";
        if(fault!=PixelFault.SINGLE)
            trace=String.join(",",Arrays.copyOf(view.truth,v[7]))+"/"+String.join(",",Arrays.copyOf(view.shown,v[7]));
        System.out.println(group+"\t"+seed+"\t"+goal+"\t"+ARMS[arm]+"\t"+mode+"\t"+noise+
                "\t"+index+"\t"+col+"\t"+value+"\t"+seq+"\t"+view.changes+"\t"+Arrays.toString(v)+
                "\t"+trace+"\t"+(check?1:0));
        return view;
    }
    private static void exhaust(Desktop c,long seed,String goal,int arm) {
        PixelFault clean=run(c,seed,goal,arm,1,1,"basis",PixelFault.CLEAN,-1,-1,-1,false);
        int n=clean.actions.length();
        for(int j=1;j<n;j++) {
            String raw=clean.truth[j];
            int length=raw.length()-1;
            for(int column=0;column<length;column++) for(int y=0;y<10;y++) {
                if(y==raw.charAt(column+1)-'0') continue;
                String lab;
                if(j==n-1) lab="post";
                else if(j==n-2) lab="pre";
                else if(j>n-6) lab=column+1==length?"entry_new":"entry_old";
                else lab=column+1==length?"probe_new":"probe_old";
                if(arm>=3) lab="sparse";
                PixelFault v=run(c,seed,goal,arm,1,1,"one_"+lab,PixelFault.SINGLE,j,column,y,false);
                Lab.need(v.actions.substring(0,j).equals(clean.actions.substring(0,j)));
            }
        }
    }
    public static void main(String[] args) throws Exception {
        Lab.need("true".equals(System.getProperty("java.awt.headless")) && args.length==1);
        final long base=Long.parseLong(args[0]);
        for(int i=0;i<8;i++) Lab.need((Integer.bitCount(i)>=2)==(2*Lens.FLOW[i]>=Lens.FULL));
        SwingUtilities.invokeAndWait(()->{
            Desktop c=Desktop.testCanvas();
            Lab.need(!c.isDisplayable() && c.getParent()==null);
            for(int i=0;i<Lens.TARGET.length;i++) {
                String goal=Lens.TARGET[i];
                long seed=base+31L*i;
                for(int arm=0;arm<5;arm++) {
                    for(int mode=0;mode<=5;mode++) for(int noise=0;noise<2;noise++)
                        run(c,seed,goal,arm,mode,noise,"raw",PixelFault.CLEAN,-1,-1,-1,
                            mode==1 && noise==0 && arm<=1);
                    if(arm==2) continue;
                    run(c,seed,goal,arm,1,0,"permanent",PixelFault.PERMANENT,-1,-1,-1,false);
                    run(c,seed,goal,arm,1,0,"icon",PixelFault.HIDE_FLAG,-1,-1,-1,false);
                    run(c,WITNESS+31L*i,goal,arm,1,0,"first4",PixelFault.FIRST4,-1,-1,-1,false);
                    exhaust(c,seed,goal,arm);
                }
            }
        });
    }
}
