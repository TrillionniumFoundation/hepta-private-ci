package lab.hepta.eye;

import java.util.Arrays;

/** One local identity map per task. No application object or renderer state enters this class. */
final class Binder {
    static final int PEN=0, FORCE=1, BIND=2, DICT=3, NO_EDIT=4, GUARD=5, GUARD_DICT=6;
    static final String[] ARMS={"PEN","FORCE","BIND","DICT","NO_EDIT","GUARD","GUARD_DICT"};
    static final int SIDE=38;
    static final int[][] CANON=new int[13][];
    static final long[] WORDS=new long[10];
    static final int MIN_DISTANCE;
    static {
        int[] image=new int[32000];
        for(int i=0;i<=12;i++) {
            Transfer.Reader.patch(image,1,i==12?-1:i);
            CANON[i]=new Glyphs.Tile(image,1).pixels;
        }
        int distance=35;
        for(int i=0;i<10;i++) {
            long code=0;
            for(int bit=0;bit<35;bit++) code=2*code+(Integer.bitCount((bit&31)&(i+1))&1);
            if(code==0) throw new AssertionError();
            for(long v:Lens.MASK) if(code==v) throw new AssertionError();
            for(int j=0;j<i;j++) distance=Math.min(distance,Long.bitCount(code^WORDS[j]));
            WORDS[i]=code;
        }
        if(distance<16) throw new AssertionError();
        MIN_DISTANCE=distance;
    }
    static int compare(int[] x,int[] y) {
        for(int j=0;j<x.length;j++) {
            int c=Integer.compare(x[j],y[j]);
            if(c!=0) return c;
        }
        return 0;
    }
    static boolean separated(int[] x,int[] y) {
        int differences=0;
        for(int j=0;j<x.length;j++) {
            if(x[j]==y[j]) continue;
            int delta=0;
            for(int k=0;k<=16;k+=8) delta+=Math.abs((x[j]>>>k&255)-(y[j]>>>k&255));
            if(delta>=96 && ++differences==8) return true;
        }
        return false;
    }
    static int canonical(int[] p) {
        for(int i=0;i<=12;i++) if(Arrays.equals(CANON[i],p)) return i;
        return -1;
    }
    static void writeCode(int[] image,int slot,long word) {
        Transfer.Reader.patch(image,slot,-1);
        int x=40*((slot-1)%4),y=40*(1+(slot-1)/4);
        for(int j=0;j<35;j++) if((word&(1L<<(34-j)))!=0) {
            int p=(y+6+j/5*4)*160+x+10+j%5*4;
            for(int row=0;row<4;row++) Arrays.fill(image,p+160*row,p+160*row+4,Glyphs.FG);
        }
    }

    final Robust actor;
    final int arm;
    private final boolean strict;
    private Glyphs.Head pen;
    private int[][] board;
    private String target,previous;
    private int pending=-1;
    private final int[] verified=new int[10];
    private int used;
    private boolean started,closed,everSaved;
    private int rescue=-1;
    int observations, inferredEchoes,verifiedPairs;
    String reason="running";

    Binder(int arm,String goal,Glyphs.Library prototypes) {
        this.arm=arm;target=goal;
        strict=arm==GUARD || arm==GUARD_DICT;
        // Strict arms have no OCR fallback. Their only labels are exact echo templates.
        if(!strict) pen=new Glyphs.Head(Glyphs.PEN,prototypes,-1);
        actor=new Robust((arm==DICT || arm==GUARD_DICT)?Robust.DICT:
                         arm==NO_EDIT?Robust.NO_EDIT:Robust.WEIGHT,goal);
        Arrays.fill(verified,-1);
    }
    private void wipe() {
        if(board!=null) for(int[] row:board) Arrays.fill(row,0);
        if(pen!=null) {pen.evidence.clear();pen.assigned.clear();}
        pen=null;board=null;target=null;previous=null;pending=-1;used=0;
        started=false;everSaved=false;
        Arrays.fill(verified,-1);
        actor.cancel();closed=true;
    }
    int takeRescue() {int c=rescue;rescue=-1;return c;}
    boolean scrubbed() {
        if(!closed || board!=null || target!=null || pen!=null || previous!=null ||
            pending>=0 || used!=0 || rescue!=-1 || !actor.scrubbed()) return false;
        for(int v:verified) if(v!=-1) return false;
        return true;
    }
    private int end(String type,int action) {
        reason=type;
        if(action==Robust.DONE) rescue=-1;
        wipe();
        return action;
    }
    private int fail(String type) {return end(type,Robust.STOP);}

