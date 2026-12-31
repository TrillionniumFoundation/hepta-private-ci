package org.hepta.chromaread;
import java.io.*;
import java.security.MessageDigest;

/** Actions come only from agreement of the four decoded modalities. */
final class PanelFlow {
  interface Surface {
    void open(int id,int length,int commitment)throws Exception;
    int[] capture()throws Exception;
    void tap(int x,int y)throws Exception;
    void cover(boolean yes)throws Exception;
    void drop()throws Exception;
    void roll()throws Exception;
  }
  static String hex(byte[] x){
    StringBuilder b=new StringBuilder();
    for(byte t:x)b.append(Integer.toHexString(256|(t&255)).substring(1));
    return b.toString();
  }
  static String hash(byte[] x)throws Exception{return hex(MessageDigest.getInstance("SHA-256").digest(x));}
  static final class Job {
    final String value;
    final int claim;
    final char verdict;
    Job(String observed,int stamp,boolean same){
      value=observed;claim=stamp;
      verdict=!same?'X':PaletteBoard.fold(observed)!=stamp?'O':'A';
    }
  }
  static Job[] propose(String decoded,InputStream input)throws Exception{
    DataInputStream ledger=new DataInputStream(input);
    Grid.need(ledger.readLong()==0x474143547630310aL);
    int count=ledger.readInt(),pos=0;Grid.need(count>0&&count<=32);
    Job[] batch=new Job[count];
    for(int id=0;id<count;id++){
      int n=ledger.readUnsignedByte(),claim=ledger.readInt();
      Grid.need((n==4||n==5)&&pos+4*n<=decoded.length()&&claim>0&&claim<(1<<24));
      StringBuilder text=new StringBuilder();
      boolean same=true;
      for(int j=0;j<n;j++,pos+=4){
        char k=decoded.charAt(pos);
        if(k<'0'||k>'3')same=false;
        for(int m=1;m<4;m++)if(k!=decoded.charAt(pos+m))same=false;
        text.append(k);
      }
      batch[id]=new Job(text.toString(),claim,same);
    }
    Grid.need(ledger.read()==-1&&pos==decoded.length());
    return batch;
  }
  final Surface surface;
  final PanelSight sight=new PanelSight();
  int shots,touches,fresh,reflows,blocked,incorrect,denied,retry,saves,rollbacks,undos,stale,refused;
  private PanelSight.View previous=null;
  PanelFlow(Surface s){surface=s;}
  PanelSight.View inspect()throws Exception{
    PanelSight.View out=sight.scan(surface.capture());shots++;
    return out;
  }
  PanelSight.View see(String expected,int stage)throws Exception{
    PanelSight.View s=inspect();
    Grid.need(s.complete()&&s.state==stage&&s.value.equals(expected));
    if(previous!=null){
      boolean different=false;
      for(int i=0;i<6;i++)
        if(previous.btn[i].x!=s.btn[i].x||previous.btn[i].y!=s.btn[i].y)different=true;
      if(different)reflows++;
    }
    previous=s;
    return s;
  }
  private void press(int key,String before,int version)throws Exception{
    // Every single touch consumes a NEW pixel observation. Nothing calls a layout getter.
    PanelSight.View current=see(before,version);
    PanelSight.Hit hit=current.btn[key];
    Grid.need(hit!=null&&hit.kind==key);
    fresh++;
    surface.tap(hit.x,hit.y);touches++;
  }
  private void fill(String target)throws Exception{
    for(int i=0;i<target.length();i++)press(target.charAt(i)-48,target.substring(0,i),0);
  }
  static String corrupt(String v){
    for(int i=1;i<v.length();i++)if(v.charAt(i-1)!=v.charAt(i))
      return v.substring(0,i-1)+v.charAt(i)+v.charAt(i-1)+v.substring(i+1);
    return (char)(48+(v.charAt(0)-47)%4)+v.substring(1);
  }
  private void ingest(String v)throws Exception{
    surface.cover(true);
    Grid.need(!inspect().complete());blocked++;
    surface.cover(false);
    // An unsaved test of out-of-order touches. The panel must reject a real Save.
    String wrong=corrupt(v);
    Grid.need(!wrong.equals(v));
    fill(wrong);
    PanelSight.View mismatch=see(wrong,0);
    Grid.need(!mismatch.value.equals(v));incorrect++;
    press(4,wrong,0);
    see(wrong,0);denied++;
    press(5,wrong,0);
    see("",0);
    // A controlled missing touch. Retry only after the fresh frame still shows empty.
    surface.drop();
    press(v.charAt(0)-48,"",0);
    see("",0);retry++;
    fill(v);
    press(4,v,0);
    see(v,1);saves++;
  }
  String run(String stage,Job[] batch)throws Exception{
    StringBuilder verdicts=new StringBuilder();
    Grid.need(stage.equals("ingest")||stage.equals("interrupt")||stage.equals("undo")||stage.equals("read"));
    for(int i=0;i<batch.length;i++){
      Job j=batch[i];
      verdicts.append(j.verdict);
      previous=null;
      surface.open(i,j.value.length(),j.claim);
      if(j.verdict!='A'){see("",0);refused++;continue;}
      String v=j.value;
      switch(stage){
        case "ingest":ingest(v);break;
        case "interrupt":surface.roll();press(5,v,1);see(v,1);rollbacks++;break;
        case "undo":press(5,v,1);see("",2);undos++;
                    press(5,"",2);see("",2);stale++;break;
        case "read":see("",2);break;
        default:throw new IllegalArgumentException();
      }
    }
    Grid.need(fresh==touches&&reflows==touches);
    return verdicts.toString();
  }
  String stats(){
    return shots+"_"+touches+"_"+fresh+"_"+reflows+"_"+blocked+"_"+incorrect+"_"+denied+"_"+retry
      +"_"+saves+"_"+rollbacks+"_"+undos+"_"+stale+"_"+refused;
  }
}
