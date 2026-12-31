package org.hepta.pixels;

import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.regex.*;
import java.util.zip.Inflater;
import java.security.MessageDigest;

/** Readout of two projected fields, with no HIA completion strings or expected answers. */
public strictfp final class Epc {
  static void need(boolean ok){if(!ok)throw new IllegalArgumentException();}
  static String hex(MessageDigest m){
    StringBuilder b=new StringBuilder();
    for(byte x:m.digest())b.append(Integer.toHexString(256+(x&255)).substring(1));
    return b.toString();
  }
  static void u64(MessageDigest m,long v){
    for(int i=0;i<8;i++){m.update((byte)v);v>>>=8;}
  }
  static final String[] PIN={"7543151dcce1579e1653190bc2a8b18ca87327e168aa2dfaadd7518ca1c3b3c0","aa4e5dc4e452437da9aea997c28a97b55f6270ff5788ae2408ceb9d3eacbddbe","2144937796d92a1a3a5a915357ecd425cb9c9a0487a7fb5e7c2936c94cf9e15d","9ab689270988a448d106fbd97abd4f4c1d83603d0e2d83d7974e925632d98e0c","ac704951cb961218ef46702deb341f418bf851c87b7140786a5a1ce543cc2a12","decace5a9f84271e0b79a4c647eab705fb7baf6dff4c0cc7d5c1a269205a55a6"};
  final float[] eq=new float[2],alpha=new float[2],beta=new float[2];
  final float r;
  final Map<Long,Integer> roles=new HashMap<>();
  final Map<String,Program> methods=new HashMap<>();
  final Program[] programs=new Program[6];
  final Map<Long,Integer>[][] next;
  final String field;
  final StringBuilder stats=new StringBuilder();
  static int octet(byte x){return x&255;}
  static float exp(float x){return (float)StrictMath.exp(x);}
  @SuppressWarnings({"unchecked","rawtypes"})
  Epc(InputStream src)throws Exception{
    byte[] buf=new byte[953];
    new DataInputStream(src).readFully(buf);
    need(src.read()==-1);
    MessageDigest hash=MessageDigest.getInstance("SHA-256");
    hash.update(buf);
    field=hex(hash);
    ByteBuffer p=ByteBuffer.wrap(buf).order(ByteOrder.LITTLE_ENDIAN);
    need(p.getInt()==0x32595453);
    float h=p.getFloat(),g=p.getFloat(),d=p.getFloat(),s=p.getFloat();
    r=p.getFloat();need(r>0f&&r<.5f&&p.get()==8);
    for(int bit=0;bit<2;bit++){
      int sign=1-2*bit;
      float x=h+g*sign,logit=d+s*sign,q=exp(-Math.abs(logit));
      float dt=.05f+.95f*((logit<0?q:1f)/(1f+q));
      float u=.825f-x,y=Math.max(u,0f),e=exp(-y);
      float f=u>=0?(.625f+.5f*y)*(e*e):1f-.375f*exp(2f*Math.min(u,0f));
      float lambda=.5f+f;
      eq[bit]=.5f/lambda;
      alpha[bit]=exp(-lambda*dt);
      beta[bit]=-(float)StrictMath.expm1(-lambda*dt)*eq[bit];
      need(Math.abs(alpha[bit]-r)<.00001f);
    }
    need(eq[0]<.5f&&eq[1]>.5f);
    p.position(388);
    need(p.getInt()==0x31435045&&p.getShort()==555&&p.getShort()==24&&p.getShort()==1096);
    int n=1096;
    byte[] raw=new byte[216+11*n+1];
    Inflater z=new Inflater();
    try{
      z.setInput(buf,398,555);
      need(z.inflate(raw)==raw.length-1&&z.finished()&&z.getRemaining()==0);
    }finally{z.end();}
    for(int j=0;j<216;j+=9){
      long key=ByteBuffer.wrap(raw,j,8).getLong();
      int role=octet(raw[j+8]);
      need(role<6&&roles.put(key,role)==null);
    }
    next=new Map[6][5];
    for(int i=0;i<6;i++)for(int j=0;j<5;j++)next[i][j]=new HashMap<>();
    int[] labels=new int[n];
    for(int i=0;i<n;i++){
      int b=216+i;
      int role=octet(raw[b]),step=octet(raw[b+n]);
      long key=0;
      for(int j=2;j<10;j++)key=(key<<8)|octet(raw[b+j*n]);
      int label=octet(raw[b+10*n]);
      need(label<128&&role<6&&step<5&&next[role][step].put(key,label)==null);
      labels[i]=label;
    }
    for(int c=0;c<128;c++)for(int id:labels){
      int v=c==id?127:-1;hash.update((byte)v);hash.update((byte)(v>>8));
    }
    stats.append(hex(hash));
    for(Map.Entry<Long,Integer> pair:roles.entrySet()){
      byte[] rawName=ByteBuffer.allocate(8).putLong(pair.getKey()).array();
      int start=0;
      while(start<8&&rawName[start]==0)start++;
      String name=new String(rawName,start,8-start,StandardCharsets.UTF_8);
      int i=role(name);
      need(i==pair.getValue());
      byte[] data=generate(i);
      hash.update(data);need(hex(hash).equals(PIN[i]));
      Program program=new Program(new String(data,StandardCharsets.US_ASCII));
      need(methods.put(name,program)==null);programs[i]=program;
    }
    need(methods.size()==24);
    for(Program m:programs)need(m!=null);
  }
  final class State {
    final float[] a=new float[8];
    int size;
    State(){Arrays.fill(a,.5f);}
    void push(int v){
      for(int k=0;k<8;k++){
        int bit=(v>>>k)&1;
        a[k]=a[k]*alpha[bit]+beta[bit];
      }
      size++;
    }
    long key(){
      long key=0;
      for(int k=0;k<8;k++){
        float v=(a[k]-eq[0])/(eq[1]-eq[0]);
        for(int j=0;j<Math.min(size,8);j++){
          int b=v>.5f?1:0;
          key|=(long)b<<(k+j*8);
          v=(v-b*(1-r))/r;
        }
      }
      return key;
    }
  }
  int role(String name){
    byte[] bytes=name.toLowerCase(Locale.ROOT).getBytes(StandardCharsets.UTF_8);
    need(bytes.length>0&&bytes.length<=8);
    State s=new State();
    for(byte x:bytes){need(x!=0);s.push(x);}
    Integer i=roles.get(s.key());need(i!=null);return i;
  }
  byte[] generate(int i){
    ByteArrayOutputStream out=new ByteArrayOutputStream();
    State s=new State();
    for(int k=0;k<256;k++){
      Integer label=next[i][k%5].get(s.key());
      need(label!=null);
      if(label==0)return out.toByteArray();
      out.write(label);s.push(label);
    }
    throw new IllegalArgumentException();
  }

  // Only instantiated on source strings whose complete digest has been checked above.
  static final class Program {
    static final List<String> OPS=Arrays.asList("int.add.checked","int.mul.checked",
        "compare.lt","compare.gt","select","int.sub.checked");
    static final Pattern LINE=Pattern.compile("  ([tmzv]):(u64|bool) = ([a-z.]+)\\(([xytzmv](?:,[xytzmv]){1,2})\\)");
    final int[][] code;
    static int reg(String s){
      int i="xytzmv".indexOf(s);
      need(s.length()==1&&i>=0);return i;
    }
    Program(String src){
      String[] lines=src.split("\n",-1);
      int n=lines.length-7;
      need(n>0&&n<=4&&lines[n+4].equals("  ret(v)")&&lines[n+5].equals("end"));
      code=new int[n][5];
      boolean[] set={true,true,false,false,false,false};
      for(int i=0;i<n;i++){
        Matcher m=LINE.matcher(lines[i+4]);need(m.matches());
        int[] t=code[i];
        t[0]=reg(m.group(1));t[1]=OPS.indexOf(m.group(3));
        need(!set[t[0]]&&t[1]>=0);
        String[] args=m.group(4).split(",");
        need(args.length==(t[1]==4?3:2));
        for(int j=0;j<args.length;j++){t[2+j]=reg(args[j]);need(set[t[2+j]]);}
        set[t[0]]=true;
      }
      need(set[5]);
    }
    long run(long x,long y){
      // All inputs to arithmetic are in [0,255^4], including intermediate integers.
      long[] v={x,y,0,0,0,0};
      for(int[] t:code){
        long a=v[t[2]],b=v[t[3]],z;
        switch(t[1]){
          case 0:z=Math.addExact(a,b);break;
          case 1:z=Math.multiplyExact(a,b);break;
          case 2:z=a<b?1:0;break;
          case 3:z=a>b?1:0;break;
          case 4:z=a!=0?b:v[t[4]];break;
          case 5:z=Math.subtractExact(a,b);break;
          default:throw new IllegalArgumentException();
        }
        need(z>=0);v[t[0]]=z;
      }
      return v[5];
    }
  }
  static int number(String s){
    need(s.matches("[0-9]{1,3}"));
    int x=Integer.parseInt(s);need(x<256);return x;
  }
  long answer(String s){
    need(s.length()<=120&&s.indexOf(0)<0);
    String[] parts=s.split("\\|",-1);
    need(parts.length>=2&&parts.length<=4);
    long x=number(parts[0].trim());
    for(int i=1;i<parts.length;i++){
      String[] a=parts[i].trim().split("[ \\t]+");
      need(a.length==2);
      Program fn=methods.get(a[0].toLowerCase(Locale.ROOT));
      need(fn!=null);x=fn.run(x,number(a[1]));
    }
    return x;
  }
  void audit()throws Exception{
    MessageDigest m=MessageDigest.getInstance("SHA-256");
    for(Program fn:programs)for(int j=0;j<256;j++)for(int k=0;k<256;k++)u64(m,fn.run(j,k));
    stats.append("_").append(hex(m));
    int count=0;
    for(int len=1,lim=6;len<=3;len++,lim*=6){
      for(int i=0;i<lim;i++)for(int j=0;j<256;j++){
        long x=j;
        for(int o=0,k=lim/6;o<len;o++,k/=6){
          int op=(i/k)%6;
          x=programs[op].run(x,(113*j+67*op+31*o)&255);
        }
        u64(m,x);count++;
      }
    }
    need(count==66048);
    stats.append("_").append(hex(m));
    for(String bad:new String[]{"","1","-1 | plus 2","256 | min 1","8 | max 999","1 | multiply 2",
        "5 | + 1","12 | plus 4.9","2 | mul 2 | mul 2 | mul 2 | mul 2","5 | ADD 1 |",
        "3 | 乘以 １","6 | add 7 | 乘以","7 | a 8","x | take 5","3 | add 1 end"}){
      try{answer(bad);throw new IllegalStateException();}catch(IllegalArgumentException expected){}
    }
  }
  String solve(String queries)throws Exception{
    String[] tasks=queries.split("\n");
    need(tasks.length==16);
    StringBuilder b=new StringBuilder();
    for(int i=0;i<tasks.length;i++){
      long x=answer(tasks[i]);need(x>=0&&x<343);
      int a=(int)x/49,c=(int)x%7,d=(int)x/7%7;
      b.append(a).append(d).append(c).append((a+3*d+5*c+i)%7);
    }
    return b.toString();
  }
  public static void main(String[] args)throws Exception{
    try(InputStream f=new FileInputStream(args[0]);Scanner s=new Scanner(new File(args[1]),"UTF-8")){
      Epc epc=new Epc(f);epc.audit();
      System.out.println(epc.field+"_"+epc.stats);
      System.out.println(epc.solve(s.useDelimiter("\\A").next()));
    }
  }
}
