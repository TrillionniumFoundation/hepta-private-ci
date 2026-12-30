package lab.hepta.eye;

import java.awt.Graphics;
import java.awt.image.BufferedImage;
import java.util.Arrays;
import javax.swing.SwingUtilities;

/** The renderer alone receives the environment's glyph instruction. */
public final class FontTrial {
    static BufferedImage[] chart;
    static int role;
    static String fault;
    static final StringBuilder clicks=new StringBuilder();
    static final long[] SEEDS={701,751782303};
    static final String[] CASES={"normal","first4","permanent","bad","restored","wrong","missing"};

    static void display(Graphics g,long code,int x,int y,boolean key) {
        int d=-1;
        for(int i=0;i<10;i++) if(code==Lens.MASK[i]) d=i;
        if(d<0) {Desktop.display(g,code,x,y);return;}
        if(!key && d<2 && (fault.equals("permanent") ||
           (fault.equals("first4") && clicks.length()>=1 && clicks.length()<=4))) d=1-d;
        if((role&(key?1:2))==0) {Desktop.display(g,Lens.MASK[d],x,y);return;}
        g.drawImage(chart[d],x,y,null);
    }
    static final class Surface implements Lab.Surface {
        final Desktop canvas;
        final Glyphs.Head head;
        Surface(Desktop canvas,Glyphs.Head head) {this.canvas=canvas;this.head=head;}
        public void show(Lab lab) {canvas.show(lab);}
        public void press(int x,int y) {
            canvas.press(x,y);
            clicks.append((char)('a'+(y-80)/40*4+x/40));
        }
        public void capture(int[] image) {
            canvas.capture(image);
            head.convert(image,role);
        }
    }
    static void classify(int font,Glyphs.Library lib) {
        Glyphs.Tile[] tiles=new Glyphs.Tile[10];
        StringBuilder hashes=new StringBuilder();
        for(int i=0;i<10;i++) {
            tiles[i]=new Glyphs.Tile(chart[i]);
            if(i>0) hashes.append(',');
            hashes.append(Glyphs.digest(new Glyphs.Tile[]{tiles[i]},null));
        }
        System.out.println("B\t"+font+"\t"+Glyphs.digest(tiles,null)+"\t"+hashes);
        for(int a=0;a<Glyphs.NAMES.length;a++) {
            Glyphs.Head h=new Glyphs.Head(a,lib,a>=Glyphs.CAL?font:-1);
            int[] local=new int[10],global=new int[10];Arrays.fill(global,-1);
            for(int d=0;d<10;d++) local[d]=h.predict(tiles[d]);
            if((a==Glyphs.ASSIGN || a==Glyphs.DIRECT) && h.assign(tiles))
                for(int d=0;d<10;d++) global[d]=h.assigned.get(tiles[d]);
            System.out.println("C\t"+font+"\t"+Glyphs.NAMES[a]+"\t"+Arrays.toString(local)+
                "\t"+Arrays.toString(global));
        }
    }
    static void tasks(Desktop canvas,Glyphs.Library lib,int font,boolean legacy) {
        int low=legacy?0:1,high=legacy?0:3;
        boolean extra=font==4 || font==6 || font==8 || font==11;
        for(int a=0;a<Glyphs.NAMES.length;a++) {
            Glyphs.Head h=new Glyphs.Head(a,lib,a>=Glyphs.CAL?font:-1);
            Surface surface=new Surface(canvas,h);
            String initial=h.calibration==null?"-":h.calibration.identity();
            for(int t=0;t<(extra?CASES.length:1);t++) {
                fault=CASES[t];
                if(t==3 || t==4) {
                    h.transpose();
                    if(h.calibration!=null) {
                        String now=h.calibration.identity();
                        Lab.need(now.equals(initial)==(t==4));
                        System.out.println("R\t"+font+"\t"+Glyphs.NAMES[a]+"\t"+fault+
                                           "\t"+initial+"\t"+now);
                    }
                }
                int mode=t==5?3:t==6?4:0;
                for(int r=0;r<(t==0?2:1);r++) for(role=low;role<=high;role++) {
                    for(int i=0;i<8;i++) {
                        clicks.setLength(0);
                        int[] row=Lab.trial(surface,SEEDS[r]+31L*i,Eye.FULL,mode,0,Lens.TARGET[i]);
                        Lab.need(clicks.length()==row[3]);
                        System.out.println("T\t"+(legacy?-1:font)+"\t"+Glyphs.NAMES[a]+"\t"+
                            fault+"\t"+role+"\t"+r+"\t"+i+"\t"+clicks+"\t"+Arrays.toString(row));
                    }
                }
            }
        }
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==0 && "true".equals(System.getProperty("java.awt.headless")));
        SwingUtilities.invokeAndWait(()->{
            Desktop canvas=Desktop.fontCanvas();
            Lab.need(!canvas.isDisplayable() && canvas.getParent()==null);
            Glyphs.Library lib=new Glyphs.Library();
            tasks(canvas,lib,0,true);
            for(int f=0;f<Glyphs.FONT.length;f++) {
                chart=Glyphs.chart(f);
                classify(f,lib);
                tasks(canvas,lib,f,false);
            }
        });
    }
}
