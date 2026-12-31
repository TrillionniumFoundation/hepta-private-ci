package org.hepta.sixpanel;
import java.io.*;
import java.security.MessageDigest;
final class SixFlow {
  static void need(boolean b){if(!b)throw new IllegalStateException("consumer invariant");}
  interface Surface {
    void open(int id,int claim)throws Exception;
    int[] capture()throws Exception;
    void tap(int x,int y)throws Exception;
    void cover(boolean yes)throws Exception;
    void drop()throws Exception;
    void roll()throws Exception;
  }
  static final class Job {
    final String word;
    final int claim;
    final int verdict;
    Job(String s,int c,int v){word=s;claim=c;verdict=v;}
  }
  static String hex(byte[] raw){
    StringBuilder b=new StringBuilder();for(byte x:raw)b.append(Integer.toHexString(256|(x&255)).substring(1));
    return b.toString();
  }
  static String hash(byte[] raw)throws Exception{return hex(MessageDigest.getInstance("SHA-256").digest(raw));}
  static Job[] decode(InputStream data,InputStream ledger)throws Exception{
    DataInputStream raw=new DataInputStream(data),order=new DataInputStream(ledger);
    need(raw.readLong()==0x534958504b30310aL&&order.readLong()==0x5349584f5230310aL);
    int n=raw.readInt();need(n==order.readInt()&&n>6&&n<=4096);
    Job[] batch=new Job[n];
    int[] sizes={4,4,4,25,10,4};
    for(int i=0;i<n;i++){
      int claim=order.readInt(),v=i+1;
      int[] x=new int[6];boolean valid=true;
      for(int k=0;k<6;k++){
        x[k]=raw.readByte();
        if(x[k]<0||x[k]>=sizes[k])valid=false;
        v=v*sizes[k]+x[k];
      }
      int kind=!valid?1:(v!=claim?2:0);
      String word=kind!=0?"":SixBoard.encode(4*x[0]+x[1])+SixBoard.encode(25*x[2]+x[3])+
              SixBoard.encode(x[4])+SixBoard.encode(x[5]);
      batch[i]=new Job(word,claim,kind);
    }
    need(raw.read()==-1&&order.read()==-1);
    return batch;
  }
  final Surface screen;
  final SixSight sight=new SixSight();
  int shots,touches,staged,confirmed,aborted,undone,bad,mismatch,covered,wrong,retry,stale,duplicate;
  StringBuilder seen=new StringBuilder();
  SixFlow(Surface app){screen=app;}
  SixSight.View look()throws Exception{shots++;return sight.scan(screen.capture());}
  SixSight.View see(String expected,int version)throws Exception{
    SixSight.View view=look();
    need(view.complete()&&view.state==version&&view.word.equals(expected));return view;
  }
  void press(int key,String expected,int version)throws Exception{
    SixSight.Hit hit=see(expected,version).btn[key];
    need(hit!=null&&hit.key==key);
    screen.tap(hit.x,hit.y);touches++;
  }
  private void set(String x)throws Exception{
    for(int j=0;j<4;j++)press(SixBoard.parse(x,j),x.substring(0,2*j),0);
  }
  private void tests(String seq)throws Exception{
    screen.cover(true);need(!look().complete());covered++;screen.cover(false);
    String wrongOrder=SixBoard.encode((SixBoard.parse(seq,0)+1)%16)+seq.substring(2);
    set(wrongOrder);
    press(100,wrongOrder,0);
    press(101,wrongOrder,0);wrong++;
    screen.drop();
    press(SixBoard.parse(seq,0),"",0);retry++;
  }
  static boolean phase(String s){
    return "ingest".equals(s)||"resolve".equals(s)||"interrupt".equals(s)||"undo".equals(s)||"read".equals(s);
  }
  void run(String phase,Job[] jobs)throws Exception{
    need(phase(phase));boolean first=true;
    for(int i=0;i<jobs.length;i++){
      Job job=jobs[i];
      String x=job.word;
      int state=0;String value="";
      screen.open(i,job.claim);
      if(job.verdict==1)bad++;
      else if(job.verdict==2)mismatch++;
      else{
        switch(phase){
          case "ingest":
            if(first)tests(x);
            set(x);press(100,x,0);state=1;staged++;break;
          case "resolve":
            if(first){
              screen.open(i,job.claim+1);
              press(100,"",4);see("",4);stale++;
              screen.open(i,job.claim);
            }
            press(100,"",1);state=2;value=x;confirmed++;break;
          case "interrupt":
            screen.roll();press(101,x,2);state=2;value=x;aborted++;break;
          case "undo":
            press(101,x,2);state=3;undone++;
            if(first){press(101,"",3);duplicate++;}
            break;
          case "read":
            state=3;
            if(first){press(100,"",3);stale++;}
            break;
          default:throw new IllegalStateException();
        }
        first=false;
      }
      SixSight.View observation=see(value,state);
      seen.append(observation.word.isEmpty()?"--------":observation.word);
    }
    need(!first);
  }
  String stats(){
    return shots+"_"+touches+"_"+staged+"_"+confirmed+"_"+aborted+"_"+undone+"_"+bad+"_"+mismatch
      +"_"+covered+"_"+wrong+"_"+retry+"_"+stale+"_"+duplicate;
  }
}
