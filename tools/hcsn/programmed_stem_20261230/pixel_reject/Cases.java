package lab.hepta.eye;

import java.awt.image.BufferedImage;
import javax.swing.SwingUtilities;

/** Post hoc trace collector for the two predeclared conditions with unexpected wrong saves. */
public final class Cases {
    static final class Surface implements Lab.Surface {
        final Reject.Surface original;
        String actions="";
        Surface(Desktop panel,Reject.Reader reader,int arm) {
            original=new Reject.Surface(panel,reader,arm);
        }
        public void show(Lab l) {original.show(l);}
        public void capture(int[] out) {original.capture(out);}
        public void press(int x,int y) {
            int k=(y-80)/40*4+x/40;
            long raw=original.app.glyph(k+5);
            int d=0;
            while(d<12 && Lens.MASK[d]!=raw) d++;
            Lab.need(d<12);
            actions+="0123456789CS".charAt(d);
            original.press(x,y);
        }
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==0 && "true".equals(System.getProperty("java.awt.headless")));
        BufferedImage[][][] batch=Reject.load();
        SwingUtilities.invokeAndWait(()->{
            Desktop panel=Desktop.fontCanvas();
            Reject.Reader reader=new Reject.Reader(new Glyphs.Library(),new Reject.VetoBank());
            Reject.roles=3;
            for(int test=0;test<2;test++) for(int f=7;f<11;f++) {
                Reject.fault=test==0?0:3;
                Reject.chart=batch[f][test==0?1:0];
                int arm=test==0?Reject.FORCE:Reject.PEN;
                for(int j=0;j<8;j++) {
                    String goal=Lens.TARGET[j];
                    Surface s=new Surface(panel,reader,arm);
                    int[] v=Lab.trial(s,Reject.SEED+31L*j,Eye.FULL,0,0,goal);
                    if(v[1]==1) {
                        Lab.need(s.actions.length()==6 && s.actions.endsWith("SC") &&
                            v[9]==1 && v[5]==1 && v[8]==1);
                        System.out.println(test+"\t"+f+"\t"+goal+"\t"+s.actions+"\t"+
                                           s.original.clicks+"\t"+s.original.foreign);
                    }
                }
            }
        });
    }
}
