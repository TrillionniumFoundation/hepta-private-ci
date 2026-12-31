package org.hepta.dishpanel;
import java.io.*;
import java.security.MessageDigest;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import org.json.*;

final class DishFlow {
  static void need(boolean b){if(!b)throw new IllegalStateException("local assertion");}
  interface Surface {
    void open(int id,String focus)throws Exception;
    int[] capture()throws Exception;
    void tap(int x,int y)throws Exception;
    void cover(boolean yes)throws Exception;
    void drop()throws Exception;
    void roll()throws Exception;
  }
  static String hex(byte[] raw){
    StringBuilder b=new StringBuilder();for(byte x:raw)b.append(Integer.toHexString(256|(x&255)).substring(1));
    return b.toString();
  }
  static String hash(byte[] raw)throws Exception{return hex(MessageDigest.getInstance("SHA-256").digest(raw));}
  static final class Job {
    final int id,pick;
    final String focus,stream;
    Job(int i,String f,int p,String t){id=i;focus=f;pick=p;stream=t;}
    String value(){return pick<0?"":Character.toString((char)(65+pick))+focus;}
  }
  static final int[] ROLES={1,2,4,5,6,7,8,9,10};
  static int index(int code){for(int i=0;i<9;i++)if(ROLES[i]==code)return i;return -1;}
  static int rotate(int r){int k=index(r);return k<0?r:ROLES[(k+1)%9];}
  static int move(int mask){
    int z=0;for(int i=0;i<16;i++)if((mask&(1<<i))!=0)z|=1<<rotate(i);
    return z;
  }
  static String key(String... words){
    StringBuilder b=new StringBuilder();
    for(String s:words)b.append(s).append('|');
    return b.toString();
  }
  static final class Port {
    HashMap<String,Integer> known=new HashMap<>(),edits=new HashMap<>(),narrow=new HashMap<>();
    HashMap<String,int[]> coarse=new HashMap<>();
    int[] packed=new int[512];
    double[][] coef=new double[2][5];
    final HashMap<Long,Integer> witness=new HashMap<>();
    final boolean supported;
    Port(JSONObject data)throws Exception{
      supported="A".equals(data.optString("source",""));
      JSONArray rows=data.getJSONObject("witness").getJSONArray("rows");
      need(rows.length()==113);
      long previous=0;
      for(int i=0;i<rows.length();i++){
        long key=rows.getJSONArray(i).getLong(0);
        int r=rows.getJSONArray(i).getInt(1);
        need(key>previous&&key<(1L<<40)&&index(r)>=0);
        previous=key;witness.put(key,r);
      }
      known.put("three",1);known.put("large",2);known.put("pizzas",3);
      known.put("olives",4);known.put("thin",5);known.put("extra",6);
      known.put("water",7);known.put("bottles",8);known.put("one liter",9);known.put("without",10);
      byte[] table=Base64.getDecoder().decode(data.getString("readout"));
      need(table.length==1024);
      for(int j=0;j<512;j++)packed[j]=(table[2*j]&255)*256+(table[2*j+1]&255);
      for(int i=0;i<2;i++)for(int j=0;j<5;j++)
        coef[i][j]=data.getJSONArray("renew").getJSONArray(i).getDouble(j);
      JSONObject w=data.getJSONObject("weights");
      ByteBuffer raw=ByteBuffer.wrap(Base64.getDecoder().decode(w.getString("f32le"))).order(ByteOrder.LITTLE_ENDIAN);
      JSONArray words=w.getJSONArray("words");need(words.length()==50);
      for(int i=0;i<words.length();i++){
        String s=words.getString(i);
        need(!known.containsKey(s)&&!edits.containsKey(s)&&s.matches("[a-z]+"));
        int role=0;
        for(int j=0;j<4;j++){float v=raw.getFloat();need(Math.abs(v)==1);role=2*role+(v>0?1:0);}
        need(index(role)>=0);edits.put(s,role);
      }
      need(!raw.hasRemaining());
      for(int u=0;u<2;u++){
        JSONArray x=w.getJSONArray("masks").getJSONArray(u);
        for(int j=0;j<x.length();j++){
          JSONArray pair=x.getJSONArray(j),args=pair.getJSONArray(0);
          String[] a=new String[args.length()];
          for(int k=0;k<a.length;k++){a[k]=args.get(k).toString();need(!a[k].contains("|"));}
          if(u==0){
            JSONArray v=pair.getJSONArray(1);need(coarse.put(key(a),new int[]{v.getInt(0),v.getInt(1)})==null);
          }else need(narrow.put(key(a),pair.getInt(1))==null);
        }
      }
      need(coarse.size()==626&&narrow.size()==38);
    }
    String atom(ArrayList<String> x,int i){return i<0?"-1":i>=x.size()?"-2":x.get(i);}
    int lexical(ArrayList<String> x,int i,boolean rotateBoth){
      String b=x.get(i);
      Integer row=edits.get(b);
      if(row==null)return 0;
      String left=atom(x,i-1),right=atom(x,i+1);
      int[] pair=coarse.get(key(left,right));if(pair==null)return 0;
      int mask=pair[0],rich=pair[1];
      Integer u=narrow.get(key("1",atom(x,i-2),left,right));
      Integer v=narrow.get(key("2",left,right,atom(x,i+2)));
      if(rotateBoth){row=rotate(row);mask=move(mask);rich=move(rich);}
      if(u!=null)mask&=rotateBoth?move(u):u;
      if(v!=null)mask&=rotateBoth?move(v):v;
      return mask==(1<<row)&&(mask&rich)!=0?row:0;
    }
    // Two bounded similarity pulses followed by a projection onto packed signs.
    static int hit(int i,int word,int width){
      int dot=width-2*Integer.bitCount(i^word);
      double unit=Math.min(1.,Math.max(0.,8.*(dot/(double)width-.8)));
      need(unit==0.||unit==1.);
      return (int)unit;
    }
    int step(int address,double[] b,double[] a){
      int row=0,count=0;
      for(int i=0;i<16;i++)for(int j=0;j<32;j++){
        int pulse=hit(i,address>>5,4)*hit(j,address&31,5);
        count+=pulse;row+=pulse*packed[i*32+j];
      }
      need(count==1);
      int output=0;
      for(int i=0;i<16;i++){
        int bin=(row>>(15-i))&1;
        double[] k=coef[bin];
        b[i]=k[0]*b[i]+k[1]*a[i]+k[2];
        a[i]=k[3]*a[i]+k[4];
        double score=16.*(b[i]-5./12.);
        need(Math.abs(score)>.20264&&Math.abs(score)<10.);
        output=2*output+(score>0?1:0);
      }
      need(output==row);
      return output;
    }
    Job infer(int id,JSONObject input)throws Exception{
      String focus=input.getString("focus");
      String[] words=input.getString("text").split(" ");
      need(words.length>=2&&words.length<=160&&focus.matches("[a-z]{1,8}"));
      int pos=-1;
      ArrayList<Integer> codes=new ArrayList<>(),lens=new ArrayList<>();
      ArrayList<String> context=new ArrayList<>();
      for(int k=0;k<words.length;k++){
        need(words[k].matches("[a-z]+"));
        if(focus.equals(words[k])){need(pos<0);pos=k;}
      }
      need(pos>=0);
      for(int k=0;k<words.length;){
        int n=1;String token=words[k];
        if(k+1<words.length&&known.containsKey(token+" "+words[k+1])){
          token+=" "+words[k+1];n=2;
        }
        int c=known.containsKey(token)?known.get(token):0;
        codes.add(c);lens.add(n);context.add(c==0?token:Integer.toString(c));k+=n;
      }
      int epoch=id/54;
      if(epoch==1||epoch==3)for(int i=0;i<codes.size();i++)
        if(codes.get(i)==0)codes.set(i,lexical(context,i,epoch==3));
      codes.add(15);lens.add(0);
      int state=0,used=0,target=-1;
      double[] b=new double[16],a=new double[16];
      Arrays.fill(b,.5);Arrays.fill(a,.5);
      int[] z=new int[codes.size()];
      StringBuilder stream=new StringBuilder();
      for(int j=0;j<z.length;j++){
        int code=codes.get(j),n=lens.get(j);
        z[j]=step(16*state+code,b,a);
        state=z[j]>>11;
        int op=(z[j]>>8)&7;
        need(1<=op&&op<=6&&(op==4)==(j+1==z.length));
        if(used<=pos&&pos<used+n)target=j;
        stream.append(code).append(',').append(z[j]).append(',').append(n).append('/');
        used+=n;
      }
      need(state==30&&used==words.length&&target>=0);
      int s=codes.get(target),op=(z[target]>>8)&7;
      int pick=index(s);
      if(op!=2&&op!=3&&op!=5&&op!=6)pick=-1;
      if(s==10?(z[target+1]&1)==0:((z[target]>>4)&15)!=s)pick=-1;
      long address=0;
      for(int j=0;j<focus.length();j++)address=32L*address+focus.charAt(j)-96;
      Integer guard=witness.get(address);
      if(!supported||guard==null||pick<0||ROLES[pick]!=guard.intValue())pick=-1;
      return new Job(id,focus.toUpperCase(Locale.ROOT),pick,stream.toString());
    }
  }
  static Job[] decode(InputStream data,InputStream ledger)throws Exception{
    ByteArrayOutputStream bytes=new ByteArrayOutputStream();
    byte[] chunk=new byte[4096];int n;
    while((n=data.read(chunk))!=-1){bytes.write(chunk,0,n);need(bytes.size()<=32768);}
    byte[] raw=bytes.toByteArray();
    need(hash(raw).equals("03b297687272f83e8742348b4db85c99666290ba26c016d42c271426aec77b4b"));
    JSONObject doc=new JSONObject(new String(raw,StandardCharsets.US_ASCII));
    Port p=new Port(doc);JSONArray rows=doc.getJSONArray("inputs");need(rows.length()==54);
    Job[] jobs=new Job[216];byte[] index=new byte[216];
    new DataInputStream(ledger).readFully(index);
    need(ledger.read()==-1&&hash(index).equals("9186fe20018773df8e0edc59080fb9ea59253c346b75efbe8807f85af5848f69"));
    boolean[] seen=new boolean[216];
    for(int j=0;j<216;j++){
      int id=index[j]&255;
      need(id<216&&!seen[id]);seen[id]=true;
      jobs[j]=p.infer(id,rows.getJSONObject(id%54));
    }
    return jobs;
  }
  static final String[] PHASES={"ingest","resolve","interrupt","undo","read"};
  static boolean phase(String s){return Arrays.asList(PHASES).contains(s);}
  private final Surface screen;
  private final DishSight reader=new DishSight();
  private final String[] receipts=new String[216];
  int staged,confirmed,aborted,undone,touches,shots,blank,occluded,corrected;
  DishFlow(Surface s){screen=s;}
  DishSight.View check(Job job,int version,int selected)throws Exception{
    shots++;DishSight.View v=reader.decode(screen.capture());
    need(v!=null&&v.id==job.id&&v.state==version&&v.focus.equals(job.focus)&&v.pick==selected);
    return v;
  }
  void tap(DishSight.View v,int index)throws Exception{
    int[] t=v.buttons[index];need(t!=null);screen.tap(t[0],t[1]);touches++;
  }
  void run(String stage,Job[] batch)throws Exception{
    int phase=Arrays.asList(PHASES).indexOf(stage);
    need(phase>=0);
    int start=new int[]{0,1,2,2,3}[phase];
    int finish=new int[]{1,2,2,3,3}[phase];
    for(Job job:batch){
      screen.open(job.id,job.focus);
      int r=job.pick;
      DishSight.View v=check(job,r<0?0:start,start==1||start==2?r:-1);
      if(phase==0&&job.id%27==0){
        screen.cover(true);shots++;need(reader.decode(screen.capture())==null);occluded++;
        screen.cover(false);v=check(job,0,-1);
      }
      if(r<0){blank++;}
      else if(phase==0){
        if(corrected<8){
          int wrong=(r+1)%9;tap(v,wrong);v=check(job,0,wrong);need(v.pick!=r);
          tap(v,10);v=check(job,0,-1);corrected++;
        }
        tap(v,r);v=check(job,0,r);
        tap(v,9);v=check(job,1,r);staged++;
      }else if(phase==1){
        tap(v,9);v=check(job,2,r);confirmed++;
      }else if(phase==2){
        screen.roll();tap(v,11);v=check(job,2,r);aborted++;
      }else if(phase==3){
        tap(v,11);v=check(job,3,-1);undone++;
      }
      need(v.state==(r<0?0:finish));
      String pick=v.pick<0?"":Character.toString((char)(65+v.pick))+v.focus;
      receipts[job.id]=job.id+"|"+job.stream+"|"+job.value()+"|"+v.state+"|"+pick+"\n";
    }
  }
  String receipt()throws Exception{
    MessageDigest h=MessageDigest.getInstance("SHA-256");
    for(String x:receipts)h.update(x.getBytes(StandardCharsets.US_ASCII));
    return hex(h.digest());
  }
  String stats(){
    return shots+"_"+touches+"_"+staged+"_"+confirmed+"_"+aborted+"_"+undone+"_"+blank+"_"+occluded+"_"+corrected;
  }
}
