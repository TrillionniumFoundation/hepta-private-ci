package org.hepta.sixpanel;
import java.util.Random;

final class SixBoard {
  interface Store {
    String get(int id)throws Exception;
    void change(int id,String seq,int before,boolean rollback)throws Exception;
  }
  interface Ink {
    void box(int x,int y,int w,int h,int round,int rgb);
    void text(String s,int x,int y,int size,int rgb);
  }
  static final int[] SIZES={16,100,10,4,0};
  static String encode(int x){return ""+(char)('0'+x/10)+(char)('0'+x%10);}
  static int parse(String s,int i){return 10*(s.charAt(2*i)-48)+s.charAt(2*i+1)-48;}
  // Independent mixed-radix check at the application boundary.
  static int bind(int id,String value){
    if(value.length()!=8)return -1;
    int v=id+1;
    for(int j=0;j<4;j++){
      int k=parse(value,j);
      if(k<0||k>=SIZES[j]||!value.substring(2*j,2*j+2).equals(encode(k)))return -1;
      v=SIZES[j]*v+k;
    }
    return v;
  }
  private final Store store;
  private final int[][] tiles=new int[102][4];
  private int row=-1,version,claim,epoch,down=-1;
  private boolean hide,ignore,rollback;
  private String value="";
  SixBoard(Store s){store=s;}
  void open(int id,int expect)throws Exception{
    row=id;claim=expect;hide=ignore=rollback=false;down=-1;
    load();reflow();
  }
  private void load()throws Exception {
    String s=store.get(row);
    version=s.isEmpty()?0:s.charAt(0)-48;value=s.isEmpty()?"":s.substring(1);
    if(version==1||version==2){
      // A different binding must never release the pending or published record.
      if(bind(row,value)!=claim||claim<=0){version=4;value="";}
    }else SixFlow.need((version==0||version==3)&&value.isEmpty());
  }
  private int buttons(){return version==0?SIZES[value.length()/2]:0;}
  private void reflow(){
    Random r=new Random(141373L+16717L*row+89L*(epoch++));
    int n=buttons(),cols=n==100?10:n==16?4:n==10?5:2,rows=Math.max(1,n/cols);
    int[] q=new int[n];
    for(int i=0;i<n;i++){int a=r.nextInt(i+1);q[i]=q[a];q[a]=i;}
    for(int i=0;i<n;i++){
      int w=410/cols,h=350/rows;
      int[] k=tiles[q[i]];
      k[0]=11+(i%cols)*w+r.nextInt(3);k[1]=176+(i/cols)*h+r.nextInt(3);
      k[2]=w-5;k[3]=h-5;
    }
    int off=r.nextInt(2);
    for(int i=0;i<2;i++){
      int[] k=tiles[100+i];
      k[0]=24+((off+i)%2)*197+r.nextInt(13);k[1]=548+r.nextInt(11);
      k[2]=166;k[3]=48;
    }
  }
  void cover(boolean y){hide=y;}
  void drop(){ignore=true;}
  void roll(){rollback=true;}
  private int at(int x,int y){
    if(row<0||hide)return -1;
    for(int i=0;i<102;i++){
      if(i>=buttons()&&i<100)continue;
      int[] k=tiles[i];
      if(x>=k[0]&&x<k[0]+k[2]&&y>=k[1]&&y<k[1]+k[3])return i;
    }
    return -1;
  }
  void press(int x,int y){down=at(x,y);}
  void release(int x,int y)throws Exception{
    int now=at(x,y),was=down;down=-1;
    if(now<0||now!=was)return;
    if(ignore)ignore=false;
    else if(now<100)value+=encode(now);
    else if(now==100){
      if(version<=1&&claim>0&&claim==bind(row,value)){
        store.change(row,value,version,false);
        load();
      }
    }else if(version==0)value="";
    else if(version==2){
      store.change(row,value,2,rollback);rollback=false;
      load();
    }
    reflow();
  }
  private static int ink(int v){
    return ((48+40*(v/20))<<16)|((48+40*((v/4)%5))<<8)|(49+52*(v%4));
  }
  private static final String[] LABELS={"blps","bgrw","abiw","abcdefghijklmnopqrstuvxyz","123456789z","anps"};
  private static String name(int j,int v){
    if(j==0)return ""+LABELS[0].charAt(v/4)+"/"+LABELS[1].charAt(v%4);
    if(j==1)return ""+LABELS[2].charAt(v/25)+"/"+LABELS[3].charAt(v%25);
    return ""+LABELS[j+2].charAt(v);
  }
  void draw(Ink c){
    int fg=0xebeff5;
    c.box(0,0,432,620,0,0x091527);
    if(row<0)return;
    String[] state={"Draft","Pending","Saved","Cleared","Blocked"};
    int[] stamp={0xe52439,0x15e5ab,0xf8d317,0x49afff,0x9f23ed};
    c.text("Six slots",74,34,21,fg);
    c.text(state[version],295,34,18,fg);
    c.box(372,14,35,23,4,stamp[version]);
    String[] groups={"Action/color","Link/letter","Number","Adverb"};
    int filled=(version==0||version==2)?value.length()/2:0;
    for(int i=0;i<4;i++){
      int x=60+104*i,k=i<filled?parse(value,i):-1;
      c.text(groups[i],x,70,13,fg);
      c.box(x-34,81,68,46,5,k>=0?ink(k):0x172739);
      if(k>=0)c.text(name(i,k),x,147,17,fg);
    }
    int n=buttons();
    for(int i=0;i<n;i++){
      int[] k=tiles[i];
      c.box(k[0],k[1],k[2],k[3],3,hide&&i==0?0x101b2b:ink(i));
      if(!hide||i!=0){
        int v=ink(i),light=((((v>>16)&255)*3+((v>>8)&255)*6+(v&255))>=1240)?0x090916:0xffffff;
        c.text(name(filled,i),k[0]+k[2]/2,k[1]+k[3]/2+4,n==100?12:18,light);
      }
    }
    if(n==0)c.text(version==1?"Awaiting review":state[version],216,353,22,fg);
    for(int i=0;i<2;i++){
      int[] k=tiles[100+i];
      c.box(k[0],k[1],k[2],k[3],9,i==0?0x0b9ff2:0xfa622a);
      c.text(i==0?(version==1?"Confirm":"Stage"):"Undo",k[0]+k[2]/2,k[1]+k[3]/2+6,19,0x090a10);
    }
  }
}
