package lab.hepta.eye;

import java.util.Arrays;
import java.util.HashMap;

/** One task per instance. Only pixels and the goal enter the decision path. */
final class Sparse {
    static final int FIXED=0, FIXED_DICT=1, EARLY=2, EARLY_DICT=3, TEN=4, SINGLE=5;
    static final int DONE=-2, STOP=-1, IGNORED=-3;
    private static final int PROBE=0, ECHO=1, CLEARED=2, ENTER=3, VERIFY=4, FINAL=5;
    private final boolean direct,early,complete;
    private final int batch,limit;
    private final byte[][] w;
    private final HashMap<Long,Integer> dictionary;
    private final long[] board=new long[12];
    private String goal, prefix="";
    private int phase,length;
    private long pending;
    private boolean closed;
    private Ticket live;
    int seen,edits,readbacks,completions,probes,taps;

    Sparse(int arm,String target) {
        if(arm<FIXED || arm>SINGLE || target==null || target.length()!=4)
            throw new IllegalArgumentException();
        for(int i=0;i<4;i++) if(target.charAt(i)<'0'||target.charAt(i)>'9')
            throw new IllegalArgumentException();
        if(Integer.parseInt(target.substring(0,2))>=24 ||
            Integer.parseInt(target.substring(2))>=60) throw new IllegalArgumentException();
        direct=arm==FIXED_DICT || arm==EARLY_DICT;
        early=arm==EARLY || arm==EARLY_DICT;
        complete=arm<=EARLY_DICT;
        batch=arm==SINGLE?1:4;
        limit=complete?18:arm==SINGLE?26:19;
        w=direct?null:new byte[10][35];
        dictionary=direct?new HashMap<Long,Integer>():null;
        goal=target;
    }

    // Opaque, single-use observation identity. Delivery and cancellation serialize.
    static final class Ticket { private Ticket() {} }
    synchronized Ticket request() {
        if(closed) return null;
        live=new Ticket();
        return live;
    }
    synchronized int deliver(Ticket t,int[][] frames) {
        if(closed || t==null || live!=t) return IGNORED;
        live=null; seen++;
        int next=decide(frames);
        if(next>=0 && (next>=12 || taps>=limit)) next=STOP;
        if(next<0) retire();
        else taps++;
        return next;
    }
    synchronized int step(int[][] frames) {return deliver(request(),frames);}
    synchronized void cancel() {retire();}
    synchronized boolean terminal() {return closed;}
    synchronized boolean reverse() {retire();return scrubbed();}
    private void retire() {
        closed=true; live=null; pending=0; goal=null; prefix=null; phase=-1; length=0;
        Arrays.fill(board,0L);
        if(direct) dictionary.clear();
        else for(byte[] row:w) Arrays.fill(row,(byte)0);
    }
    synchronized boolean scrubbed() {
        if(!closed || live!=null || pending!=0 || goal!=null || prefix!=null ||
           phase!=-1 || length!=0) return false;
        for(long x:board) if(x!=0) return false;
        if(direct) return dictionary.isEmpty();
        for(byte[] row:w) for(byte x:row) if(x!=0) return false;
        return true;
    }
    synchronized long state() {
        if(direct) return dictionary.hashCode();
        long h=1;
        for(byte[] row:w) for(byte x:row) h=31*h+x;
        return h;
    }

