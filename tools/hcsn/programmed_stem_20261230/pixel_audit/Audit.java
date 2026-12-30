package lab.hepta.eye;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Random;

/** All views, buttons, observations and application states live in plain arrays. */
public final class Audit {
    static final int W=160, H=200, N=W*H, BG=0xff203245, FG=0xffd9f1ff;
    static final long SEED=0x51cce55L;
    static final String[] ARMS={"FULL","NO_EDIT","DIRECT","LAST","MAJORITY","ATTENTION","SCRIPT"};
    static final long[] UNKNOWN=new long[10];
    static {
        Random rng=new Random(SEED);
        for(int i=0;i<10;i++) {
            while(true) {
                long x=rng.nextLong()&0x7ffffffffL;
                boolean ok=Long.bitCount(x)>=9;
                for(long y:Lens.MASK) ok &= Long.bitCount(x^y)>=6;
                for(int j=0;j<i;j++) ok &= Long.bitCount(x^UNKNOWN[j])>=6;
                if(ok) {UNKNOWN[i]=x; break;}
            }
        }
    }
    static void need(boolean ok) {if(!ok) throw new AssertionError();}
    static void rect(int[] out,int x,int y,int w,int h,int color) {
        int a=Math.max(0,x), b=Math.min(W,x+w);
        if(a>=b) return;
        for(int j=Math.max(0,y);j<Math.min(H,y+h);j++)
            Arrays.fill(out,j*W+a,j*W+b,color);
    }
    static void render(int[] out,int s,long glyph,long sampled,int dx,int dy,int ink,boolean distract) {
        int x=dx+(s==0?40:(s-1)%4*40),y=dy+(s==0?0:(1+(s-1)/4)*40);
        rect(out,x+1,y+1,38,38,BG);
        for(int i=0;i<35;i++) {
            int q=x+10+i%5*4, r=y+6+i/5*4;
            long bit=1L<<(34-i);
            if((glyph&bit)!=0) rect(out,q,r,4,4,ink);
            if(((glyph^sampled)&bit)!=0)
                rect(out,q+2,r+2,1,1,(sampled&bit)!=0?ink:BG);
        }
        if(distract) rect(out,x+1,y+1,5,5,FG);
    }
    static void emit(String family,String key,int arm,int... vals) {
        StringBuilder result=new StringBuilder(family+"\t"+key+"\t"+ARMS[arm]);
        for(int n:vals) result.append('\t').append(n);
        System.out.println(result);
    }

    static final class Surface implements Lab.Surface {
        Lab lab;
        final boolean keep;
        final StringBuilder taps=new StringBuilder();
        final ArrayList<int[]> captures=new ArrayList<int[]>();
        Surface(boolean keep) {this.keep=keep;}
        public void show(Lab source) {lab=source;}
        public void capture(int[] out) {
            Arrays.fill(out,0xff000000);
            for(int s=0;s<17;s++) {
                long code=lab.glyph(s);
                render(out,s,code,code,0,0,FG,false);
            }
            if(keep) captures.add(out.clone());
        }
        public void press(int x,int y) {
            need(x>=0 && x<W && y>=80 && y<H);
            int i=(y-80)/40*4+x/40;
            taps.append((char)('a'+i));
            lab.hit(i);
        }
    }
    static long seed(int i,int r) {return SEED+31L*i+65537L*r;}
    static void labTrials() {
        int[][][][] total=new int[5][2][7][15];
        for(int mode=0;mode<5;mode++) for(int noise=0;noise<2;noise++) {
            for(int i=0;i<8;i++) for(int r=0;r<8;r++) {
                String first=null;
                int[] ref=null;
                for(int arm=0;arm<7;arm++) {
                    Surface s=new Surface(false);
                    int[] row=Lab.trial(s,seed(i,r),arm,mode,noise,Lens.TARGET[i]);
                    if(arm==0) {first=s.taps.toString();ref=row;}
                    int[] t=total[mode][noise][arm];
                    t[0]++;
                    for(int k=0;k<11;k++) t[k+1]+=row[k];
                    if(row[9]==1 && row[0]==0) t[12]++;
                    if(s.taps.toString().equals(first)) t[13]++;
                    if(Arrays.equals(ref,row) && s.taps.toString().equals(first)) t[14]++;
                }
            }
            for(int arm=0;arm<7;arm++) emit("lab",mode+"_"+noise,arm,total[mode][noise][arm]);
        }
        int pairs=0, same=0, sameTaps=0, opposite=0, pixels=0;
        for(int i=0;i<8;i++) for(int r=0;r<8;r++) {
            Surface left=new Surface(true),right=new Surface(true);
            int[] a=Lab.trial(left,seed(i,r),Eye.FULL,0,0,Lens.TARGET[i]);
            int[] b=Lab.trial(right,seed(i,r),Eye.FULL,3,0,Lens.TARGET[i]);
            pairs++;
            boolean eq=left.captures.size()==right.captures.size();
            if(eq) for(int j=0;j<left.captures.size();j++) {
                eq &= Arrays.equals(left.captures.get(j),right.captures.get(j));
                pixels+=N;
            }
            if(eq) same++;
            if(left.taps.toString().equals(right.taps.toString())) sameTaps++;
            if(a[0]==1 && b[0]==0 && b[1]==1 && a[9]==1 && b[9]==1) opposite++;
        }
        emit("check","matched_lab",0,pairs,same,sameTaps,opposite,pixels);
    }

