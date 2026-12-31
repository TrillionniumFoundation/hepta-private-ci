package org.hepta.dishpanel;
import java.util.Random;

final class DishBoard {
  interface Store {
    String get(int id)throws Exception;
    void change(int id,String seq,int before,boolean rollback)throws Exception;
  }
  interface Ink {
    void box(int x,int y,int w,int h,int round,int rgb);
    void text(String s,int x,int y,int size,int rgb);
  }
  static final String[] LABELS={"COUNT","SIZE","TOPPING","STYLE","AMOUNT","DRINK","PACK","VOLUME","OMIT","SAVE","CLEAR","UNDO"};
  static int bind(int id,String value){return id>=0&&id<216&&value.matches("[A-I][A-Z]{1,8}")?1:-1;}
  final Store store;
  final int[] slots=new int[12];
  int id=-1,pick=-1,state=-1,down=-1;
  String focus;
  boolean covered,rollback;
  DishBoard(Store s){store=s;}
  void read()throws Exception{
    String s=store.get(id);
    state=s.isEmpty()?0:s.charAt(0)-48;
    DishFlow.need(state>=0&&state<=3);
    if(state==1||state==2){
      DishFlow.need(bind(id,s.substring(1))==1&&s.substring(2).equals(focus));
      pick=s.charAt(1)-65;
    }else{DishFlow.need(s.equals(state==0?"":"3"));pick=-1;}
  }
  void open(int i,String word)throws Exception{
    DishFlow.need(i>=0&&i<216&&!rollback&&word.matches("[A-Z]{1,8}"));
    focus=word;id=i;read();covered=false;down=-1;
    Random r=new Random(7919*(i%54+1)+104729*state);
    for(int j=0;j<12;j++){int k=r.nextInt(j+1);slots[j]=slots[k];slots[k]=j;}
  }
  void roll(){DishFlow.need(state==2);rollback=true;}
  void cover(boolean yes){covered=yes;}
  void drop(){if(state==0)pick=-1;}
  int hit(int x,int y){
    if(covered||id<0)return -1;
    for(int i=0;i<12;i++){
      int x0=18+(i%3)*134,y0=202+(i/3)*93;
      if(x>=x0&&x<x0+126&&y>=y0&&y<y0+80)return slots[i];
    }
    return -1;
  }
  void press(int x,int y){down=hit(x,y);}
  void release(int x,int y)throws Exception{
    int p=hit(x,y),old=down;down=-1;
    if(p<0||p!=old||covered)return;
    if(p<9&&state==0){pick=p;return;}
    if(p==10&&state==0){pick=-1;return;}
    if(pick<0||!((p==9&&state<2)||(p==11&&state==2)))return;
    String seq=Character.toString((char)(65+pick))+focus;
    store.change(id,seq,state,rollback);rollback=false;
    read();
  }
  void stripe(Ink a,int px,int py,int v,int bits){
    for(int i=0;i<bits;i++)
      a.box(px+10*i,py,8,10,1,(v&(1<<i))!=0?0x6ce1c0:0x294058);
  }
  void draw(Ink a){
    a.box(0,0,432,620,0,0x0b1726);
    if(id<0||covered)return;
    a.text("HEPTA   /   LOCAL DRAFT   "+(id+1),216,33,17,0x6ce1c0);
    a.text(focus,216,76,34,0xffffff);
    String s=new String[]{"OPEN","STAGED","DRAFT","REMOVED"}[state];
    a.text(s+"    "+(pick<0?"-":LABELS[pick]),216,108,20,0xaec9df);
    stripe(a,30,125,197,8);stripe(a,125,125,id,8);
    stripe(a,220,125,state,2);stripe(a,255,125,pick+1,4);stripe(a,318,125,89,8);
    for(int i=0;i<8;i++)stripe(a,16+i*50,156,i<focus.length()?focus.charAt(i)-64:0,5);
    for(int i=0;i<12;i++){
      int k=slots[i],x=18+(i%3)*134,y=202+(i/3)*93;
      a.box(x,y,126,80,10,k==pick?0x176d62:k>=9?0x44405e:0x21364b);
      stripe(a,x+20,y+13,0xa0+k,8);
      a.text(LABELS[k],x+63,y+55,19,0xf4fafb);
    }
    a.text("Private preview only",216,599,16,0xaec9df);
  }
}
