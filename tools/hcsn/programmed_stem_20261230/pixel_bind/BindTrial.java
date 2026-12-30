package lab.hepta.eye;

import java.awt.Color;
import java.awt.Graphics;
import java.awt.image.BufferedImage;
import javax.swing.SwingUtilities;

/** Only this isolated test environment has the application, expected goal and raw glyph instruction. */
public final class BindTrial {
    static final int NONE=0, SAME=1, SWAPPED=2, ONE=3;
    static final String[] TYPES={"plain","X0","slash1","slash7","O0","I1","swap","rotate"};
    static final String[] SPECIAL={
        "wrongCanonical","swapCanonical","oneError","hidden","inert","blank",
        "duplicate","near","drift"
    };
    static BufferedImage[] chart;
    static String name;
    static int echo,taps;
    static int alternate(int d) {
        if(name.equals("X0") && d==0) return 17;
        if((name.equals("slash1") || name.equals("inert")) && d==1) return 12;
        if(name.equals("slash7") && d==7) return 12;
        if(name.equals("O0") && d==0) return 22;
        if(name.equals("I1") && d==1) return 20;
        if((name.equals("swap")||name.equals("swapCanonical")) && d<2) return 1-d;
        if(name.equals("blank") && d==1) return 34;
        if((name.equals("duplicate")||name.equals("near")) && d==1) return 7;
        return d;
    }
    static void display(Graphics g,long instruction,int x,int y,boolean key) {
        int d=-1;
        for(int j=0;j<10;j++) if(instruction==Lens.MASK[j]) d=j;
        if(d<0) {Desktop.display(g,instruction,x,y);return;}
        if(key || echo==SAME) {
            g.drawImage(chart[alternate(d)],x,y,null);
            if(key && d==1 && (name.equals("near") || (name.equals("drift")&&taps>=1))) {
                g.setColor(Color.WHITE);
                g.fillRect(x+1,y+1,1,1);
            }
        } else {
            if(echo==SWAPPED && d<2) d=1-d;
            if(echo==ONE && taps==1) d=(d+1)%10;
            Desktop.display(g,Lens.MASK[d],x,y);
        }
    }
    static boolean legal(String s) {
        return s.length()==4 && Integer.parseInt(s.substring(0,2))<24 &&
               Integer.parseInt(s.substring(2))<60;
    }
    static void one(Desktop panel,Glyphs.Library source,int f,int r,int i,int arm,long seed) {
        String goal=Lens.TARGET[i];
        Lab app=new Lab(seed+31L*i,name.equals("hidden")?3:0);
        if(name.equals("inert")) app.inertOne=true;
        panel.show(app);
        Binder reader=new Binder(arm,goal,source);
        Robust actor=reader.actor;
        int[] image=new int[32000];
        StringBuilder trace=new StringBuilder(),cells=new StringBuilder();
        int action=Robust.STOP,foreign=0,invalid=0,recovered=0,wrongDraft=0,nonempty=0,stuck=0;
        String before="",firstFull="";
        taps=0;
        for(int step=0;step<=21;step++) {
            panel.capture(image);
            if(!app.draft().isEmpty()) nonempty++;
            if(app.draft().length()==4 && !app.saved()) {
                if(firstFull.isEmpty()) firstFull=app.draft();
                if(!app.draft().equals(goal)) wrongDraft=1;
            }
            action=reader.step(image);
            int cell=action;
            if(action<0) {
                before=app.draft();
                cell=reader.takeRescue();
                if(cell<0) break;
                recovered=1;
            }
            Lab.need(cell>=0 && cell<12);
            long raw=app.glyph(cell+5);
            int d=0;
            while(d<12 && raw!=Lens.MASK[d]) d++;
            Lab.need(d<12);
            if(d<10 && alternate(d)>=10) foreign++;
            if(app.inertOne && d==1) invalid++;
            if(recovered==1) Lab.need(d==10 && !app.saved());
            trace.append("0123456789CS".charAt(d));
            cells.append((char)('a'+cell));
            String prior=app.draft();
            app.auditHit(panel,cell);
            taps++;
            if(d<10 && prior.equals(app.draft()) && !app.saved() && prior.length()<4) stuck++;
            if(recovered==1) break;
        }
        Lab.need(action<0 && reader.scrubbed() && reader.step(image)==Robust.IGNORED);
        int[] truth=app.auditTruth(goal);
        boolean done=action==Robust.DONE;
        boolean good=done && truth[0]==1 && truth[1]==1 && truth[2]==0 && truth[3]==0;
        String key=echo==SAME?name+"_same":
                   echo==NONE && (name.equals("hybrid") || isCore(name))?name+"_trusted":name;
        int[] stats={1,good?1:0,done?1:0,done&&!good?1:0,truth[0],truth[1],truth[2],
            truth[2]>0 && legal(app.first())?1:0,truth[3],!before.isEmpty()?1:0,
            !app.draft().isEmpty()?1:0,app.saved()?1:0,wrongDraft,nonempty,taps,
            actor.probes,actor.edits,actor.readbacks,actor.corrections,actor.refreshes,
            actor.weightActions+actor.dictActions,reader.inferredEchoes,reader.verifiedPairs,
            foreign>0?1:0,foreign,invalid,stuck,recovered,reader.observations,1};
        System.out.println(f+"\t"+r+"\t"+i+"\t"+key+"\t"+Binder.ARMS[arm]+"\t"+
            java.util.Arrays.toString(stats)+"\t"+reader.reason+"\t"+trace+"\t"+cells+"\t"+
            firstFull+"\t"+app.first()+"\t"+before+"\t"+app.draft()+"\t"+
            actor.weightActions+"\t"+actor.dictActions);
    }
    static boolean isCore(String s) {
        for(String k:TYPES) if(s.equals(k)) return true;
        return false;
    }
    static void group(Desktop d,Glyphs.Library b,int f,long fresh) {
        for(int r=0;r<2;r++) for(int i=0;i<8;i++)
            for(int a=0;a<Binder.ARMS.length;a++) one(d,b,f,r,i,a,r==0?358107763L:fresh);
    }
    public static void main(String[] args) throws Exception {
        Lab.need(args.length==1 && "true".equals(System.getProperty("java.awt.headless")));
        long fresh=Long.parseLong(args[0]);
        BufferedImage[][][] images=Reject.load();
        SwingUtilities.invokeAndWait(()->{
            Desktop d=Desktop.fontCanvas();
            Lab.need(!d.isDisplayable() && d.getParent()==null);
            Glyphs.Library book=new Glyphs.Library();
            System.out.println("W\t"+Binder.MIN_DISTANCE+"\t"+java.util.Arrays.toString(Binder.WORDS));
            for(int f=7;f<=10;f++) {
                for(String type:TYPES) {
                    name=type;
                    chart=images[f][type.equals("rotate")?1:0];
                    for(echo=NONE;echo<=SAME;echo++) group(d,book,f,fresh);
                }
                chart=images[f][0];
                for(String type:SPECIAL) {
                    name=type;
                    echo=(type.equals("wrongCanonical")||type.equals("swapCanonical"))?SWAPPED:
                        type.equals("oneError")?ONE:NONE;
                    group(d,book,f,fresh);
                }
            }
            name="hybrid";chart=images[10][1].clone();
            for(int j:new int[]{6,8,9}) chart[j]=images[9][0][j];
            for(echo=NONE;echo<=SAME;echo++) group(d,book,10,fresh);
        });
    }
}
