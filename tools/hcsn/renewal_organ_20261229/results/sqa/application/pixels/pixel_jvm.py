"""JVM headless: exercise the unchanged Java pixel decoder on independent AWT images."""
import subprocess,tempfile,sys,json
from pathlib import Path
here=Path(__file__).resolve().parent
Harness=r"""
import java.awt.Color;
import java.awt.Graphics2D;
import java.awt.RenderingHints;
import java.awt.BasicStroke;
import java.awt.image.BufferedImage;
import java.awt.geom.RoundRectangle2D;
import java.awt.geom.Rectangle2D;
import java.awt.geom.Line2D;
import java.util.Random;
public class DesktopWalk {
  static final int W=432,H=620;
  static final String[] glyphs={"abcdef","bc","abdeg","abcdg","bcfg","acdfg","acdefg","abcefg","bcdef"};
  static final Rectangle2D.Double[] place=new Rectangle2D.Double[9];
  static final Eye eye=new Eye();
  static final BufferedImage img=new BufferedImage(W,H,BufferedImage.TYPE_INT_ARGB);
  static void check(boolean ok){if(!ok)throw new IllegalStateException();}
  static void start(int id) {
    Random random=new Random(712831L+7919L*id);
    int[] cards={0,1,2,3,4,5,6,7,8};
    for(int i=8;i>0;i--){
      int j=random.nextInt(i+1),a=cards[j];
      cards[j]=cards[i];cards[i]=a;
    }
    for(int i=0;i<9;i++){
      int x=17+137*(i%3)+random.nextInt(11),y=184+140*(i/3)+random.nextInt(12);
      place[cards[i]]=new Rectangle2D.Double(x,y,97+random.nextInt(22),90+random.nextInt(20));
    }
  }
  static void tile(Graphics2D g,Rectangle2D.Double r,int k,Color col){
    g.setColor(col);
    g.fill(new RoundRectangle2D.Double(r.x,r.y,r.width,r.height,16,16));
    if(k<0)return;
    g.setStroke(new BasicStroke((float)Math.min(r.width,r.height)*.095f,BasicStroke.CAP_ROUND,BasicStroke.JOIN_ROUND));
    g.setColor(Color.WHITE);
    int[][] lines={{26,16,74,16},{74,16,74,50},{74,50,74,84},{26,84,74,84},{26,50,26,84},{26,16,26,50},{26,50,74,50}};
    for(char c:glyphs[k].toCharArray()){
      int[] d=lines[c-97];
      g.draw(new Line2D.Double(r.x+r.width*d[0]/100,r.y+r.height*d[1]/100,r.x+r.width*d[2]/100,r.y+r.height*d[3]/100));
    }
  }
  static Eye.Scene see(int id,int code,int seq,int version,int hide) {
    Graphics2D g=img.createGraphics();
    g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
    g.setColor(new Color(241,245,248));g.fillRect(0,0,W,H);
    if(code>=0)tile(g,new Rectangle2D.Double(28,55,92,99),code,new Color(131,78,210));
    if(seq>0)tile(g,new Rectangle2D.Double(184,55,88,99),seq<10?seq-1:seq/10-1,new Color(222,98,45));
    if(seq>=10)tile(g,new Rectangle2D.Double(306,55,88,99),seq%10-1,new Color(222,98,45));
    if(version>0)tile(g,new Rectangle2D.Double(355,10,42,20),-1,version==1?new Color(187,50,102):new Color(233,173,45));
    for(int i=0;i<9;i++)if(i!=hide)tile(g,place[i],i,id%2==0?new Color(34,110,206):new Color(26,144,129));
    g.dispose();
    return eye.read(img.getRGB(0,0,W,H,null,0,W),W,H);
  }
  static int actual(int x,int y){
    for(int k=0;k<9;k++)if(place[k].contains(x,y))return k;
    return -1;
  }
  public static void main(String[] args){
    int fixed=0,decoded=0,blocked=0,recalled=0,checked=0;
    for(int i=0;i<14;i++){
      start(i);
      int a=i%7,b=(i+1+3*(i/7))%7,want=(a+1)*10+b+1;
      Eye.Memory m=new Eye.Memory();
      m.feed(see(i,a,0,0,-1));m.feed(see(i,b,0,0,-1));
      Eye.Scene s=null;
      for(int j=0;j<1+i%3;j++){s=see(i,-1,0,0,-1);m.feed(s);}
      check(s.ready()&&s.cue==-1);
      for(int k=0;k<9;k++){check(actual(s.target[k].x,s.target[k].y)==k);decoded++;}
      check(m.choose(0)==a&&m.choose(1)==b);recalled++;
      int seq=0;
      for(int d:new int[]{m.choose(0),m.choose(1)}){
        int v=actual(73+137*(d%3),237+140*(d/3));
        if(v>=0&&v<7)seq=seq*10+v+1;
      }
      if(seq==want)fixed++;
      if(!see(i,-1,0,0,a).ready())blocked++;
      for(int[] item:new int[][]{{a+1,0},{want,0},{want,1},{0,2}}){
        Eye.Scene state=see(i,-1,item[0],item[1],-1);
        check(state.ready()&&state.selected()==item[0]&&state.version==item[1]);checked++;
      }
    }
    System.out.printf("{\"java_awt_only\":true,\"fixed\":%d,\"decoded\":%d,\"occlusion_refusals\":%d,\"recalled\":%d,\"checked_status\":%d}%n",fixed,decoded,blocked,recalled,checked);
  }
}
"""
with tempfile.TemporaryDirectory(prefix='recall-java-')as d:
    p=Path(d)/'DesktopWalk.java'
    src=(here/'Eye.java').read_text()
    side=src.index('final class Eye')
    p.write_text(src[:side]+Harness+src[side:])
    result=subprocess.run(['java','-Djava.awt.headless=true','-Duser.home='+d,'-Djava.io.tmpdir='+d,str(p)],capture_output=True,cwd=d,timeout=90)
    if result.returncode:raise ValueError(result.stderr.decode()[-650:])
    print(json.dumps(json.loads(result.stdout),sort_keys=True))
