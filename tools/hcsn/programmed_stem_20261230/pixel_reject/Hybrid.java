package lab.hepta.eye;

import java.awt.image.BufferedImage;
import java.util.Arrays;
import javax.swing.SwingUtilities;

/** Post hoc counterfactual. Keep the actual labels and 1/7 shapes fixed throughout. */
public final class Hybrid {
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==0 && "true".equals(System.getProperty("java.awt.headless")));
        BufferedImage[][][] batch=Reject.load();
        SwingUtilities.invokeAndWait(()->{
            Desktop panel=Desktop.fontCanvas();
            Reject.Reader reader=new Reject.Reader(new Glyphs.Library(),new Reject.VetoBank());
            Reject.roles=3;Reject.fault=0;
            for(boolean replace:new boolean[]{false,true}) {
                Reject.chart=batch[10][1].clone();
                if(replace) for(int d:new int[]{6,8,9}) Reject.chart[d]=batch[9][0][d];
                for(int arm:new int[]{Reject.FORCE,Reject.STRICT,Reject.SAFE_FORCE}) {
                    for(int i=0;i<8;i++) {
                        Cases.Surface s=new Cases.Surface(panel,reader,arm);
                        String goal=Lens.TARGET[i];
                        int[] v=Lab.trial(s,Reject.SEED+31L*i,Eye.FULL,0,0,goal);
                        System.out.println((replace?"hybrid":"original")+"\t"+Reject.ARMS[arm]+"\t"+
                            goal+"\t"+s.actions+"\t"+Arrays.toString(v));
                    }
                }
            }
        });
    }
}
