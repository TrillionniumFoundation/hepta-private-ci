package lab.hepta.eye;

import java.util.Arrays;
import java.util.HashMap;

/** One closed lab session. Accepts three 160 x 200 RGB planes and the HHMM goal. */
final class Robust {
    static final int WEIGHT=0, DICT=1, NO_EDIT=2;
    static final int DONE=-2, STOP=-1, IGNORED=-3, LIMIT=20;
    private static final int INIT=0, APPENDED=1, EMPTY=2, REPAIR=3, READY=4,
            ENTER=5, BEFORE=6, AFTER=7, AGAIN=8, FINAL=9, DRAIN=10;
    private final int arm;
    private final byte[][] weights;
    private final HashMap<Long,Integer> table;
    private final long[] board=new long[12], tested=new long[10];
    private final int[] observed=new int[10];
    private int phase, count, length, duplicate, missing, a, b;
    private boolean closed;
    private String target;
    private Ticket live;
    int taps,seen,edits,readbacks,probes,corrections,refreshes,weightActions,dictActions;

    Robust(int arm,String goal) {
        if(arm<0 || arm>NO_EDIT || goal==null || goal.length()!=4) throw new IllegalArgumentException();
        for(int i=0;i<4;i++) if(goal.charAt(i)<'0' || goal.charAt(i)>'9')
            throw new IllegalArgumentException();
        if(Integer.parseInt(goal.substring(0,2))>23 || Integer.parseInt(goal.substring(2))>59)
            throw new IllegalArgumentException();
        this.arm=arm;
        target=goal;
        weights=arm==DICT?null:new byte[10][35];
        table=arm==DICT?new HashMap<Long,Integer>():null;
    }

    static final class Ticket { private Ticket() {} }
    synchronized Ticket request() {
        if(closed) return null;
        live=new Ticket();
        return live;
    }
    synchronized int deliver(Ticket t,int[][] frames) {
        if(closed || t==null || live!=t) return IGNORED;
        live=null;
        seen++;
        int k=decide(frames);
        if(k>=12 || (k>=0 && taps>=LIMIT)) k=STOP;
        if(k<0) retire();
        else taps++;
        return k;
    }
    synchronized int step(int[][] frames) {return deliver(request(),frames);}
    synchronized boolean terminal() {return closed;}
    synchronized void cancel() {retire();}
    synchronized boolean reverse() {retire();return scrubbed();}
    private void forgetEvidence() {
        count=duplicate=missing=a=b=0;
        Arrays.fill(tested,0L);
        Arrays.fill(observed,0);
    }
    private void retire() {
        closed=true; live=null; target=null; phase=-1; length=0;
        forgetEvidence();
        Arrays.fill(board,0L);
        if(table!=null) table.clear();
        if(weights!=null) for(byte[] w:weights) Arrays.fill(w,(byte)0);
    }
    synchronized boolean scrubbed() {
        if(!closed || live!=null || target!=null || phase!=-1 || length!=0 ||
           count!=0 || duplicate!=0 || missing!=0 || a!=0 || b!=0) return false;
        for(long x:board) if(x!=0L) return false;
        for(long x:tested) if(x!=0L) return false;
        for(int x:observed) if(x!=0) return false;
        if(weights!=null) for(byte[] w:weights) for(byte x:w) if(x!=0) return false;
        return table==null || table.isEmpty();
    }
    synchronized long state() {
        if(table!=null) return table.hashCode();
        long h=1;
        for(byte[] w:weights) for(byte x:w) h=31*h+x;
        return h;
    }

