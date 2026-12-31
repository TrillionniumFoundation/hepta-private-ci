package org.hepta.chromaread;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;

/** Only ARGB is visible to this module. Neither names nor positions of controls are supplied. */
final class PanelSight {
  static final class Hit {
    final int x,y,kind;
    Hit(int a,int b,int k){x=a;y=b;kind=k;}
  }
  static final class View {
    final Hit[] btn=new Hit[6];
    String value="";
    int state;
    boolean clean=true;
    boolean complete(){if(!clean)return false;for(Hit h:btn)if(h==null)return false;return true;}
  }
  // Tolerant independent centers for marker identification, no layout constants.
  private static final int[] INK={0x396df5,0x28ca8e,0xf04159,0xebf4fe,0xefad32,0x9b69e1,0xff7528,0x2bcce4};
  private final int[] queue=new int[432*620],marks=new int[queue.length];
  private static int category(int rgb){
    int r=(rgb>>16)&255,g=(rgb>>8)&255,b=rgb&255;
    if(r<120&&g<120&&b<120)return 0;
    for(int k=0;k<INK.length;k++){
      int v=INK[k];int dr=r-(v>>16),dg=g-((v>>8)&255),db=b-(v&255);
      if(dr*dr+dg*dg+db*db<=169)return k+1;
    }
    return 0;
  }
  View scan(int[] pixels){
    Grid.need(pixels.length==marks.length);
    View out=new View();ArrayList<Hit> selected=new ArrayList<Hit>();
    for(int j=0;j<pixels.length;j++)marks[j]=category(pixels[j]);
    for(int j=0;j<marks.length;j++){
      int role=marks[j];
      if(role==0)continue;
      int k=role-1,n=1;
      queue[0]=j;marks[j]=0;
      int l=432,r=0,t=620,b=0;
      for(int h=0;h<n;h++){
        int p=queue[h],x=p%432,y=p/432;
        l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);
        if(x>0&&marks[p-1]==role){marks[p-1]=0;queue[n++]=p-1;}
        if(x<431&&marks[p+1]==role){marks[p+1]=0;queue[n++]=p+1;}
        if(y>0&&marks[p-432]==role){marks[p-432]=0;queue[n++]=p-432;}
        if(y<619&&marks[p+432]==role){marks[p+432]=0;queue[n++]=p+432;}
      }
      if(n<200)continue;
      int w=r-l+1,ht=b-t+1;
      if(n<.65*w*ht){out.clean=false;continue;}
      Hit hit=new Hit((l+r)/2,(t+b)/2,k);
      if(k>=6){
        if(out.state!=0||w<20||w>43||ht<16||ht>34)out.clean=false;
        out.state=k-5;
      }else if(w>100&&ht>61){
        if(out.btn[k]!=null)out.clean=false;
        out.btn[k]=hit;
      }else if(k<4&&w>34&&w<60&&ht>34&&ht<60)selected.add(hit);
      else out.clean=false;
    }
    Collections.sort(selected,new Comparator<Hit>(){public int compare(Hit l,Hit r){return l.x-r.x;}});
    for(Hit q:selected)out.value+=(char)(q.kind+48);
    if(selected.size()>5)out.clean=false;
    return out;
  }
}
