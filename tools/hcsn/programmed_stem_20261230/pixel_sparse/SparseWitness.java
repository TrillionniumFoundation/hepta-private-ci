package lab.hepta.eye;

import java.util.Arrays;
import javax.swing.SwingUtilities;

/** Post hoc dump of the transient error case. The actor never receives the clean draft. */
public final class SparseWitness implements Lab.Surface {
    private final SparseSwing.Surface view;
    private final StringBuilder rows=new StringBuilder();
    private final int[] clean=new int[32000];
    private SparseWitness(Desktop c) {view=new SparseSwing.Surface(c,1,false);}
    public void show(Lab lab) {view.show(lab);}
    public void press(int x,int y) {view.press(x,y);}
    private static String read(int[] image) {
        StringBuilder text=new StringBuilder();
        for(int s=0;s<5;s++) {
            int x=s==0?40:(s-1)*40,y=s==0?0:40;
            long mask=0;
            for(int k=0;k<35;k++) {
                int p=(y+8+k/5*4)*160+x+12+k%5*4;
                mask=2*mask+((image[p]&255)>128?1:0);
            }
            char digit=mask==0?'-':'?';
            for(int i=0;i<12;i++) if(mask==Lens.MASK[i]) digit=i==11?'*':(char)('0'+i);
            text.append(digit);
        }
        return text.toString();
    }
    public void capture(int[] out) {
        view.canvas.capture(clean);
        view.capture(out);
        rows.append(view.clicks.length()).append(' ').append(read(clean)).append(' ')
            .append(read(out)).append('\n');
    }
    private static String describe(Desktop d,long seed,String goal,int arm,boolean requireWrong) {
        SparseWitness w=new SparseWitness(d);
        int[] v=arm<0?Lab.trial(w,seed,0,1,0,goal):Lab.trialSparse(w,seed,arm,1,0,goal);
        if(requireWrong && v[1]!=1) return "";
        return "seed "+seed+" goal "+goal+" arm "+arm+" actions "+w.view.clicks+
            "\ncounts "+Arrays.toString(v)+"\nstep actual shown\n"+w.rows.toString();
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==1 && "true".equals(System.getProperty("java.awt.headless")));
        long start=Long.parseLong(args[0]);
        SwingUtilities.invokeAndWait(()->{
            Desktop d=Desktop.testCanvas();
            int wrong=0;
            for(int r=0;r<8;r++) for(int i=0;i<8;i++) {
                long seed=start+65537L*r+31L*i;
                String goal=Lens.TARGET[i];
                String text=describe(d,seed,goal,Sparse.EARLY,true);
                if(!text.isEmpty()) {
                    wrong++;
                    System.out.print(text);
                    for(int arm:new int[]{Sparse.EARLY_DICT,Sparse.FIXED,-1})
                        System.out.print(describe(d,seed,goal,arm,false));
                }
            }
            Lab.need(wrong==1);
        });
    }
}
