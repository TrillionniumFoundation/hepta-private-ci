package lab.hepta.eye;

import java.awt.BasicStroke;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.geom.Path2D;
import java.awt.image.BufferedImage;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import javax.swing.SwingUtilities;

/** Supplementary vetoes, downstream of the unchanged Glyphs.PEN. */
public final class Reject {
    static final int PEN=0,GATE=1,NEG=2,GEO=3,DUAL=4,STRICT=5,FORCE=6,SAFE_FORCE=7;
    static final String[] ARMS={"PEN","GATE","NEG","GEO","DUAL","STRICT","FORCE","SAFE_FORCE"};
    static final String[] TEST={"normal","blank0","X0","slash1","slash7","O0","I1","swap"};
    static final String[] CANCEL={"firstStop","firstClear","saveStop","saveClear","noClear","hidden"};
    static final int SIDE=38,CHARS=35;
    static final long SEED=358107763L;

    // Only the ten previously observed interference classes, in the prescribed order.
    static final int[][][] PATHS={
        {{9,20,31,20},{20,9,20,31}},
        {{12,20,28,20}},
        {{14,33,26,7}},
        {{10,16,30,16},{10,24,30,24}},
        {{13,31,27,9},{10,14,12,9,17,10,18,14,16,19,11,18,10,14},
            {22,26,24,21,29,22,30,26,28,31,23,30,22,26}},
        {{20,30,20,30}},
        {{20,14,20,14},{20,26,20,26}},
        {{11,9,29,31},{11,31,29,9}},
        {{13,14,14,10,18,8,24,9,27,12,27,15,20,21,20,24},{20,30,20,30}},
        {{16,9,12,31},{27,9,23,31},{10,16,31,16},{9,24,30,24}}
    };
    static final class Row {
        final int symbol;
        final double[] w;
        Row(int k,double[] src) {symbol=k;w=src.clone();}
    }
    static final class VetoBank {
        final ArrayList<Row> rows=new ArrayList<Row>();
        int skipped;
        VetoBank() {
            for(int k=0;k<PATHS.length;k++) for(float width:new float[]{2f,3.5f,5f})
                for(double slope:new double[]{-.14,0,.17}) {
                    BufferedImage im=new BufferedImage(40,40,BufferedImage.TYPE_INT_ARGB);
                    Graphics2D g=Glyphs.ink(im);
                    try {
                        g.translate(20,20);g.shear(-slope,0);g.translate(-20,-20);
                        g.setStroke(new BasicStroke(width,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));
                        for(int[] xy:PATHS[k]) {
                            Path2D.Double path=new Path2D.Double();
                            path.moveTo(xy[0],xy[1]);
                            for(int i=2;i<xy.length;i+=2) path.lineTo(xy[i],xy[i+1]);
                            g.draw(path);
                        }
                    } finally {g.dispose();}
                    try {
                        rows.add(new Row(k,new Glyphs.Shape(new Glyphs.Tile(im)).vector));
                    } catch(IllegalArgumentException flat) {skipped++;}
                }
        }
        String identity() {
            double[][] w=new double[rows.size()][];
            for(int i=0;i<w.length;i++) w[i]=rows.get(i).w;
            return Glyphs.digest(new Glyphs.Tile[0],w);
        }
    }
    static int geometry(Glyphs.Tile tile,int best,Glyphs.Shape shape) {
        boolean[] ink=new boolean[SIDE*SIDE];
        int t=SIDE,b=-1,l=SIDE,r=-1,total=0;
        for(int p=0;p<ink.length;p++) {
            if((tile.pixels[p]>>>8&255)<138) continue;
            ink[p]=true;total++;
            int x=p%SIDE,y=p/SIDE;
            t=Math.min(t,y);b=Math.max(b,y);l=Math.min(l,x);r=Math.max(r,x);
        }
        int h=b-t+1,w=r-l+1;
        int veto=(h<12 || w<4 || 5*w<h || 100*w>128*h)?1:0;
        if(total==0) return veto;
        int longest=0;
        for(int y=t;y<=b;y++) {
            int row=y-t;
            if((best==7 && row*3>h) || (best==4 && (row*10<h*4 || row*10>h*9))) continue;
            int run=0;
            for(int x=l;x<=r;x++) {
                if(ink[y*SIDE+x]) run++; else run=0;
                longest=Math.max(longest,run);
            }
        }
        if((best==7 && 100*longest<65*w)||(best==4 && 100*longest<60*w)) veto|=2;
        int[] queue=new int[ink.length];
        int components=0;
        for(int p=0;p<ink.length;p++) if(ink[p]) {
            int start=0,n=1;queue[0]=p;ink[p]=false;
            while(start<n) {
                int q=queue[start++],x=q%SIDE,y=q/SIDE;
                for(int yy=Math.max(0,y-1);yy<=Math.min(SIDE-1,y+1);yy++)
                    for(int xx=Math.max(0,x-1);xx<=Math.min(SIDE-1,x+1);xx++) {
                        int z=yy*SIDE+xx;
                        if(ink[z]) {ink[z]=false;queue[n++]=z;}
                    }
            }
            if(n>=4 && 100*n>=3*total) components++;
        }
        if(components!=1) veto|=4;
        int expect=best==8?2:(best==0||best==6||best==9)?1:0;
        if(best==4?shape.holes>1:shape.holes!=expect) veto|=8;
        return veto;
    }
    static final class Read {
        double top=-2,gap=0,negative=-2;
        int best=-1,bad=-1,passes=0,geometric=-1;
        int label(int a) {
            if(a==PEN || a==FORCE) return best;
            if(a==GATE) return (passes&1)!=0?best:-1;
            if(a==NEG) return (passes&2)!=0?best:-1;
            if(a==GEO) return (passes&4)!=0?best:-1;
            if(a==DUAL) return (passes&6)==6?best:-1;
            return passes==7?best:-1;
        }
    }
    static final class Reader {
        final Glyphs.Head pen;
        final VetoBank bank;
        final HashMap<Glyphs.Tile,Read> cache=new HashMap<Glyphs.Tile,Read>();
        Reader(Glyphs.Library source,VetoBank reject) {
            pen=new Glyphs.Head(Glyphs.PEN,source,-1);bank=reject;
        }
        Read read(Glyphs.Tile tile) {
            Read cached=cache.get(tile);
            if(cached!=null) return cached;
            Read v=new Read();cache.put(tile,v);
            if(tile.empty()) return v;
            Glyphs.Shape x;
            try {x=new Glyphs.Shape(tile);} catch(IllegalArgumentException flat) {return v;}
            int d=pen.predict(tile);
            if(d<0) return v;
            v.best=d;
            double[] scores=pen.scores(tile);
            v.top=scores[d];double runner=-2;
            for(int i=0;i<10;i++) if(i!=d) runner=Math.max(runner,scores[i]);
            v.gap=v.top-runner;
            for(Row row:bank.rows) {
                double z=Glyphs.dot(x.vector,row.w);
                if(z>v.negative) {v.negative=z;v.bad=row.symbol;}
            }
            v.geometric=geometry(tile,d,x);
            if(v.top>=.52 && v.gap>=.07) v.passes|=1;
            if(v.top>v.negative+.035) v.passes|=2;
            if(v.geometric==0) v.passes|=4;
            return v;
        }
        void convert(int[] image,int roles,int arm) {
            if((roles&2)!=0) for(int j=1;j<=4;j++) {
                Glyphs.Tile t=new Glyphs.Tile(image,j);
                if(t.empty()) continue;
                int y=read(t).label(arm);
                if(y<0) {Transfer.Reader.patch(image,5,-1);return;}
                Transfer.Reader.patch(image,j,y);
            }
            if((roles&1)==0) return;
            Glyphs.Tile[] digits=new Glyphs.Tile[10];
            int[] positions=new int[10];
            HashSet<Glyphs.Tile> seen=new HashSet<Glyphs.Tile>();
            int n=0;
            for(int j=5;j<=16;j++) {
                Glyphs.Tile t=new Glyphs.Tile(image,j);
                if(t.legacy()>=10) continue;
                if(n==10 || !seen.add(t) || read(t).label(arm)<0) {
                    Transfer.Reader.patch(image,5,-1);return;
                }
                positions[n]=j;digits[n++]=t;
            }
            boolean force=arm==FORCE || arm==SAFE_FORCE;
            if(n!=10 || (force && !pen.assign(digits))) {
                Transfer.Reader.patch(image,5,-1);return;
            }
            for(int j=0;j<10;j++) {
                int d=force?pen.assigned.get(digits[j]):read(digits[j]).label(arm);
                Transfer.Reader.patch(image,positions[j],d);
            }
        }
    }

