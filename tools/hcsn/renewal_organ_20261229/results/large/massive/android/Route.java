package org.hepta.intentlab;
import java.io.*;
import java.nio.*;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.Pattern;
import java.security.MessageDigest;

final class Route {
  static {System.loadLibrary("route");}
  static native long score(int head,long p,long q,long r,long s);
  static final int[] SHIFT={0,125,531};
  static final Pattern MATH=Pattern.compile("[0-9一二三四五六七八九十百千万零][+\\-*/×÷加减乘除][0-9一二三四五六七八九十百千万零]");
  static void need(boolean b){if(!b)throw new IllegalArgumentException();}
  static String hex(byte[] bytes){
    char[] digits="0123456789abcdef".toCharArray();
    StringBuilder b=new StringBuilder();
    for(byte x:bytes)b.append(digits[(x&255)>>4]).append(digits[x&15]);
    return b.toString();
  }
  static MessageDigest digest()throws Exception{return MessageDigest.getInstance("SHA-256");}
  static byte[] bytes(String s)throws Exception{return s.getBytes("UTF-8");}
  static int classify(int head,long[] lanes,int[] out){
    long v=score(head,lanes[0],lanes[1],lanes[2],lanes[3]);
    need(v>=0&&v<=177403&&(v&63)<60);
    if(out!=null)out[0]=(int)(v>>>6)-SHIFT[head];
    return 59-(int)(v&63);
  }
  static String replay(InputStream is)throws Exception{
    DataInputStream f=new DataInputStream(is);
    MessageDigest[] d={digest(),digest(),digest()};
    long[] w=new long[4];
    for(int i=0;i<5948;i++){
      for(int j=0;j<4;j++)w[j]=Long.reverseBytes(f.readLong());
      need((w[0]&1)==1);
      for(int k=0;k<3;k++)d[k].update((byte)classify(k,w,null));
    }
    need(f.read()==-1);
    need(score(-1,0,0,0,0)==-1 &&score(3,0,0,0,0)==-1);
    need(score(0,-1,0,0,0)==-1&&score(1,0,1L<<50,0,0)==-1);
    need(score(2,0,0,1L<<50,0)==-1&&score(1,0,0,0,1L<<49)==-1);
    return hex(d[0].digest())+"_"+hex(d[1].digest())+"_"+hex(d[2].digest());
  }
  final List<String[]> terms=new ArrayList<>();
  final int arithmetic;
  Route(InputStream is)throws Exception{
    BufferedReader r=new BufferedReader(new InputStreamReader(is,"UTF-8"));
    arithmetic=Integer.parseInt(r.readLine());
    String s;
    while((s=r.readLine())!=null)terms.add(s.split("\\|",-1));
    need(terms.size()==197);
  }
  static boolean any(String v,String group){
    for(String t:group.split(",",-1))if(!t.isEmpty()&&v.contains(t))return true;
    return false;
  }
  long[] active(String text){
    String s=Normalizer.normalize(text,Normalizer.Form.NFKC).toLowerCase(Locale.ROOT);
    String en=" "+s.replaceAll("[^a-z0-9]+"," ").trim()+" ",zh=s.replaceAll("\\s+","");
    boolean[] flags=new boolean[199];flags[0]=true;
    flags[arithmetic]=MATH.matcher(zh).find();
    for(String[] row:terms){
      int i=Integer.parseInt(row[0]);
      if(row.length==3)flags[i]=any(en,row[1])||any(zh,row[2]);
      else{
        boolean on=true;
        for(String k:row[1].split(" "))on&=flags[Integer.parseInt(k)];
        flags[i]=on;
      }
    }
    long[] w=new long[4];
    for(int i=0;i<199;i++)if(flags[i])w[i/50]|=1L<<(i%50);
    return w;
  }
}
