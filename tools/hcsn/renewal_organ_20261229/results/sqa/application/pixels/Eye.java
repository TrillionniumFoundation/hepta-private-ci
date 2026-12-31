package org.hepta.pixels;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;

/** This class receives a bitmap only. No label, button map, activity or layout references. */
final class Eye {
  private static final int[][] MU={
    {34,110,206},{26,144,129},{222,98,45},{131,78,210},{187,50,102},{233,173,45}
  };
  private static final int[] ROLE={1,1,2,3,4,5};
  private static final int[] MASK={63,6,91,79,102,109,125,119,62};
  private static final int[][] SAMPLE={{50,16},{74,33},{74,67},{50,84},{26,67},{26,33},{50,50}};
  private static int role(int color) {
    int r=(color>>16)&255,g=(color>>8)&255,b=color&255;
    if(r>240&&g>235&&b>230)return 0;
    for(int i=0;i<MU.length;i++){
      int[] c=MU[i];
      int v=(2*c[0]*r-c[0]*c[0])+(2*c[1]*g-c[1]*c[1])+(2*c[2]*b-c[2]*c[2]);
      if(v>=r*r+g*g+b*b-400)return ROLE[i];
    }
    return 0;
  }
  static final class Hit {
    int x,y,id;
    Hit(int a,int b,int v){x=a;y=b;id=v;}
  }
  static final class Scene {
    Hit[] target=new Hit[9];
    ArrayList<Hit> status=new ArrayList<Hit>();
    int cue=-1,version=0;
    boolean valid=true;
    boolean ready(){
      if(!valid||cue>=0||status.size()>2)return false;
      for(Hit h:target)if(h==null)return false;
      return true;
    }
    int selected(){
      int s=0;
      for(Hit h:status)s=s*10+h.id+1;
      return s;
    }
  }
  static final class Memory {
    static final long Q=1L<<38;
    long[] fast=new long[7],slow=new long[7];
    int count;
    void feed(Scene scene){
      int p=scene.cue;
      if(!scene.valid||p>=7)throw new IllegalStateException();
      if(p>=0)count++;
      for(int k=0;k<7;k++){
        long last=fast[k];
        fast[k]=p<0?(last*7)>>3:(last+(k==p?3*Q:0))>>2;
        slow[k]=p<0?(slow[k]*31)>>5:(slow[k]+3*last)>>2;
      }
    }
    int choose(int slot){
      if(count!=2)return -1;
      long[] z=slot==0?slow:fast;
      int i=-1;
      for(int k=0;k<7;k++)if(z[k]>Q/4){
        if(i>=0)return -1;
        i=k;
      }
      return i;
    }
  }
  private int[] queue,mark;
  private int classify(int[] p,int stride,int l,int t,int r,int b){
    int bits=0;
    for(int k=0;k<7;k++){
      int cx=l+((r-l)*SAMPLE[k][0]+50)/100,cy=t+((b-t)*SAMPLE[k][1]+50)/100;
      int votes=0;
      for(int y=cy-1;y<=cy+1;y++)for(int x=cx-1;x<=cx+1;x++){
        int rgb=p[y*stride+x];
        int total=((rgb>>16)&255)+((rgb>>8)&255)+(rgb&255);
        if(total>670)votes++;
      }
      if(votes>=6)bits|=1<<k;
      else if(votes>3)return -1;
    }
    for(int i=0;i<MASK.length;i++){
      int logit=7-2*Integer.bitCount(bits^MASK[i]);
      if(logit==7)return i;
    }
    return -1;
  }
  Scene read(int[] p,int w,int h){
    if(p.length!=w*h||w<200||h<260||p.length>1000000)throw new IllegalArgumentException();
    if(queue==null||queue.length!=p.length){queue=new int[p.length];mark=new int[p.length];}
    for(int i=0;i<p.length;i++)mark[i]=role(p[i]);
    Scene z=new Scene();
    for(int i=0;i<p.length;i++){
      int label=mark[i];if(label==0)continue;
      queue[0]=i;mark[i]=0;
      int left=w,top=h,right=0,bottom=0,n=1;
      for(int j=0;j<n;j++){
        int a=queue[j],x=a%w,y=a/w;
        left=Math.min(x,left);top=Math.min(y,top);
        right=Math.max(x,right);bottom=Math.max(y,bottom);
        if(x>0&&mark[a-1]==label){mark[a-1]=0;queue[n++]=a-1;}
        if(x<w-1&&mark[a+1]==label){mark[a+1]=0;queue[n++]=a+1;}
        if(y>0&&mark[a-w]==label){mark[a-w]=0;queue[n++]=a-w;}
        if(y<h-1&&mark[a+w]==label){mark[a+w]=0;queue[n++]=a+w;}
      }
      if(n<95)continue;
      if(label>=4){if(z.version!=0)z.valid=false;z.version=label-3;continue;}
      if(right-left<50||bottom-top<50)continue;
      if(n*3<(right-left)*(bottom-top)){z.valid=false;continue;}
      int id=classify(p,w,left,top,right,bottom);
      if(id<0){z.valid=false;continue;}
      Hit hit=new Hit((left+right)/2,(top+bottom)/2,id);
      if(label==1){if(z.target[id]!=null)z.valid=false;z.target[id]=hit;}
      if(label==2){if(id>=7)z.valid=false;z.status.add(hit);}
      if(label==3){if(id>=7||z.cue!=-1)z.valid=false;z.cue=id;}
    }
    Collections.sort(z.status,new Comparator<Hit>(){public int compare(Hit a,Hit b){return a.x-b.x;}});
    return z;
  }
}