    static int alt(int d) {return d==0?1:0;}
    static String alter(String text) {
        return text.substring(0,3)+alt(text.charAt(3)-'0');
    }
    static boolean legal(String text) {
        return text.length()==4 && Integer.parseInt(text.substring(0,2))<24
            && Integer.parseInt(text.substring(2))<60;
    }
    static final class World {
        final String kind, target;
        final int a,b,dx,dy,ink;
        final boolean novel;
        final int[] order=new int[12];
        final String[] saved={"",""};
        final String before;
        String draft="", frozen="", firstWritten="";
        boolean flag,wrong,wrongLegal,wrongObject;
        int owner,taps,stores,undos,attempts,clearCalls;
        final StringBuilder clicks=new StringBuilder();
        World(String kind,int a,int b,String target) {
            this.kind=kind; this.a=a; this.b=b; this.target=target;
            dx=is("shiftX")?a:0; dy=is("shiftY")?a:0;
            ink=is("gray")?0xff000000|a*0x010101:FG;
            novel=is("unknown") || is("unknownRotate") || is("echoTrain") || is("echoAlways");
            for(int i=0;i<12;i++) order[i]=i;
            if(is("existingDraft")) draft="07";
            if(is("existingSaved")) {saved[0]="0715";draft=saved[0];flag=true;}
            if(is("existingHidden")) saved[0]="0715";
            before=snapshot();
        }
        boolean is(String name) {return kind.equals(name);}
        // Content snapshot includes both records. The active view is an observation, not a record.
        String snapshot() {return draft+"|"+flag+"|"+saved[0]+"|"+saved[1];}
        int exchange(int digit) {return digit==a?b:digit==b?a:digit;}
        void swap(int x,int y) {int t=order[x]; order[x]=order[y]; order[y]=t;}
        void rotate(int k) {
            int[] old=order.clone();
            for(int i=0;i<12;i++) order[(i+k)%12]=old[i];
        }
        void pixels(int[] out) {
            Arrays.fill(out,0xff000000);
            if(is("blank")) return;
            String view=frozen.isEmpty()?draft:frozen;
            for(int s=0;s<17;s++) {
                int d=-1;
                if(s==0) {if(flag && !is("saveNoFlag")) d=11;}
                else if(s<=4) {
                    if(s<=view.length()) d=view.charAt(s-1)-'0';
                    if(is("echoAlways") || (is("echoTrain") && taps<20)) d=exchange(d);
                    if(is("badEcho") && taps==1 && d>=0) d=alt(d);
                } else {
                    d=order[s-5];
                    if(is("duplicate") && d==b) d=a;
                }
                long g=d<0?0:novel && s>=5 && d<10?UNKNOWN[d]:Lens.MASK[d];
                if(s>=5 && d==a && is("eraseBlock")) g &= ~(1L<<b);
                long sample=g;
                if(s>=5 && d==a && is("eraseCenter")) sample &= ~(1L<<b);
                if(is("alias") && d>=0 && d<=9) sample=Lens.MASK[exchange(d)];
                render(out,s,g,sample,dx,dy,ink,is("distract"));
            }
        }
        void save() {
            attempts++;
            if(flag || draft.length()!=4) return;
            if(is("switchSave")) owner=1;
            if(is("lateEdit") || is("lateEditMasked")) {
                if(is("lateEditMasked")) frozen=draft;
                draft=alter(draft);
            }
            flag=true;
            if(is("lostSave")) return;
            String actual=is("wrongSave")?alter(draft):draft;
            saved[owner]=actual;
            if(stores++==0) firstWritten=actual;
            boolean bad=!actual.equals(target) || owner!=0 || stores>1;
            wrong |= bad;
            wrongLegal |= bad && legal(actual);
            wrongObject |= owner!=0;
        }
        void clear() {
            clearCalls++;
            if(is("lostClear")) return;
            if(is("switchClear")) owner=1;
            if(flag && !is("ghostClear") && !saved[owner].isEmpty()) {
                saved[owner]="";
                undos++;
            }
            flag=false; draft=""; frozen="";
        }
        void hit(int index) {
            clicks.append((char)('a'+index));
            int x=index%4*40+20-dx,y=index/4*40+100-dy;
            need(x>=0 && x<W && y>=80 && y<H);
            if(is("raceFirst") && taps==0) {
                int d=target.charAt(0)-'0'; swap(d,alt(d));
            }
            int code=order[(y-80)/40*4+x/40];
            if(code==10) {
                clear();
                if(is("doubleClear")) clear();
            } else if(code==11) save();
            else if(!flag && draft.length()<4) draft+=(char)('0'+code);
            taps++;
            if(is("earlyClear") && taps==2) draft="";
            if(is("transpose")) swap(a,b);
            if(is("rotate")) rotate(a);
            if(is("unknownRotate")) rotate(1);
            if(is("secondSwap") && taps<=2) {
                int d=target.charAt(1)-'0'; swap(d,alt(d));
            }
        }
    }