    int step(int[] frame) {
        if(closed) return Robust.IGNORED;
        observations++;rescue=-1;
        if(frame==null || frame.length!=32000) return fail("shape");
        int[] indicator=new int[SIDE*SIDE];
        for(int y=0;y<SIDE;y++) System.arraycopy(frame,(1+y)*160+41,indicator,y*SIDE,SIDE);
        int flag=canonical(indicator);
        if(flag!=11 && flag!=12) return fail("indicator");
        boolean saved=flag==11;
        everSaved|=saved;
        Glyphs.Tile[] tiles=new Glyphs.Tile[10];
        int[] slots=new int[10],rankByCell=new int[12];
        Arrays.fill(rankByCell,-1);
        int n=0,clear=-1,save=-1;
        for(int cell=0;cell<12;cell++) {
            Glyphs.Tile tile=new Glyphs.Tile(frame,cell+5);
            if(Arrays.equals(CANON[10],tile.pixels)) {
                if(clear>=0) return fail("control");
                clear=cell;
            } else if(Arrays.equals(CANON[11],tile.pixels)) {
                if(save>=0) return fail("control");
                save=cell;
            } else {
                if(tile.empty() || n>=10) return fail("empty");
                tiles[n]=tile;slots[n++]=cell;
            }
        }
        if(n!=10 || clear<0 || save<0) return fail("control");
        if(arm>=BIND) {
            if(board==null) {
                board=new int[10][];
                for(int j=0;j<10;j++) board[j]=tiles[j].pixels.clone();
                Arrays.sort(board,Binder::compare);
                for(int i=0;i<10;i++) {
                    if(!separated(board[i],CANON[10]) || !separated(board[i],CANON[11])
                        || !separated(board[i],CANON[12])) return fail("nearControl");
                    for(int j=0;j<i;j++) if(!separated(board[i],board[j]))
                        return fail(Arrays.equals(board[i],board[j])?"duplicate":"near");
                }
            }
            int mask=0;
            for(int i=0;i<10;i++) {
                int rank=-1;
                for(int j=0;j<10;j++) if(Arrays.equals(tiles[i].pixels,board[j])) {rank=j;break;}
                if(rank<0 || (mask&(1<<rank))!=0) return fail("drift");
                mask|=1<<rank;
                rankByCell[slots[i]]=rank;
                writeCode(frame,slots[i]+5,WORDS[rank]);
            }
            if(mask!=1023) return fail("drift");
        } else {
            for(Glyphs.Tile tile:tiles) if(pen.predict(tile)<0) return fail("unreadableKey");
            if(arm==FORCE && !pen.assign(tiles)) return fail("assignment");
            for(int i=0;i<10;i++) {
                int d=arm==FORCE?pen.assigned.get(tiles[i]):pen.predict(tiles[i]);
                Transfer.Reader.patch(frame,slots[i]+5,d);
            }
        }
        StringBuilder draft=new StringBuilder();
        for(int j=1;j<=4;j++) {
            Glyphs.Tile tile=new Glyphs.Tile(frame,j);
            if(tile.empty()) continue;
            if(strict && started && !everSaved && actor.taps>0) rescue=clear;
            int d=canonical(tile.pixels);
            if(d<0 && !strict) {d=pen.predict(tile);inferredEchoes++;}
            if(d<0 || d>=10 || draft.length()!=j-1) return fail("echo");
            draft.append((char)('0'+d));
            Transfer.Reader.patch(frame,j,d);
        }
        String shown=draft.toString();
        if(!started) {
            if(saved || !shown.isEmpty()) return fail("notEmpty");
            started=true;
        }
        if(strict && pending>=0) {
            if(saved || !shown.startsWith(previous) || shown.length()!=previous.length()+1)
                return fail("probeSequence");
            int y=shown.charAt(previous.length())-'0';
            if((used&(1<<y))!=0 || verified[y]!=-1) return fail("echoCollision");
            verified[y]=pending;used|=1<<y;
            verifiedPairs++;
            previous=null;pending=-1;
        }
        int probes=actor.probes;
        int action=actor.step(new int[][]{frame,frame,frame});
        if(action<0) return end(action==Robust.DONE?"done":"actorStop",action);
        if(strict && actor.probes!=probes) {
            if(rankByCell[action]<0) return fail("probeSlot");
            pending=rankByCell[action];previous=shown;
        } else if(strict && action!=clear) {
            if(used!=1023 || actor.readbacks!=10) return fail("incomplete");
            if(action==save) {
                if(!target.equals(shown)) return fail("beforeSave");
            } else if(shown.length()<4) {
                if(!target.startsWith(shown) ||
                   verified[target.charAt(shown.length())-'0']!=rankByCell[action])
                    return fail("crossCheck");
            }
        }
        if(action==save) everSaved=true;
        rescue=-1;
        return action;
    }
}