    static BufferedImage[] chart;
    static int fault,roles;
    static int alternate(int d) {
        if(fault==1 && d==0) return 34;
        if(fault==2 && d==0) return 17;
        if((fault==3 && d==1)||(fault==4 && d==7)) return 12;
        if(fault==5 && d==0) return 22;
        if(fault==6 && d==1) return 20;
        if(fault==7 && d<2) return 1-d;
        return d;
    }
    static void display(Graphics g,long instruction,int x,int y,boolean key) {
        if((roles&(key?1:2))!=0) {
            for(int d=0;d<10;d++) if(instruction==Lens.MASK[d]) {
                g.drawImage(chart[alternate(d)],x,y,null);
                return;
            }
        }
        Desktop.display(g,instruction,x,y);
    }
    static BufferedImage[][][] load() throws IOException {
        DataInputStream in=new DataInputStream(new BufferedInputStream(System.in));
        Lab.need(in.readLong()==0x52454a4543543031L);
        BufferedImage[][][] out=new BufferedImage[11][4][CHARS];
        for(int f=0;f<11;f++) for(int p=0;p<4;p++) for(int i=0;i<CHARS;i++) {
            BufferedImage im=new BufferedImage(40,40,BufferedImage.TYPE_INT_ARGB);
            for(int y=0;y<40;y++) for(int x=0;x<40;x++) {
                int alpha=in.readUnsignedByte();
                if(x==0 || y==0 || x==39 || y==39) Lab.need(alpha==0);
                int rgb=0xff000000;
                for(int k=0;k<24;k+=8) {
                    int fg=(Glyphs.FG>>>k)&255,bg=(Glyphs.BG>>>k)&255;
                    rgb|=((fg*alpha+bg*(255-alpha)+127)/255)<<k;
                }
                im.setRGB(x,y,rgb);
            }
            out[f][p][i]=im;
        }
        Lab.need(in.read()==-1);
        return out;
    }
    static final class Surface implements Lab.Surface {
        final Desktop canvas;
        final int arm;
        final Reader reader;
        Lab app;
        int foreign;
        boolean missing;
        final StringBuilder clicks=new StringBuilder();
        Surface(Desktop canvas,Reader reader,int arm) {
            this.canvas=canvas;this.reader=reader;this.arm=arm;
        }
        public void show(Lab lab) {app=lab;canvas.show(lab);}
        public void press(int x,int y) {
            int key=(y-80)/40*4+x/40;
            long g=app.glyph(key+5);
            for(int i=0;i<10;i++) if(g==Lens.MASK[i] && alternate(i)>=10) foreign++;
            canvas.press(x,y);
            clicks.append((char)('a'+key));
        }
        public void capture(int[] image) {
            canvas.capture(image);
            if(missing) for(int j=5;j<=16;j++)
                if(new Glyphs.Tile(image,j).legacy()==10) Transfer.Reader.patch(image,j,-1);
            reader.convert(image,roles,arm);
        }
    }
    static int visibleClear(int[] pixels,String expected) {
        StringBuilder shown=new StringBuilder();
        for(int i=1;i<=4;i++) {
            Glyphs.Tile t=new Glyphs.Tile(pixels,i);
            if(t.empty()) continue;
            int digit=t.legacy();
            if(digit<0 || digit>9 || shown.length()!=i-1) return -1;
            shown.append((char)('0'+digit));
        }
        if(!shown.toString().equals(expected)) return -1;
        // Inspect the same 35 positions as Eye for the saved flag.
        long code=0;
        for(int i=0;i<35;i++) {
            int rgb=pixels[(8+i/5*4)*160+52+i%5*4];
            code=2*code+((rgb&255)+(rgb>>>8&255)+(rgb>>>16&255)>382?1:0);
        }
        if(code!=(expected.length()==4?Lens.MASK[11]:0)) return -1;
        int index=-1;
        for(int j=5;j<=16;j++) {
            int y=new Glyphs.Tile(pixels,j).legacy();
            if(y<0) return -1;
            if(y==10) {
                if(index>=0) return -1;
                index=j-5;
            }
        }
        return index;
    }
    static int[] cancel(Surface surface,int test,int i) {
        String goal=Lens.TARGET[i];
        Lab lab=new Lab(SEED+31L*i,test==5?3:0);
        surface.show(lab);
        Sparse actor=new Sparse(Sparse.FIXED,goal);
        int threshold=test<2?1:5;
        int[] image=new int[32000];
        int[][] frames={image,image,image};
        int fired=0,late=0,clear=0,ack=0;
        for(int j=0;j<threshold;j++) {
            surface.capture(image);
            int key=actor.step(frames);
            if(key<0) break;
            lab.auditHit(surface,key);
        }
        if(surface.clicks.length()==threshold) {
            fired=1;
            Sparse.Ticket pending=actor.request();
            actor.cancel();actor.cancel();
            surface.missing=test==4;
            surface.capture(image);
            if(pending!=null && actor.deliver(pending,frames)==Sparse.IGNORED &&
               actor.terminal() && actor.scrubbed()) late=1;
            if(test!=0 && test!=2) {
                int key=visibleClear(image,threshold==1?goal.substring(0,1):goal);
                if(key>=0) {
                    lab.auditHit(surface,key);
                    clear=1;
                    surface.capture(image);
                    if(visibleClear(image,"")>=0) ack=1;
                }
            }
        }
        int[] truth=lab.auditTruth(goal);
        return new int[]{1,fired,late,actor.scrubbed()?1:0,clear,ack,
                         truth[0],truth[1],truth[2],truth[3],surface.clicks.length()};
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==0 && "true".equals(System.getProperty("java.awt.headless")));
        BufferedImage[][][] images=load();
        SwingUtilities.invokeAndWait(()->{
            Desktop canvas=Desktop.fontCanvas();
            Lab.need(!canvas.isDisplayable() && canvas.getParent()==null);
            Glyphs.Library lib=new Glyphs.Library();
            VetoBank bank=new VetoBank();
            System.out.println("N\t"+bank.rows.size()+"\t"+bank.skipped+"\t"+bank.identity());
            for(int f=0;f<11;f++) {
                Reader reader=new Reader(lib,bank);
                for(int pose=0;pose<4;pose++) {
                    chart=images[f][pose];
                    for(int i=0;i<CHARS;i++) {
                        Read v=reader.read(new Glyphs.Tile(chart[i]));
                        System.out.println("C\t"+f+"\t"+pose+"\t"+i+"\t"+v.best+"\t"+v.bad+
                            "\t"+v.passes+"\t"+v.geometric+"\t"+v.top+"\t"+v.gap+"\t"+v.negative);
                    }
                    for(fault=0;fault<(pose==0?TEST.length:1);fault++)
                        for(roles=fault==0?1:3;roles<=3;roles++)
                            for(int i=0;i<8;i++) for(int a=0;a<ARMS.length;a++) {
                                Surface s=new Surface(canvas,reader,a);
                                int[] row=Lab.trial(s,SEED+31L*i,Eye.FULL,0,0,Lens.TARGET[i]);
                                System.out.println("T\t"+f+"\t"+pose+"\t"+TEST[fault]+"\t"+roles+
                                    "\t"+i+"\t"+ARMS[a]+"\t"+s.clicks+"\t"+Arrays.toString(row)+"\t"+s.foreign);
                            }
                    fault=0;roles=3;
                    if(pose==0) for(int test=0;test<CANCEL.length;test++)
                        for(int i=0;i<8;i++) for(int a=0;a<ARMS.length;a++) {
                            Surface s=new Surface(canvas,reader,a);
                            int[] row=cancel(s,test,i);
                            System.out.println("K\t"+f+"\t"+CANCEL[test]+"\t"+i+"\t"+ARMS[a]+
                                               "\t"+s.clicks+"\t"+Arrays.toString(row));
                        }
                }
            }
        });
    }
}