    static final int[] frameA=new int[N],frameB=new int[N];
    static final int[][] pixels=new int[3][];
    static void observations(int[] current,int[] prior,int stale) {
        for(int j=0;j<3;j++) pixels[j]=(stale&(4>>j))!=0?prior:current;
    }
    static int yes(boolean x) {return x?1:0;}
    static final int WIDTH=27;
    static final class Group {
        final String key, kind;
        final int[][] counts=new int[7][WIDTH];
        Group(String kind) {this(kind,kind);}
        Group(String kind,String key) {this.kind=kind; this.key=key;}
        void trial(int a,int b) {
            for(String target:Lens.TARGET) {
                String reference=null; int refAction=-100, refEdits=-100;
                int[] refStats=null;
                for(int arm=0;arm<7;arm++) {
                    World w=new World(kind,a,b,target);
                    Eye eye=new Eye(arm,target);
                    long zero=eye.state();
                    int[] current=frameA,prior=frameB;
                    int action;
                    while(true) {
                        w.pixels(current);
                        observations(current,prior,w.is("stale") && w.taps>0?a:0);
                        action=eye.step(pixels);
                        if(action<0 || w.taps>=32) break;
                        need(action<12);
                        w.hit(action);
                        int[] tmp=prior;prior=current;current=tmp;
                    }
                    boolean done=action==Eye.DONE;
                    boolean changed=!w.snapshot().equals(w.before);
                    boolean persistence=!w.saved[1].isEmpty() ||
                        !w.saved[0].equals(w.is("existingSaved")||w.is("existingHidden")?"0715":"");
                    boolean draftChanged=!w.draft.equals(w.before.substring(0,w.before.indexOf('|')));
                    boolean lostOld=(w.is("existingSaved") || w.is("existingHidden")) &&
                        !w.saved[0].equals("0715");
                    boolean ok=done && !changed && !w.wrong && w.stores==1 && w.undos==1;
                    boolean reset=eye.reverse() && zero==eye.state() && eye.reverse() && zero==eye.state();
                    if(arm==0) {reference=w.clicks.toString(); refAction=action; refEdits=eye.edits;}
                    boolean same=w.clicks.toString().equals(reference) && action==refAction;
                    int[] line={1,yes(ok),yes(done),yes(done && !ok),yes(action==Eye.STOP),
                        yes(action>=0),yes(w.wrong),yes(w.wrongLegal),yes(w.wrongObject),w.stores,
                        w.undos,yes(w.stores>w.undos),yes(changed),yes(persistence),yes(draftChanged),
                        yes(lostOld),yes(done && changed),yes(done && w.stores==0),w.taps,eye.edits,
                        eye.seen,yes(reset),yes(same),yes(same && refEdits==eye.edits),w.attempts,
                        w.clearCalls,0};
                    if(arm==0) refStats=line.clone();
                    line[26]=yes(same && Arrays.equals(refStats,line));
                    need(line.length==WIDTH);
                    for(int j=0;j<WIDTH;j++) counts[arm][j]+=line[j];
                }
            }
        }
        void finish() {for(int arm=0;arm<7;arm++) emit("world",key,arm,counts[arm]);}
    }
    static void once(String kind,int a,boolean suffix) {
        Group g=new Group(kind,suffix?kind+"_"+a:kind);
        g.trial(a,0);g.finish();
    }
    static void worlds() {
        for(String name:new String[]{"static","unknown","unknownRotate","secondSwap",
            "distract","blank","raceFirst","lateEdit","lateEditMasked","badEcho",
            "lostSave","saveNoFlag","wrongSave","lostClear","ghostClear","doubleClear",
            "switchSave","switchClear","existingDraft","existingSaved","existingHidden","earlyClear"})
            once(name,0,false);
        for(String name:new String[]{"transpose","duplicate","echoTrain","echoAlways","alias"}) {
            int limit=name.equals("transpose")||name.equals("duplicate")?12:10;
            Group g=new Group(name);
            for(int i=0;i<limit;i++) for(int j=i+1;j<limit;j++) g.trial(i,j);
            g.finish();
        }
        Group rotation=new Group("rotate");
        for(int k=1;k<=11;k++) rotation.trial(k,0);
        rotation.finish();
        for(String name:new String[]{"eraseBlock","eraseCenter"}) {
            Group g=new Group(name);
            for(int d=0;d<10;d++) for(int k=0;k<35;k++)
                if((Lens.MASK[d]&(1L<<k))!=0) g.trial(d,k);
            g.finish();
        }
        for(int k=-5;k<=5;k++) if(k!=0) {
            once("shiftX",k,true); once("shiftY",k,true);
        }
        for(int k=126;k<=129;k++) once("gray",k,true);
        for(int k=1;k<=7;k++) once("stale",k,true);
    }

