package lab.hepta.eye;

import java.util.Arrays;
import java.util.HashMap;

/** Pure integer controller. It can see RGB frames and a desired HHMM only. */
final class Eye {
    static final int FULL=0, NO_EDIT=1, DIRECT=2, LAST=3, MAJORITY=4, ATTENTION=5, SCRIPT=6;
    static final int DONE=-2, STOP=-1;
    final int arm;
    final String target;
    private final int[][] weights=new int[10][35];
    private final HashMap<Long,Integer> dictionary=new HashMap<Long,Integer>();
    private final int[] script=new int[6];
    private int phase, count, length;
    private long pending;
    int edits, seen;
    private final long[] symbols=new long[17];

    Eye(int arm,String target) {
        this.arm=arm;
        this.target=target;
        if (target.length()!=4 || arm<0 || arm>6) throw new IllegalArgumentException();
    }
    static int sign(long w,int k) {return (int)(w>>>k&1)*2-1;}
    static int dot(long x,long y) {
        int s=0;
        for (int k=0;k<35;k++) s+=sign(x,k)*sign(y,k);
        return s;
    }
    private int base(long x) {
        if (x==0) return -1;
        for (int j=0;j<12;j++) {
            if (arm==DIRECT ? x==Lens.MASK[j] : dot(x,Lens.MASK[j])==35) return j;
        }
        return -2;
    }
    private int label(long x) {
        int z=base(x);
        if (z!=-2) return z;
        if (arm==DIRECT) {
            Integer y=dictionary.get(x);
            return y==null?-2:y;
        }
        for (int j=0;j<10;j++) {
            int s=0;
            for (int k=0;k<35;k++) s+=weights[j][k]*sign(x,k);
            if (s==35) return j;
        }
        return -2;
    }
    private boolean write(long x,int y) {
        if (arm==NO_EDIT || arm==SCRIPT || x<=0 || label(x)!=-2 || y<0 || y>9) return false;
        if (arm==DIRECT) {
            if (dictionary.containsValue(y)) return false;
            dictionary.put(x,y);
        } else {
            if (weights[y][0]!=0) return false;
            for (int k=0;k<35;k++) weights[y][k]=sign(x,k);
        }
        edits++;
        return label(x)==y;
    }
    boolean reverse() {
        dictionary.clear();
        for (int[] w:weights) Arrays.fill(w,0);
        for (int[] w:weights) for (int a:w) if (a!=0) return false;
        return dictionary.isEmpty();
    }
    long state() {
        long h=1;
        for(int[] row:weights) for(int x:row) h=31*h+x;
        return 31*h+dictionary.hashCode();
    }
    static int bit(int arm,int m) {
        if (arm==LAST) return m&1;
        if (arm==MAJORITY || arm==DIRECT) return Integer.bitCount(m)>=2?1:0;
        if (arm==ATTENTION) {
            // One attention head with constant zero Q and K, scalar binary values.
            double a=0,b=0;
            for (int i=0;i<3;i++) {
                double w=Math.exp(0.0);
                a+=w*((m>>>i)&1);
                b+=w;
            }
            return a/b>=.5?1:0;
        }
        return 2*Lens.FLOW[m]>=Lens.FULL?1:0;
    }
    private void observe(int[][] pixels) {
        if(pixels.length!=3) throw new IllegalArgumentException();
        for(int[] z:pixels) if(z.length!=32000) throw new IllegalArgumentException();
        for(int i=0;i<17;i++) {
            int x0=i==0?40:((i-1)%4)*40;
            int y0=i==0?0:(1+(i-1)/4)*40;
            long code=0;
            for(int row=0;row<7;row++) for(int col=0;col<5;col++) {
                int p=(y0+8+row*4)*160+x0+12+col*4;
                int m=0;
                for(int[] image:pixels) {
                    int v=image[p];
                    int intensity=(v&255)+((v>>>8)&255)+((v>>>16)&255);
                    m=2*m+(intensity>382?1:0);
                }
                code=2*code+bit(arm,m);
            }
            symbols[i]=code;
        }
        seen++;
    }
    int step(int[][] pixels) {
        observe(pixels);
        if (arm==SCRIPT && count>0 && count<6) return script[count++];
        int flag=base(symbols[0]);
        if (flag!=-1 && flag!=11) return STOP;
        StringBuilder draft=new StringBuilder();
        for (int j=1;j<=4;j++) {
            int z=base(symbols[j]);
            if (z==-1) continue;
            if (z<0 || z>=10 || draft.length()!=j-1) return STOP;
            draft.append((char)('0'+z));
        }
        boolean saved=flag==11;
        int[] keys=new int[12];
        Arrays.fill(keys,-1);
        int unknown=-1;
        for(int i=0;i<12;i++) {
            long sym=symbols[i+5];
            if (sym==0) return STOP;
            for(int j=0;j<i;j++) if (symbols[j+5]==sym) return STOP;
            int v=label(sym);
            if (v<0) { if (unknown<0) unknown=i; }
            else {
                if (keys[v]!=-1) return STOP;
                keys[v]=i;
            }
        }
        if (keys[10]<0 || keys[11]<0) return STOP;
        String shown=draft.toString();
        if (arm==SCRIPT) {
            if (count==6) return shown.isEmpty() && !saved ? DONE:STOP;
            for(int j=0;j<4;j++) {
                script[j]=keys[target.charAt(j)-'0'];
                if (script[j]<0) return STOP;
            }
            script[4]=keys[11]; script[5]=keys[10];
            return script[count++];
        }
        if (phase==4) return !saved && shown.isEmpty()?DONE:STOP;
        if (phase==3) {
            if (!saved || !target.equals(shown)) return STOP;
            phase=4;
            return keys[10];
        }
        if (saved) return STOP;
        if (phase==1) {
            if (shown.length()!=1 || !write(pending,shown.charAt(0)-'0')) return STOP;
            pending=0; phase=0;
            return keys[10];
        }
        if (phase==0) {
            if (!shown.isEmpty()) return STOP;
            if (unknown>=0) {
                if (arm==NO_EDIT) return STOP;
                phase=1;
                pending=symbols[unknown+5];
                return unknown;
            }
            phase=2;
        }
        if (unknown>=0 || shown.length()!=length || !target.startsWith(shown)) return STOP;
        if (length==4) {
            phase=3;
            return keys[11];
        }
        return keys[target.charAt(length++)-'0'];
    }
}