    private long read(int[][] frames,int slot) {
        int x=slot==0?40:40*((slot-1)%4);
        int y=slot==0?0:40*(1+(slot-1)/4);
        long value=0;
        for(int j=0;j<35;j++) {
            int p=160*(y+8+4*(j/5))+x+12+4*(j%5);
            int h=0;
            for(int[] frame:frames) {
                int v=frame[p];
                h=2*h+(((v&255)+(v>>>8&255)+(v>>>16&255)>382)?1:0);
            }
            boolean light=arm==DICT ? Integer.bitCount(h)>=2 : 2*Lens.FLOW[h]>=Lens.FULL;
            value=(value<<1)+(light?1:0);
        }
        return value;
    }
    private static int sign(long x,int j) {return 2*(int)(x>>>j&1L)-1;}
    private static int base(long x) {
        if(x==0) return -1;
        for(int i=0;i<12;i++) if(Lens.MASK[i]==x) return i;
        return -2;
    }
    private boolean matches(int digit,long x) {
        if(table!=null) {
            Integer value=table.get(x);
            return value!=null && value.intValue()==digit;
        }
        int score=0;
        for(int j=0;j<35;j++) score+=weights[digit][j]*sign(x,j);
        return score==35;
    }
    private boolean commit() {
        if(arm==NO_EDIT) return false;
        int used=0;
        for(int i=0;i<10;i++) {
            int y=observed[i];
            if(y<0 || y>9 || (used&(1<<y))!=0 || base(tested[i])!=-2) return false;
            used|=1<<y;
        }
        for(int i=0;i<10;i++) {
            long x=tested[i];
            int y=observed[i];
            if(table!=null) table.put(x,y);
            else for(int j=0;j<35;j++) weights[y][j]=(byte)sign(x,j);
            edits++;
            for(int k=0;k<10;k++) if(matches(y,tested[k])!=(i==k)) return false;
            readbacks++;
        }
        forgetEvidence();
        return true;
    }
    private int locate(long[] keys,long symbol) {
        for(int i=0;i<12;i++) if(keys[i]==symbol) return i;
        return STOP;
    }
    private int fire(long[] keys,int y,boolean known) {
        if(known) return locate(keys,Lens.MASK[y]);
        int k=STOP;
        for(int i=0;i<12;i++) if(matches(y,keys[i])) {
            if(k>=0) return STOP;
            k=i;
        }
        if(k>=0) {
            if(table==null) weightActions++;
            else dictActions++;
        }
        return k;
    }
    private int probe(long[] keys) {
        outer: for(int k=0;k<12;k++) if(base(keys[k])==-2) {
            for(int i=0;i<count;i++) if(keys[k]==tested[i]) continue outer;
            tested[count]=keys[k];
            probes++; phase=APPENDED;
            return k;
        }
        return STOP;
    }
    private int finish(long[] keys) {
        phase=commit()?READY:DRAIN;
        return locate(keys,Lens.MASK[10]);
    }
    private int resolve(long[] keys) {
        int[] freq=new int[10];
        for(int y:observed) freq[y]++;
        duplicate=missing=-1;
        for(int y=0;y<10;y++) {
            if(freq[y]==1) continue;
            if(freq[y]==2 && duplicate<0) duplicate=y;
            else if(freq[y]==0 && missing<0) missing=y;
            else return STOP;
        }
        if(duplicate<0 && missing<0) return finish(keys);
        if(duplicate<0 || missing<0) return STOP;
        a=b=-1;
        for(int i=0;i<10;i++) if(observed[i]==duplicate) {
            if(a<0) a=i;
            else b=i;
        }
        if(a<0 || b<0) return STOP;
        phase=REPAIR;
        probes++;
        return locate(keys,tested[a]);
    }
    private int refresh(long[] keys,boolean known,boolean saved) {
        if(corrections+refreshes!=0) return STOP;
        refreshes++;
        phase=saved?AGAIN:BEFORE;
        // A full or already saved panel cannot append a digit.
        return fire(keys,target.charAt(0)-'0',known);
    }
    private int decide(int[][] frames) {
        if(frames==null || frames.length!=3) return STOP;
        for(int[] f:frames) if(f==null || f.length!=32000) return STOP;
        int flag=base(read(frames,0));
        if(flag!=-1 && flag!=11) return STOP;
        boolean saved=flag==11;
        int[] draft=new int[4];
        int n=0;
        for(int j=0;j<4;j++) {
            int y=base(read(frames,j+1));
            if(y==-1) continue;
            if(n!=j || y<0 || y>9) return STOP;
            draft[n++]=y;
        }
        long[] keys=new long[12];
        int digits=0;
        for(int k=0;k<12;k++) {
            keys[k]=read(frames,k+5);
            int v=base(keys[k]);
            if(v==-1) return STOP;
            if(v>=0 && v<10) digits++;
        }
        int clear=locate(keys,Lens.MASK[10]),save=locate(keys,Lens.MASK[11]);
        if(clear<0 || save<0 || (digits!=0 && digits!=10)) return STOP;
        boolean known=digits==10;
        long[] sorted=keys.clone();
        Arrays.sort(sorted);
        for(int i=1;i<12;i++) if(sorted[i-1]==sorted[i]) return STOP;
        if(phase==INIT) System.arraycopy(sorted,0,board,0,12);
        else if(!Arrays.equals(sorted,board)) return STOP;
        boolean equal=n==4;
        for(int i=0;i<n;i++) equal&=draft[i]==target.charAt(i)-'0';
        if(phase==FINAL) return n==0 && !saved?DONE:STOP;
        if(phase==DRAIN) return STOP;
        if(phase==AFTER || phase==AGAIN) {
            if(!saved || n!=4) return STOP;
            if(!equal) return refresh(keys,known,true);
            phase=FINAL;
            return clear;
        }
        if(saved) return STOP;
        if(phase==INIT || phase==EMPTY || phase==READY) {
            if(n!=0) return STOP;
            if(!known && phase!=READY) return probe(keys);
            phase=ENTER; length=0;
        }
        if(phase==APPENDED) {
            if(n!=count%4+1 || count>=10) return STOP;
            // Earlier columns are not new evidence.
            observed[count++]=draft[n-1];
            if(count==10) return resolve(keys);
            if(n==4) {phase=EMPTY;return clear;}
            return probe(keys);
        }
        if(phase==REPAIR) {
            if(n!=3 || (draft[2]!=duplicate && draft[2]!=missing)) return STOP;
            observed[draft[2]==missing?a:b]=missing;
            corrections++;
            return finish(keys);
        }
        if((phase!=ENTER && phase!=BEFORE) || n!=length) return STOP;
        if(n<4) return fire(keys,target.charAt(length++)-'0',known);
        if(!equal) return refresh(keys,known,false);
        phase=AFTER;
        return save;
    }
}