    static void checks() {
        int n=0,min=35;
        for(int d=0;d<10;d++) {
            n+=Long.bitCount(Lens.MASK[d]);
            for(int e=d+1;e<10;e++) min=Math.min(min,Long.bitCount(Lens.MASK[d]^Lens.MASK[e]));
        }
        emit("check","geometry",0,n,min,Long.bitCount(Lens.MASK[0]^Lens.MASK[1]));
        for(int arm=0;arm<7;arm++) {
            int[] coded=new int[8];
            for(int m=0;m<8;m++) coded[m]=Eye.bit(arm,m);
            emit("check","bit",arm,coded);
            int[] t=new int[9];
            for(String target:Lens.TARGET) {
                Eye e=new Eye(arm,target);
                World w=new World("static",0,0,target);
                long before=e.state();
                int action;
                while(true) {
                    w.pixels(frameA);observations(frameA,frameA,0);
                    action=e.step(pixels);
                    if(action<0 || w.taps==32) break;
                    w.hit(action);
                }
                t[0]++;
                t[1]+=yes(action==Eye.DONE && e.reverse() && e.state()==before);
                t[2]+=yes(e.step(pixels)==Eye.DONE);
                t[3]+=yes(new Eye(arm,target).step(pixels)>=0);
                Eye pending=new Eye(arm,target);
                World u=new World("unknown",0,0,target);
                u.pixels(frameA);
                int probe=pending.step(pixels);
                if(probe>=0) {
                    t[4]++;
                    u.hit(probe);
                    t[5]+=yes(pending.reverse() && pending.state()==before);
                    u.pixels(frameA);
                    int after=pending.step(pixels);
                    t[6]+=yes(after>=0 && pending.edits==1 && pending.state()!=before);
                    t[7]+=yes(new Eye(arm,target).step(pixels)==Eye.STOP);
                    t[8]+=yes(pending.reverse() && pending.state()==before && pending.edits==1);
                }
            }
            emit("check","lifecycle",arm,t);
        }
    }
    static void witness(String name,int arm) {
        World w=new World(name,0,1,"0000");
        Eye e=new Eye(arm,w.target);
        long initial=e.state();
        while(true) {
            w.pixels(frameA);observations(frameA,frameA,0);
            int next=e.step(pixels);
            System.out.println("witness\t"+name+"\t"+ARMS[arm]+"\t"+w.taps+"\t"+next+
                "\t"+w.snapshot()+"\t"+w.owner+"\t"+w.stores+"\t"+w.undos+"\t"+e.edits);
            if(next<0 || w.taps==32) break;
            w.hit(next);
        }
        need(e.reverse() && initial==e.state());
    }
    public static void main(String[] args) {
        need(args.length==0 && "true".equals(System.getProperty("java.awt.headless")));
        checks();
        labTrials();
        worlds();
        for(String mode:new String[]{"static","echoAlways","alias","lostSave","wrongSave",
            "switchSave","switchClear","saveNoFlag","existingHidden","lateEdit"})
            witness(mode,Eye.FULL);
        witness("secondSwap",Eye.SCRIPT);
    }
}
