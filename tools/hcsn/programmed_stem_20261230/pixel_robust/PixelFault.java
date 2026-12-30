package lab.hepta.eye;

import java.util.Arrays;

/** Lab-only overlay. Holds no reference to a controller. Works with any detached Lab.Surface. */
final class PixelFault implements Lab.Surface {
    static final int CLEAN=0, SINGLE=1, FIRST4=2, PERMANENT=3, HIDE_FLAG=4;
    private final Lab.Surface surface;
    private final int mode, step, column, replacement;
    final StringBuilder actions=new StringBuilder();
    final String[] truth=new String[33], shown=new String[33];
    int changes;
    PixelFault(Lab.Surface canvas,int mode,int step,int column,int replacement) {
        this.surface=canvas;
        this.mode=mode;this.step=step;this.column=column;this.replacement=replacement;
    }
    public void show(Lab lab) {surface.show(lab);}
    public void press(int x,int y) {
        surface.press(x,y);
        actions.append((char)('a'+(y-80)/40*4+x/40));
    }
    private static long code(int[] image,int x,int y) {
        long mask=0;
        for(int i=0;i<35;i++) {
            int p=(y+8+i/5*4)*160+x+12+i%5*4;
            mask=2*mask+((image[p]&255)>128?1:0);
        }
        return mask;
    }
    private static int digit(int[] image,int slot) {
        long glyph=code(image,slot*40,40);
        if(glyph==0) return -1;
        for(int i=0;i<10;i++) if(glyph==Lens.MASK[i]) return i;
        throw new IllegalStateException("non-digit echo");
    }
    private static void draw(int[] image,int x,int y,long mask) {
        for(int i=0;i<35;i++) {
            int rgb=(mask&(1L<<(34-i)))==0?0xff203245:0xffd9f1ff;
            int p=(y+6+i/5*4)*160+x+10+i%5*4;
            for(int h=0;h<4;h++) Arrays.fill(image,p+160*h,p+160*h+4,rgb);
        }
    }
    private static String text(int[] image) {
        StringBuilder out=new StringBuilder(5);
        out.append(code(image,40,0)==Lens.MASK[11]?'*':'-');
        for(int j=0;j<4;j++) {
            int y=digit(image,j);
            if(y>=0) out.append((char)('0'+y));
        }
        return out.toString();
    }
    public void capture(int[] out) {
        surface.capture(out);
        int n=actions.length();
        truth[n]=text(out);
        if(mode==SINGLE && n==step) {
            int y=digit(out,column);
            Lab.need(y>=0 && replacement>=0 && replacement<10 && replacement!=y && changes==0);
            draw(out,40*column,40,Lens.MASK[replacement]);
            changes++;
        }
        if(mode==PERMANENT || (mode==FIRST4 && n>=1 && n<=4)) {
            for(int j=0;j<4;j++) {
                int y=digit(out,j);
                if(y==0 || y==1) {
                    draw(out,40*j,40,Lens.MASK[1-y]);
                    changes++;
                }
            }
        }
        if(mode==HIDE_FLAG && code(out,40,0)==Lens.MASK[11]) {
            draw(out,40,0,0L);
            changes++;
        }
        shown[n]=text(out);
        if(mode==SINGLE && n==step)
            Lab.need(shown[n].charAt(1+column)=='0'+replacement);
    }
}
