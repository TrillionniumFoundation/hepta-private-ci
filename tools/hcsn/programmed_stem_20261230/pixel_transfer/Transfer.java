package lab.hepta.eye;

import java.awt.Graphics;
import java.awt.image.BufferedImage;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import javax.swing.SwingUtilities;

/** Memory-only FreeType to Swing bridge. Classes below distinguish renderer and observer. */
public final class Transfer {
    static final int RAW=0,PEN=1,GATE=2,ASSIGN=3,OLD_DICT=4,BASE_DICT=5,BASE_NORM=6;
    static final String[] ARMS={"RAW","PEN","GATE","ASSIGN","OLD_DICT","BASE_DICT","BASE_NORM"};
    static final String[] FAULTS={"normal","blank0","X0","slash1","swap"};
    static final int N=21;
    static BufferedImage[] scene;
    static int flags,fault;
    static int alternate(int d) {
        if(fault==1 && d==0) return 20;
        if(fault==2 && d==0) return 17;
        if(fault==3 && d==1) return 12;
        if(fault==4 && d<2) return 1-d;
        return d;
    }
    static void display(Graphics g,long instruction,int x,int y,boolean key) {
        if((flags&(key?1:2))!=0) for(int d=0;d<10;d++) if(instruction==Lens.MASK[d]) {
            g.drawImage(scene[alternate(d)],x,y,null);
            return;
        }
        Desktop.display(g,instruction,x,y);
    }
    static BufferedImage[][][] load() throws IOException {
        DataInputStream in=new DataInputStream(new BufferedInputStream(System.in));
        Lab.need(in.readLong()==0x474c595048533031L);
        BufferedImage[][][] out=new BufferedImage[10][4][N];
        for(int f=0;f<10;f++) for(int p=0;p<4;p++) for(int i=0;i<N;i++) {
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
    static int winner(double[] scores) {
        int result=-1;
        double best=Double.NEGATIVE_INFINITY;
        for(int d=0;d<10;d++) {
            if(scores[d]>best) {result=d;best=scores[d];}
            else if(scores[d]==best) result=-1;
        }
        return result;
    }
    static final class Values {
        final int[] y=new int[7];
        int euclidean=-1;
        boolean valid;
        double top=-2,gap=0;
        Values() {Arrays.fill(y,-1);}
    }
    static final class Reader {
        final Glyphs.Head pen;
        final Glyphs.Library bank;
        final Map<Glyphs.Tile,Integer> oldTable=new HashMap<Glyphs.Tile,Integer>();
        final Map<Glyphs.Tile,Integer> baseTable=new HashMap<Glyphs.Tile,Integer>();
        final Glyphs.Shape[] anchors=new Glyphs.Shape[10];
        final Map<Glyphs.Tile,Values> cache=new HashMap<Glyphs.Tile,Values>();
        Reader(Glyphs.Library source,BufferedImage[] base,boolean oldEnabled) {
            bank=source;
            pen=new Glyphs.Head(Glyphs.PEN,bank,-1);
            if(oldEnabled) for(int i=0;i<4;i++) {
                BufferedImage[] old=Glyphs.chart(i);
                for(int d=0;d<10;d++) oldTable.put(new Glyphs.Tile(old[d]),d);
            }
            if(base==null) return;
            for(int d=0;d<10;d++) {
                Glyphs.Tile tile=new Glyphs.Tile(base[d]);
                baseTable.put(tile,d);
                anchors[d]=new Glyphs.Shape(tile);
            }
            Lab.need(baseTable.size()==10);
        }
        Values read(Glyphs.Tile tile) {
            Values known=cache.get(tile);
            if(known!=null) return known;
            Values v=new Values();
            cache.put(tile,v);
            if(tile.empty()) return v;
            int legacy=tile.legacy();
            if(legacy>=0 && legacy<10) v.y[RAW]=legacy;
            Glyphs.Shape q;
            try {q=new Glyphs.Shape(tile);}
            catch(IllegalArgumentException degenerate) {return v;}
            v.valid=true;
            double[] scores=pen.scores(tile);
            v.y[PEN]=v.y[ASSIGN]=pen.predict(tile);
            int d=v.y[PEN];
            if(d>=0) {
                double second=-2;
                for(int j=0;j<10;j++) if(j!=d) second=Math.max(second,scores[j]);
                v.top=scores[d];v.gap=scores[d]-second;
                if(v.top>=.52 && v.gap>=.07) v.y[GATE]=d;
            }
            if(oldTable.containsKey(tile)) v.y[OLD_DICT]=oldTable.get(tile);
            if(baseTable.containsKey(tile)) v.y[BASE_DICT]=baseTable.get(tile);
            double[] cal=new double[10],distances=new double[10];
            for(int y=0;y<10;y++) {
                if(anchors[y]!=null) cal[y]=Glyphs.dot(q.vector,anchors[y].vector);
                double min=Double.POSITIVE_INFINITY;
                for(Glyphs.Shape proto:bank.pens[y]) {
                    double distance=0;
                    for(int i=0;i<q.vector.length;i++) {
                        double z=q.vector[i]-proto.vector[i];
                        distance+=z*z;
                    }
                    min=Math.min(min,distance);
                }
                distances[y]=-min;
            }
            if(anchors[0]!=null) v.y[BASE_NORM]=winner(cal);
            v.euclidean=winner(distances);
            return v;
        }
        static void patch(int[] image,int slot,int digit) {
            int x=(slot-1)%4*40,y=(1+(slot-1)/4)*40;
            for(int r=1;r<39;r++) Arrays.fill(image,(y+r)*160+x+1,(y+r)*160+x+39,Glyphs.BG);
            if(digit<0) return;
            for(int i=0;i<35;i++) if((Lens.MASK[digit]&(1L<<(34-i)))!=0) {
                int p=(y+6+i/5*4)*160+x+10+i%5*4;
                for(int k=0;k<4;k++) Arrays.fill(image,p+k*160,p+k*160+4,Glyphs.FG);
            }
        }
        void convert(int[] image,int roles,int arm) {
            if(arm==RAW) return;
            if((roles&2)!=0) for(int j=1;j<=4;j++) {
                Glyphs.Tile t=new Glyphs.Tile(image,j);
                if(!t.empty()) {
                    int y=read(t).y[arm];
                    if(y<0) {patch(image,5,-1);return;}
                    patch(image,j,y);
                }
            }
            if((roles&1)==0) return;
            Glyphs.Tile[] tiles=new Glyphs.Tile[10];
            int[] at=new int[10];int n=0;
            HashSet<Glyphs.Tile> unique=new HashSet<Glyphs.Tile>();
            for(int j=5;j<=16;j++) {
                Glyphs.Tile t=new Glyphs.Tile(image,j);
                if(t.legacy()>=10) continue;
                if(t.empty() || n==10 || !unique.add(t) || !read(t).valid) {
                    patch(image,5,-1);return;
                }
                at[n]=j;tiles[n++]=t;
            }
            if(n!=10 || (arm==ASSIGN && !pen.assign(tiles))) {patch(image,5,-1);return;}
            for(int i=0;i<10;i++) {
                int y=arm==ASSIGN?pen.assigned.get(tiles[i]):read(tiles[i]).y[arm];
                if(y<0) {patch(image,5,-1);return;}
                patch(image,at[i],y);
            }
        }
    }

    static final class Surface implements Lab.Surface {
        final Desktop canvas;
        final Reader reader;
        final int arm;
        Lab app;
        int foreign;
        final StringBuilder clicks=new StringBuilder();
        Surface(Desktop canvas,Reader reader,int a) {
            this.canvas=canvas;this.reader=reader;arm=a;
        }
        public void show(Lab lab) {app=lab;canvas.show(lab);}
        public void press(int x,int y) {
            int key=(y-80)/40*4+x/40;
            // Independent environment counter only. No label or feedback to the reader.
            long glyph=app.glyph(5+key);
            for(int i=0;i<10;i++) if(glyph==Lens.MASK[i] && alternate(i)>=10) foreign++;
            canvas.press(x,y);
            clicks.append((char)('a'+key));
        }
        public void capture(int[] image) {
            canvas.capture(image);
            reader.convert(image,flags,arm);
        }
    }
    static void singles(int f,int p,Reader reader) {
        Glyphs.Tile[] digits=new Glyphs.Tile[10];
        for(int i=0;i<N;i++) {
            Glyphs.Tile tile=new Glyphs.Tile(scene[i]);
            if(i<10) digits[i]=tile;
            Values v=reader.read(tile);
            System.out.println("C\t"+f+"\t"+p+"\t"+i+"\t"+Arrays.toString(v.y)+
                "\t"+v.euclidean+"\t"+v.top+"\t"+v.gap+"\t"+(v.valid?1:0)+
                "\t"+Glyphs.digest(new Glyphs.Tile[]{tile},null));
        }
        int[] assigned=new int[10];Arrays.fill(assigned,-1);
        for(Glyphs.Tile t:digits) if(!reader.read(t).valid)
            throw new IllegalStateException("missing decimal");
        if(reader.pen.assign(digits))
            for(int d=0;d<10;d++) assigned[d]=reader.pen.assigned.get(digits[d]);
        System.out.println("A\t"+f+"\t"+p+"\t"+Arrays.toString(assigned));
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==1 && "true".equals(System.getProperty("java.awt.headless")));
        long seed=Long.parseLong(args[0]);
        BufferedImage[][][] images=load();
        SwingUtilities.invokeAndWait(()->{
            Desktop canvas=Desktop.fontCanvas();
            Lab.need(!canvas.isDisplayable() && canvas.getParent()==null);
            Glyphs.Library book=new Glyphs.Library();
            for(int f=0;f<10;f++) {
                Reader classify=new Reader(book,images[f][0],true);
                Reader[] heads=new Reader[ARMS.length];
                for(int a=0;a<ARMS.length;a++)
                    heads[a]=new Reader(book,a>=BASE_DICT?images[f][0]:null,a==OLD_DICT);
                for(int p=0;p<4;p++) {
                    scene=images[f][p];
                    singles(f,p,classify);
                    for(fault=0;fault<(p==0?FAULTS.length:1);fault++) {
                        for(flags=fault==0?1:3;flags<=3;flags++)
                            for(int i=0;i<8;i++) for(int a=0;a<ARMS.length;a++) {
                                Surface s=new Surface(canvas,heads[a],a);
                                int[] v=Lab.trial(s,seed+31L*i,Eye.FULL,0,0,Lens.TARGET[i]);
                                Lab.need(s.clicks.length()==v[3]);
                                System.out.println("T\t"+f+"\t"+p+"\t"+FAULTS[fault]+"\t"+
                                    flags+"\t"+i+"\t"+ARMS[a]+"\t"+s.clicks+"\t"+
                                    Arrays.toString(v)+"\t"+s.foreign);
                            }
                    }
                }
            }
        });
    }
}