    private static int sign(long x,int j) {return 2*(int)(x>>>j&1L)-1;}
    private int base(long x) {
        if(x==0) return -1;
        for(int y=0;y<12;y++) {
            if(direct) {if(x==Lens.MASK[y]) return y;}
            else {
                int sum=0;
                for(int j=0;j<35;j++) sum+=sign(x,j)*sign(Lens.MASK[y],j);
                if(sum==35) return y;
            }
        }
        return -2;
    }
    private int label(long x) {
        int y=base(x);
        if(y!=-2) return y;
        if(direct) {
            Integer d=dictionary.get(x);
            return d==null?-2:d.intValue();
        }
        for(int i=0;i<10;i++) if(w[i][0]!=0) {
            int score=0;
            for(int j=0;j<35;j++) score+=w[i][j]*sign(x,j);
            if(score==35) return i;
        }
        return -2;
    }
    private boolean write(long x,int y,boolean inferred) {
        if(x<=0 || y<0 || y>=10 || label(x)!=-2) return false;
        if(direct) {
            if(dictionary.containsValue(y)) return false;
            dictionary.put(x,y);
        } else {
            if(w[y][0]!=0) return false;
            for(int j=0;j<35;j++) w[y][j]=(byte)sign(x,j);
        }
        edits++;
        if(inferred) completions++;
        if(label(x)!=y) return false;
        readbacks++;
        return true;
    }
    private long read(int[][] frames,int slot) {
        int x=slot==0?40:((slot-1)%4)*40, y=slot==0?0:(1+(slot-1)/4)*40;
        long code=0;
        for(int i=0;i<35;i++) {
            int p=(y+8+i/5*4)*160+x+12+i%5*4;
            int history=0;
            for(int[] f:frames) {
                int v=f[p];
                history=2*history+(((v&255)+(v>>>8&255)+(v>>>16&255)>382)?1:0);
            }
            int bit=direct ? (Integer.bitCount(history)>=2?1:0)
                : (2*Lens.FLOW[history]>=Lens.FULL?1:0);
            code=(code<<1)|bit;
        }
        return code;
    }
    private boolean ready(int[] at) {
        for(int j=0;j<4;j++) if(at[goal.charAt(j)-'0']<0) return false;
        return true;
    }
    private int decide(int[][] frames) {
        if(frames==null || frames.length!=3) return STOP;
        for(int[] f:frames) if(f==null || f.length!=32000) return STOP;
        int icon=base(read(frames,0));
        if(icon!=-1 && icon!=11) return STOP;
        boolean saved=icon==11;
        StringBuilder shown=new StringBuilder(4);
        for(int i=0;i<4;i++) {
            int y=base(read(frames,1+i));
            if(y==-1) continue;
            if(y<0 || y>=10 || shown.length()!=i) return STOP;
            shown.append((char)('0'+y));
        }
        String draft=shown.toString();
        long[] codes=new long[12];
        for(int k=0;k<12;k++) {
            codes[k]=read(frames,k+5);
            if(codes[k]==0) return STOP;
        }
        long[] sorted=codes.clone();
        Arrays.sort(sorted);
        for(int k=1;k<12;k++) if(sorted[k]==sorted[k-1]) return STOP;
        if(seen==1) System.arraycopy(sorted,0,board,0,12);
        else if(!Arrays.equals(board,sorted)) return STOP;
        int[] at=new int[12];
        Arrays.fill(at,-1);
        int unknown=0, first=-1, pendingAt=-1;
        for(int k=0;k<12;k++) {
            int y=label(codes[k]);
            if(y<0) {
                unknown++;
                if(first==-1) first=k;
                if(codes[k]==pending) pendingAt=k;
            } else {
                if(at[y]!=-1) return STOP;
                at[y]=k;
            }
        }
        if(at[10]<0 || at[11]<0) return STOP;
        if(phase==FINAL) return draft.isEmpty() && !saved?DONE:STOP;
        if(phase==VERIFY) {
            if(!saved || !goal.equals(draft)) return STOP;
            phase=FINAL;
            return at[10];
        }
        if(saved) return STOP;
        if(phase==CLEARED) {
            if(!draft.isEmpty()) return STOP;
            prefix=""; phase=PROBE;
        }
        if(phase==ECHO) {
            if(pendingAt<0 || draft.length()!=prefix.length()+1 || !draft.startsWith(prefix))
                return STOP;
            int y=draft.charAt(prefix.length())-'0';
            if(at[y]>=0 || !write(pending,y,false)) return STOP;
            at[y]=pendingAt;
            pending=0; prefix=draft;
            unknown--;
            first=-1;
            if(unknown>0) for(int k=0;k<12;k++) if(label(codes[k])<0) {first=k;break;}
            phase=PROBE;
        }
        if(phase==PROBE) {
            if(!draft.equals(prefix)) return STOP;
            if(complete && unknown==1) {
                int last=-1;
                for(int y=0;y<10;y++) if(at[y]<0) {
                    if(last!=-1) return STOP;
                    last=y;
                }
                if(first<0 || last<0 || !write(codes[first],last,true)) return STOP;
                at[last]=first; unknown=0; first=-1;
            }
            boolean enough=unknown==0 || (early && ready(at));
            if(enough && (draft.isEmpty() || (early && goal.startsWith(draft)))) {
                phase=ENTER;
                length=draft.length();
            } else if(enough || draft.length()>=batch) {
                phase=CLEARED;
                return at[10];
            } else {
                if(first<0) return STOP;
                pending=codes[first];
                phase=ECHO; probes++;
                return first;
            }
        }
        if(phase!=ENTER || draft.length()!=length || !goal.startsWith(draft) || !ready(at))
            return STOP;
        if(length==4) {phase=VERIFY;return at[11];}
        return at[goal.charAt(length++)-'0'];
    }
}
