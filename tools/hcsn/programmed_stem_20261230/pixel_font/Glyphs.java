package lab.hepta.eye;

import java.awt.BasicStroke;
import java.awt.Color;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.Rectangle;
import java.awt.RenderingHints;
import java.awt.font.GlyphVector;
import java.awt.geom.Path2D;
import java.awt.image.BufferedImage;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;

/** Optical adapters. Slot geometry and fixed control icons are known. */
final class Glyphs {
    static final int RAW=0,PEN=1,BANK=2,ASSIGN=3,DIRECT=4,CAL=5,EXACT=6;
    static final String[] NAMES={"RAW","PEN","BANK","BANK_ASSIGN","DIRECT","CAL","EXACT"};
    static final int BG=0xff203245, FG=0xffd9f1ff, SIZE=38, U=16,V=24;
    static final Font[] FONT={
        new Font("Dialog",0,24),new Font("Dialog",0,28),
        new Font("Serif",0,24),new Font("Serif",0,28),
        new Font("Dialog",1,26),new Font("Dialog",0,32),
        new Font("Serif",2,26),new Font("Serif",1,32),
        new Font("Monospaced",0,26),new Font("Monospaced",1,32),
        new Font("Monospaced",2,26),new Font("Monospaced",3,32)
    };
    static Graphics2D ink(BufferedImage im) {
        Graphics2D g=im.createGraphics();
        g.setColor(new Color(BG,true));g.fillRect(0,0,40,40);
        g.setColor(new Color(FG,true));
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_FRACTIONALMETRICS,RenderingHints.VALUE_FRACTIONALMETRICS_OFF);
        return g;
    }
    static BufferedImage[] chart(int index) {
        BufferedImage[] images=new BufferedImage[10];
        Font f=FONT[index];
        for(int d=0;d<10;d++) {
            if(!f.canDisplay((char)('0'+d))) throw new IllegalStateException("missing decimal glyph");
            BufferedImage im=new BufferedImage(40,40,BufferedImage.TYPE_INT_ARGB);
            Graphics2D g=ink(im);
            try {
                GlyphVector v=f.createGlyphVector(g.getFontRenderContext(),Integer.toString(d));
                Rectangle r=v.getPixelBounds(null,0,0);
                if(r.width<=0 || r.height<=0 || r.width>36 || r.height>36)
                    throw new IllegalStateException("glyph outside field");
                g.drawGlyphVector(v,(40-r.width)/2-r.x,(40-r.height)/2-r.y);
            } finally {g.dispose();}
            images[d]=im;
        }
        return images;
    }

    // Hand-set polylines in a 40 x 40 box, separate from Lens and JDK digits.
    static final int[][][] STROKES={
        {{20,5,14,7,11,13,11,26,14,33,20,35,26,33,29,26,29,13,26,7,20,5}},
        {{13,10,20,5,20,35},{12,35,28,35}},
        {{11,11,13,7,19,5,25,6,29,11,29,15,26,20,11,35,30,35}},
        {{11,8,17,5,23,5,28,9,28,15,24,19,18,19},{22,19,28,22,29,28,26,33,20,35,11,33}},
        {{25,35,25,5,10,26,31,26}},
        {{29,5,13,5,12,19,18,16,24,17,29,22,29,28,25,33,19,35,11,32}},
        {{28,7,22,5,17,6,13,10,11,18,11,26,14,32,20,35,26,33,29,27,28,21,24,17,18,17,12,21}},
        {{11,5,30,5,17,35}},
        {{20,19,14,16,12,12,14,7,20,5,26,7,28,12,26,16,20,19,13,22,11,28,14,33,20,35,26,33,29,28,27,22,20,19}},
        {{12,33,18,35,23,34,27,30,29,22,29,14,26,8,20,5,14,7,11,13,12,19,16,23,22,23,28,19}}
    };
    static Tile pen(int d,float width,double slant,boolean plainOne) {
        BufferedImage im=new BufferedImage(40,40,BufferedImage.TYPE_INT_ARGB);
        Graphics2D g=ink(im);
        try {
            g.translate(20,20);g.shear(-slant,0);g.translate(-20,-20);
            g.setStroke(new BasicStroke(width,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));
            for(int k=0;k<STROKES[d].length;k++) {
                if(d==1 && plainOne && k==1) continue;
                int[] pts=STROKES[d][k];
                Path2D.Double p=new Path2D.Double();
                p.moveTo(pts[0],pts[1]);
                for(int j=2;j<pts.length;j+=2) p.lineTo(pts[j],pts[j+1]);
                g.draw(p);
            }
        } finally {g.dispose();}
        return new Tile(im);
    }
    static final class Tile {
        final int[] pixels;
        final int hash;
        Tile(BufferedImage im) {
            pixels=im.getRGB(1,1,SIZE,SIZE,null,0,SIZE);hash=Arrays.hashCode(pixels);
        }
        Tile(int[] image,int slot) {
            int x=((slot-1)%4)*40+1,y=(1+(slot-1)/4)*40+1;
            pixels=new int[SIZE*SIZE];
            for(int j=0;j<SIZE;j++) System.arraycopy(image,(y+j)*160+x,pixels,j*SIZE,SIZE);
            hash=Arrays.hashCode(pixels);
        }
        public boolean equals(Object other) {
            return other instanceof Tile && Arrays.equals(pixels,((Tile)other).pixels);
        }
        public int hashCode() {return hash;}
        int legacy() {
            long bits=0;
            for(int i=0;i<35;i++) {
                int rgb=pixels[(7+i/5*4)*SIZE+11+i%5*4];
                bits=2*bits+((rgb&255)+(rgb>>>8&255)+(rgb>>>16&255)>382?1:0);
            }
            for(int d=0;d<12;d++) if(bits==Lens.MASK[d]) return d;
            return -1;
        }
        boolean empty() {
            for(int v:pixels) if(v!=BG) return false;
            return true;
        }
    }
    static int holes(boolean[] black) {
        int[] queue=new int[black.length];
        int n=0;
        for(int p=0;p<black.length;p++) if(!black[p]) {
            int head=0,tail=0;
            boolean edge=false;queue[tail++]=p;black[p]=true;
            while(head<tail) {
                int q=queue[head++],x=q%SIZE,y=q/SIZE;
                if(x==0 || y==0 || x==SIZE-1 || y==SIZE-1) edge=true;
                if(x>0 && !black[q-1]) {queue[tail++]=q-1;black[q-1]=true;}
                if(x<SIZE-1 && !black[q+1]) {queue[tail++]=q+1;black[q+1]=true;}
                if(y>0 && !black[q-SIZE]) {queue[tail++]=q-SIZE;black[q-SIZE]=true;}
                if(y<SIZE-1 && !black[q+SIZE]) {queue[tail++]=q+SIZE;black[q+SIZE]=true;}
            }
            if(!edge && tail>=3) n++;
        }
        return n;
    }
    static final class Shape {
        final double[] vector=new double[U*V];
        final double ratio;
        final int holes;
        Shape(Tile t) {
            double[] a=new double[SIZE*SIZE];
            boolean[] solid=new boolean[a.length];
            int left=SIZE,right=-1,top=SIZE,bottom=-1;
            for(int i=0;i<a.length;i++) {
                a[i]=Math.min(1,Math.max(0,((t.pixels[i]>>>8&255)-50)/191.0));
                solid[i]=a[i]>=0.46;
                if(a[i]>=0.18) {
                    left=Math.min(left,i%SIZE);right=Math.max(right,i%SIZE);
                    top=Math.min(top,i/SIZE);bottom=Math.max(bottom,i/SIZE);
                }
            }
            if(right<left || bottom<top) throw new IllegalArgumentException("empty shape");
            ratio=(right+1.-left)/(bottom+1.-top);
            holes=Glyphs.holes(solid);
            double mean=0,ss=0;
            for(int y=0;y<V;y++) for(int x=0;x<U;x++) {
                double q=left+(right-left)*x/(U-1.),r=top+(bottom-top)*y/(V-1.);
                int x0=(int)q,y0=(int)r,x1=Math.min(x0+1,right),y1=Math.min(y0+1,bottom);
                double fx=q-x0,fy=r-y0;
                double z=(1-fy)*((1-fx)*a[y0*SIZE+x0]+fx*a[y0*SIZE+x1])
                    +fy*((1-fx)*a[y1*SIZE+x0]+fx*a[y1*SIZE+x1]);
                vector[y*U+x]=z;mean+=z;
            }
            mean/=vector.length;
            for(int i=0;i<vector.length;i++) {
                vector[i]-=mean;ss+=vector[i]*vector[i];
            }
            double norm=StrictMath.sqrt(ss);
            if(norm==0) throw new IllegalArgumentException("degenerate shape");
            for(int i=0;i<vector.length;i++) vector[i]/=norm;
        }
    }
    static double dot(double[] a,double[] b) {
        double s=0;
        for(int i=0;i<a.length;i++) s+=a[i]*b[i];
        return s;
    }
    static double direct(Shape a,Shape b) {
        double best=-2;
        for(int dy=-1;dy<=1;dy++) for(int dx=-1;dx<=1;dx++) {
            double score=0;
            for(int y=Math.max(0,-dy);y<Math.min(V,V-dy);y++)
                for(int x=Math.max(0,-dx);x<Math.min(U,U-dx);x++)
                    score+=a.vector[y*U+x]*b.vector[(y+dy)*U+x+dx];
            best=Math.max(best,score);
        }
        return best-.22*Math.abs(a.holes-b.holes)-.08*Math.abs(StrictMath.log(a.ratio/b.ratio));
    }

    static final class Library {
        final Shape[][] pens=new Shape[10][12], dev=new Shape[10][4];
        Library() {
            for(int j=0;j<4;j++) {
                BufferedImage[] chart=chart(j);
                for(int d=0;d<10;d++) dev[d][j]=new Shape(new Tile(chart[d]));
            }
            for(int d=0;d<10;d++) {
                int k=0;
                for(float w:new float[]{3,4.5f,6}) for(double s:new double[]{0,.19})
                    for(boolean p:new boolean[]{false,true}) pens[d][k++]=new Shape(pen(d,w,s,p));
            }
        }
    }
    static final class Calibration {
        final Tile[] tiles=new Tile[10];
        final double[][] weights=new double[10][];
        Calibration(int font) {
            BufferedImage[] labelled=chart(font);
            for(int i=0;i<10;i++) {
                tiles[i]=new Tile(labelled[i]);
                weights[i]=new Shape(tiles[i]).vector.clone();
            }
        }
        void transpose() {
            Tile tmp=tiles[0];tiles[0]=tiles[1];tiles[1]=tmp;
            double[] w=weights[0];weights[0]=weights[1];weights[1]=w;
        }
        String identity() {return digest(tiles,weights);}
    }
    static MessageDigest sha() {
        try {return MessageDigest.getInstance("SHA-256");}
        catch(NoSuchAlgorithmException ex) {throw new AssertionError(ex);}
    }
    static String digest(Tile[] bank,double[][] w) {
        MessageDigest h=sha();
        for(Tile t:bank) for(int rgb:t.pixels)
            for(int k=0;k<4;k++) h.update((byte)(rgb>>>(k*8)));
        if(w!=null) for(double[] row:w) for(double v:row) {
            long bits=Double.doubleToLongBits(v);
            for(int k=0;k<8;k++) h.update((byte)(bits>>>(k*8)));
        }
        StringBuilder out=new StringBuilder();
        for(byte b:h.digest()) out.append(Integer.toHexString((b&255)|256).substring(1));
        return out.toString();
    }
    static final class Head {
        final int arm;
        final Shape[][] sources;
        final Calibration calibration;
        final Map<Tile,double[]> evidence=new HashMap<Tile,double[]>();
        final Map<Tile,Integer> assigned=new HashMap<Tile,Integer>();
        Head(int arm,Library library,int font) {
            this.arm=arm;
            sources=arm==PEN?library.pens:(arm==BANK||arm==ASSIGN||arm==DIRECT)?library.dev:null;
            calibration=(arm==CAL||arm==EXACT)?new Calibration(font):null;
        }
        void transpose() {
            if(calibration!=null) calibration.transpose();
            evidence.clear();assigned.clear();
        }
        double[] scores(Tile t) {
            double[] found=evidence.get(t);
            if(found!=null) return found;
            double[] values=new double[10];
            Arrays.fill(values,-1000);
            if(arm==RAW) {
                int y=t.legacy();
                if(y>=0 && y<10) values[y]=1;
            } else if(arm==EXACT) {
                for(int d=0;d<10;d++) if(t.equals(calibration.tiles[d])) values[d]=1;
            } else {
                Shape q=new Shape(t);
                for(int d=0;d<10;d++) {
                    if(arm==CAL) values[d]=dot(q.vector,calibration.weights[d]);
                    else for(Shape p:sources[d])
                        values[d]=Math.max(values[d],arm==DIRECT?direct(q,p):dot(q.vector,p.vector));
                }
            }
            evidence.put(t,values);
            return values;
        }
        int predict(Tile t) {
            if(t.empty()) return -1;
            double[] scores=scores(t);
            int y=-1;double best=-100;
            for(int i=0;i<10;i++) {
                if(scores[i]>best) {best=scores[i];y=i;}
                else if(scores[i]==best) y=-1;
            }
            return y;
        }
        // Full one-to-one assignment. Ordering uses only RGB bytes, never class indices.
        boolean assign(Tile[] tiles) {
            boolean valid=assigned.size()==10;
            for(Tile t:tiles) valid &= assigned.containsKey(t);
            if(valid) return true;
            assigned.clear();
            Tile[] list=tiles.clone();
            Arrays.sort(list,(a,b)->{
                for(int i=0;i<a.pixels.length;i++) {
                    int c=Integer.compare(a.pixels[i],b.pixels[i]);
                    if(c!=0) return c;
                }
                return 0;
            });
            for(int i=1;i<10;i++) if(list[i].equals(list[i-1])) return false;
            double[] opt=new double[1024];
            int[] last=new int[1024];
            boolean[] tie=new boolean[1024];
            Arrays.fill(opt,Double.NEGATIVE_INFINITY);opt[0]=0;
            for(int mask=0;mask<1023;mask++) {
                double[] w=scores(list[Integer.bitCount(mask)]);
                for(int y=0;y<10;y++) if((mask&(1<<y))==0) {
                    int next=mask|(1<<y);
                    double v=opt[mask]+w[y];
                    if(v>opt[next]) {opt[next]=v;last[next]=y;tie[next]=tie[mask];}
                    else if(v==opt[next]) tie[next]=true;
                }
            }
            if(tie[1023]) return false;
            int state=1023;
            for(int i=9;i>=0;i--) {
                int y=last[state];
                assigned.put(list[i],y);
                state^=1<<y;
            }
            return true;
        }
        void convert(int[] image,int roles) {
            if(arm==RAW) return;
            if((roles&2)!=0) for(int j=1;j<=4;j++) {
                Tile t=new Tile(image,j);
                if(!t.empty()) substitute(image,j,predict(t));
            }
            if((roles&1)==0) return;
            Tile[] digits=new Tile[10];
            int[] positions=new int[10];
            int count=0;
            for(int j=5;j<=16;j++) {
                Tile t=new Tile(image,j);
                if(t.empty() || t.legacy()>=10) continue;
                if(count==10) {substitute(image,j,-1);return;}
                digits[count]=t;positions[count++]=j;
            }
            boolean useAssign=arm==DIRECT||arm==ASSIGN;
            if(count!=10 || (useAssign && !assign(digits))) {substitute(image,5,-1);return;}
            for(int i=0;i<count;i++) {
                int y=useAssign?assigned.get(digits[i]):predict(digits[i]);
                substitute(image,positions[i],y);
            }
        }
        private static void substitute(int[] image,int slot,int digit) {
            int x=(slot-1)%4*40,y=(1+(slot-1)/4)*40;
            for(int r=1;r<39;r++) Arrays.fill(image,(y+r)*160+x+1,(y+r)*160+x+39,BG);
            if(digit<0) return;
            long bits=Lens.MASK[digit];
            for(int i=0;i<35;i++) if((bits&(1L<<(34-i)))!=0) {
                int p=(y+6+i/5*4)*160+x+10+i%5*4;
                for(int j=0;j<4;j++) Arrays.fill(image,p+160*j,p+160*j+4,FG);
            }
        }
    }
}
