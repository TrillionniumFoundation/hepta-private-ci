package org.hepta.dishpanel;
// Only the RGB buffer of the private panel enters this reader.
final class DishSight {
  static final class View{
    int id,state,pick;
    String focus;
    int[][] buttons=new int[12][];
  }
  private int bits(int[] rgb,int x,int y,int n){
    int value=0;
    for(int i=0;i<n;i++){
      int r=0,g=0,b=0;
      for(int j=-1;j<=1;j++)for(int k=-1;k<=1;k++){
        int color=rgb[(y+j)*432+x+10*i+k];
        r+=color>>16&255;g+=color>>8&255;b+=color&255;
      }
      if(g>9*180&&b>9*150&&r>9*75&&r<9*144)value|=1<<i;
      else if(!(g>=9*44&&g<=9*84&&b>=9*68&&b<=9*110&&r>=9*20&&r<=9*60))return -1;
    }
    return value;
  }
  View decode(int[] rgb){
    if(rgb.length!=432*620||bits(rgb,34,130,8)!=197||bits(rgb,322,130,8)!=89)return null;
    View v=new View();
    v.id=bits(rgb,129,130,8);v.state=bits(rgb,224,130,2);v.pick=bits(rgb,259,130,4)-1;
    if(v.id<0||v.id>=216||v.pick< -1||v.pick>=9||v.state<0)return null;
    StringBuilder b=new StringBuilder();boolean pad=false;
    for(int i=0;i<8;i++){
      int n=bits(rgb,20+50*i,161,5);
      if(n==0)pad=true;
      else if(n<1||n>26||pad)return null;
      else b.append((char)(64+n));
    }
    if(b.length()==0)return null;v.focus=b.toString();
    for(int i=0;i<12;i++){
      int x=42+(i%3)*134,y=220+(i/3)*93;
      int op=bits(rgb,x,y,8)-160;
      if(op<0||op>=12||v.buttons[op]!=null)return null;
      v.buttons[op]=new int[]{x+39,y+22};
    }
    return v;
  }
}
