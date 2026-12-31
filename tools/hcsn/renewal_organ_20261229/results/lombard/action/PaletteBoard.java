package org.hepta.chromaread;
import java.util.Random;

/** Pure application model. No camera/screen observers can request its layout. */
final class PaletteBoard {
  interface Store {
    String get(int id)throws Exception; // empty, 1 + sequence, or 2
    void commit(int id,String value)throws Exception;
    void undo(int id,String value,boolean rollback)throws Exception;
  }
  interface Ink {
    void box(int x,int y,int width,int height,int radius,int rgb);
    void text(String value,int x,int y,int size,int rgb);
  }
  private final Store store;
  private final int[] colors={0x386df4,0x27c98e,0xef405a,0xeaf3fe,0xefad31,0x9a68e0};
  private final String[] labels={"Blue","Green","Red","White","Save","Undo"};
  private final int[][] tiles=new int[6][4];
  private int id=-1,state,mask=-1,down=-1;
  private String seq="";
  private boolean ignore,rollback;
  private int version,required,claim,taps;
  PaletteBoard(Store data){store=data;}
  static int fold(String s){
    if(s.length()<4||s.length()>5)return -1;
    long value=0;
    for(int k=0;k<s.length();k++){
      int q=s.charAt(k)-48;
      if(q<0||q>3)return -1;
      long w=value+3L*(q*2+1)*(1<<21);
      if(w%4!=0)throw new IllegalStateException("fold");
      value=w/4;
    }
    return (int)value;
  }
  void open(int row,int length,int expected)throws Exception{
    id=row;mask=down=-1;ignore=rollback=false;required=length;claim=expected;
    refresh();reflow();
  }
  private void refresh()throws Exception{
    String record=store.get(id);
    version=record.isEmpty()?0:record.charAt(0)-48;
    seq=record.isEmpty()?"":record.substring(1);
    if(version==1)Grid.need(seq.length()==required&&fold(seq)==claim);
    else Grid.need((version==0||version==2)&&seq.isEmpty());
  }
  private void reflow(){
    Random rng=new Random(17197L+8713L*id+1571L*(state++)+101L*taps);
    int[] order={0,1,2,3,4,5};
    for(int i=5;i>0;i--){int j=rng.nextInt(i+1),h=order[i];order[i]=order[j];order[j]=h;}
    for(int k=0;k<6;k++){
      int[] r=tiles[order[k]];
      r[0]=24+(k%2)*196+rng.nextInt(12);r[1]=219+126*(k/2)+rng.nextInt(10);
      r[2]=151+rng.nextInt(18);r[3]=83+rng.nextInt(16);
    }
  }
  // These three switches are explicit negative fixtures, never coordinate queries.
  void cover(boolean yes){mask=yes?1:-1;}
  void drop(){ignore=true;}
  void roll(){rollback=true;}
  private int at(int x,int y){
    if(id<0||mask>=0)return -1;
    for(int k=0;k<tiles.length;k++){
      int[] t=tiles[k];
      if(x>=t[0]&&x<t[0]+t[2]&&y>=t[1]&&y<t[1]+t[3])return k;
    }
    return -1;
  }
  void press(int x,int y){down=at(x,y);}
  void release(int x,int y)throws Exception{
    int k=at(x,y),was=down;down=-1;
    if(k<0||k!=was)return;
    taps++;
    if(ignore)ignore=false;
    else if(k<4){
      if(version==0&&seq.length()<required)seq+=(char)(48+k);
    }else if(k==4){
      // Independently refuse wrong order even if a controller tried to save it.
      if(version==0&&seq.length()==required&&fold(seq)==claim){store.commit(id,seq);refresh();}
    }else if(version==0)seq="";
    else if(version==1){store.undo(id,seq,rollback);rollback=false;refresh();}
    reflow();
  }
  void draw(Ink c){
    int bg=0x111c2b,fg=0xb9cada,muted=0x30445b;
    c.box(0,0,432,620,0,bg);
    c.text("Color sequence",133,51,26,fg);
    if(id<0)return;
    c.text(version==0?"Draft":version==1?"Saved":"Cleared",331,49,17,fg);
    if(version!=0)c.box(380,29,29,22,5,version==1?0xff7427:0x2acde3);
    c.box(18,80,396,99,13,0x19293c);
    for(int i=0;i<required;i++){
      int x=216+(2*i-required+1)*36;
      int k=i<seq.length()?seq.charAt(i)-48:-1;
      c.box(x-24,98,48,48,7,k<0?muted:colors[k]);
      c.text(Integer.toString(i+1),x,169,14,fg);
    }
    c.text("Choose in order",216,207,17,fg);
    for(int i=0;i<6;i++){
      int[] a=tiles[i];int x=a[0],y=a[1],w=a[2],h=a[3];
      c.box(x,y,w,h,14,i==mask?muted:colors[i]);
      if(i!=mask)c.text(labels[i],x+w/2,y+h/2+7,22,0x091523);
    }
    c.text("Local draft",216,599,14,fg);
  }
}
