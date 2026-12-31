package org.hepta.sixpanel;
import java.util.Arrays;
final class SixSight {
  static class Hit {
    final int x,y,key;
    Hit(int a,int b,int v){x=a;y=b;key=v;}
  }
  static class View {
    int state=-1;
    boolean clean=true;
    Hit[] btn=new Hit[102];
    String word="";
    boolean complete(){
      if(!clean||state<0||word.length()>8)return false;
      int k=state==0?new int[]{16,100,10,4,0}[word.length()/2]:0;
      for(int i=0;i<102;i++)if((btn[i]!=null)!=(i<k||i>=100))return false;
      return true;
    }
  }
  private static final int[] OTHER={0x0ca0f1,0xf9612b,0xe62339,0x14e5ac,0xf7d318,0x4aaffe,0xa023ec};
  private int color(int v){
    int r=(v>>16)&255,g=(v>>8)&255,b=v&255;
    if(r<24&&g<44&&b<60)return 0;
    if(39<=r&&r<=217&&39<=g&&g<=217&&40<=b&&b<=214){
      int p=(r-28)/40,q=(g-28)/40,l=(b-23)/52;
      if(Math.abs(r-48-40*p)<=9&&Math.abs(g-48-40*q)<=9&&Math.abs(b-49-52*l)<=9)
        return 1+20*p+4*q+l;
    }else if(r>220||r<35||g<40||b>220||b<37){
      for(int j=0;j<OTHER.length;j++){
        int x=OTHER[j],dr=r-(x>>16),dg=g-((x>>8)&255),db=b-(x&255);
        if(dr*dr+dg*dg+db*db<=121)return 101+j;
      }
    }
    return 0;
  }
  private final int[] marks=new int[432*620],queue=new int[marks.length];
  View scan(int[] raw){
    SixFlow.need(raw.length==marks.length);
    View v=new View();
    for(int j=0;j<marks.length;j++)marks[j]=color(raw[j]);
    Hit[] chosen=new Hit[4];int slots=0;
    for(int j=0;j<marks.length;j++){
      int a=marks[j];if(a==0)continue;
      int l=432,r=0,t=620,b=0,n=1;
      marks[j]=0;queue[0]=j;
      for(int z=0;z<n;z++){
        int p=queue[z],x=p%432,y=p/432;
        l=Math.min(x,l);r=Math.max(x,r);t=Math.min(y,t);b=Math.max(y,b);
        if(x>0&&marks[p-1]==a){marks[p-1]=0;queue[n++]=p-1;}
        if(x<431&&marks[p+1]==a){marks[p+1]=0;queue[n++]=p+1;}
        if(y>0&&marks[p-432]==a){marks[p-432]=0;queue[n++]=p-432;}
        if(y<619&&marks[p+432]==a){marks[p+432]=0;queue[n++]=p+432;}
      }
      if(n<240)continue;
      int w=r-l+1,h=b-t+1;
      if(n<.65*w*h){v.clean=false;continue;}
      int key=a-1;
      Hit hit=new Hit((l+r)/2,(t+b)/2,key);
      if(key>=102){
        if(v.state>=0||w<29||w>40||h<18||h>27)v.clean=false;
        v.state=key-102;
      }else if(key<100&&w>=64&&w<=72&&h>=42&&h<=50){
        if(slots>=chosen.length){v.clean=false;continue;}
        int i=slots++;
        while(i>0&&chosen[i-1].x>hit.x){chosen[i]=chosen[i-1];i--;}
        chosen[i]=hit;
      }else{
        if(w<31||h<25||v.btn[key]!=null)v.clean=false;
        v.btn[key]=hit;
      }
    }
    for(int j=0;j<slots;j++)v.word+=SixBoard.encode(chosen[j].key);
    return v;
  }
}
