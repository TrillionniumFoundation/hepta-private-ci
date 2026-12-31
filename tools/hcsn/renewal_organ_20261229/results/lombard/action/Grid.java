package org.hepta.chromaread;
import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** Portable Java: only one product and its modality reach each decoder. */
public final class Grid {
  static final int W=320,H=192;
  static void need(boolean b){if(!b)throw new IllegalArgumentException("format");}
  static int text(byte[] x) {
    String[] choices={"blue\n","green\n","red\n","white\n"};
    for(int i=0;i<4;i++)if(Arrays.equals(x,choices[i].getBytes(StandardCharsets.UTF_8)))return i;
    return -1;
  }
  static boolean pngShape(byte[] b) {
    if(b.length<50||b.length>700000)return false;
    ByteBuffer a=ByteBuffer.wrap(b);
    return a.getLong(0)==0x89504E470D0A1A0AL && a.getInt(8)==13 && a.getInt(12)==0x49484452 &&
        a.getInt(16)==W && a.getInt(20)==H && b[24]==8 && b[25]==2 &&
        a.getInt(b.length-12)==0 && a.getLong(b.length-8)==0x49454E44AE426082L;
  }
  static final class Blob {
    final int code;final double x,y;
    Blob(int c,double x,double y){this.code=c;this.x=x;this.y=y;}
    int still(){return x>147&&x<173&&y>54&&y<76?code:-1;}
  }
  static boolean active(int pix){
    int r=(pix>>16)&255,g=(pix>>8)&255,b=pix&255;
    int hi=Math.max(r,Math.max(g,b)),lo=Math.min(r,Math.min(g,b));
    return (hi>99&&hi-lo>43)||(lo>86&&hi-lo<40);
  }
  static Blob sphere(int[] argb) {
    need(argb.length==W*H);
    int[] votes=new int[4];
    int n=0;
    double cx=0,cy=0,light=0,light2=0,blue=0,blue2=0;
    for(int j=0;j<argb.length;j++){
      int p=argb[j],r=(p>>16)&255,g=(p>>8)&255,b=p&255;
      if(!active(p)){blue+=b;blue2+=b*b;continue;}
      n++;cx+=j%W+.5;cy+=j/W+.5;
      int hi=Math.max(r,Math.max(g,b)),lo=Math.min(r,Math.min(g,b));
      light+=hi;light2+=hi*hi;
      if(hi-lo<40)votes[3]++;
      if(hi-(r+g+b-lo-hi)>29)votes[hi==r?2:hi==g?1:0]++;
    }
    need(n>=3600&&n<=6000);
    cx/=n;cy/=n;
    int back=argb.length-n;
    need(light2/n-(light/n)*(light/n)>=324&&blue2/back-(blue/back)*(blue/back)>=25);
    double radius=0;int bad=0;
    for(int j=0;j<argb.length;j++)if(active(argb[j])){
      double x=j%W+.5-cx,y=j/W+.5-cy,d=x*x+y*y;
      radius+=d;if(d>1936)bad++;
    }
    need(radius/n>=570&&radius/n<=1010&&bad<=.012*n);
    int top=0;
    for(int k=1;k<4;k++)if(votes[k]>votes[top])top=k;
    need(votes[top]>=.83*n);
    return new Blob(top,cx,cy);
  }
  static int clip(int x){return x<0?0:Math.min(255,x);}
  static int rgb(int y,int u,int v){
    int t=298*Math.max(0,y-16),b=u-128,r=v-128;
    return 0xff000000|(clip((t+409*r+128)>>8)<<16)|(clip((t-100*b-208*r+128)>>8)<<8)|clip((t+516*b+128)>>8);
  }
  static final class Path {
    int frames=0,color=-1,apex=-1;
    double lowest=Double.MAX_VALUE,prev;
    void next(long us,int[] argb){
      need(frames<16&&Math.abs(us-50000L*frames)<100);
      Blob p=sphere(argb);
      if(frames==0){color=p.code;need(Math.abs(p.x-52)<=5);}
      else need(color==p.code&&p.x-prev>9&&p.x-prev<21);
      double a=(p.x-160)/108.;
      need(Math.abs(p.y-63-62*a*a)<=5);
      if(lowest>p.y){lowest=p.y;apex=frames;}
      frames++;prev=p.x;
    }
    int result(){
      return frames==16&&apex>=6&&apex<=9&&Math.abs(prev-268)<=5?color:-1;
    }
  }
  static boolean four(ByteBuffer b,int i,int s){return b.order(ByteOrder.BIG_ENDIAN).getInt(i)==s;}
  static double[] wav(byte[] raw) {
    // The benchmark accepts a restricted uncompressed mono RIFF with no ancillary tags.
    need(raw.length>=844&&raw.length<=64044);
    ByteBuffer b=ByteBuffer.wrap(raw);
    need(four(b,0,0x52494646)&&four(b,8,0x57415645)&&four(b,12,0x666d7420)&&four(b,36,0x64617461));
    b.order(ByteOrder.LITTLE_ENDIAN);
    int n=b.getInt(40);
    need(b.getInt(4)==raw.length-8&&b.getInt(16)==16&&b.getShort(20)==1&&b.getShort(22)==1&&
        b.getInt(24)==16000&&b.getInt(28)==32000&&b.getShort(32)==2&&b.getShort(34)==16&&
        n==raw.length-44&&(n&1)==0);
    double[] x=new double[n/2];
    for(int i=0;i<x.length;i++)x[i]=b.getShort(44+2*i);
    return x;
  }
  static final double[] co=new double[256],si=new double[256];
  static {for(int i=0;i<256;i++){co[i]=Math.cos(Math.PI*i/256);si[i]=-Math.sin(Math.PI*i/256);}}
  static void fft(double[] x,double[] y){
    for(int i=1,j=0;i<512;i++){
      int bit=256;
      for(; (j&bit)!=0;bit>>=1)j^=bit;
      j|=bit;
      if(j>i){double t=x[j];x[j]=x[i];x[i]=t;}
    }
    for(int n=2;n<=512;n*=2)for(int p=0;p<512;p+=n)for(int i=0;i<n/2;i++){
      int k=i*512/n,a=p+i,b=a+n/2;
      double xr=co[k]*x[b]-si[k]*y[b],yr=co[k]*y[b]+si[k]*x[b];
      x[b]=x[a]-xr;y[b]=y[a]-yr;x[a]+=xr;y[a]+=yr;
    }
  }
  static double[] represent(double[] x){
    int frames=1+x.length/64;
    double avg=0,peak=0,hi=0;
    for(double a:x)avg+=a;avg/=x.length;
    for(double a:x)peak=Math.max(peak,Math.abs(a-avg));
    need(peak>=1.e-10&&Double.isFinite(peak));
    double[][] p=new double[frames][40];
    double[] re=new double[512],im=new double[512],window=new double[320];
    for(int order=1;order<=2;order++){
      for(int k=0;k<320;k++)window[k]=Math.sin((k+1)*Math.PI*order/321.);
      for(int t=0;t<frames;t++){
        Arrays.fill(re,0.);Arrays.fill(im,0.);
        for(int k=0;k<320;k++){
          int j=t*64+k-160;
          if(j>=0&&j<x.length)re[k]=(x[j]-avg)/peak*window[k];
        }
        fft(re,im);
        for(int f=1;f<=160;f++){
          int m=(f-1)/4;
          p[t][m]+=.25*(re[f]*re[f]+im[f]*im[f]);
          hi=Math.max(hi,p[t][m]);
        }
      }
    }
    double eps=Math.max(1.e-12,1.e-7*hi);
    double[] z=new double[96];
    double[][] basis=new double[40][16];
    for(int b=0;b<40;b++)for(int c=0;c<16;c++)basis[b][c]=Math.cos(Math.PI/40*(b+.5)*(c+1));
    for(int t=0;t<frames;t++){
      double[] feat=new double[16];
      for(int b=0;b<40;b++){
        double value=Math.log(p[t][b]+eps);
        for(int c=0;c<16;c++)feat[c]+=basis[b][c]*value;
      }
      for(int m=0;m<6;m++){
        double mod=Math.cos(Math.PI/frames*(t+.5)*m);
        for(int c=0;c<16;c++)z[m*16+c]+=mod*feat[c];
      }
    }
    for(int k=0;k<z.length;k++)z[k]/=frames;
    return z;
  }
  static double[] responses(float[][] w,double[] f){
    double[] result=new double[4];
    for(int k=0;k<4;k++){
      double s=0;
      for(int j=0;j<96;j++)s+=f[j]*w[k][j];
      result[k]=s+w[k][96];need(Double.isFinite(result[k]));
    }
    return result;
  }
  static int sound(float[][] w,byte[] raw){
    double[] v=responses(w,represent(wav(raw)));
    int top=0;
    for(int i=1;i<4;i++)if(v[i]>v[top])top=i;
    for(int i=0;i<4;i++)if(i!=top&&v[i]==v[top])return -1;
    return top;
  }
  public interface Backend {
    int[] still(byte[] bytes)throws Exception;
    int film(byte[] bytes)throws Exception;
  }
  static int decode(int mod,byte[] x,float[][] weights,Backend decoder){
    try{
      switch(mod){
        case 0:return text(x);
        case 1:need(pngShape(x));return sphere(decoder.still(x)).still();
        case 2:need(x.length>=400&&x[4]==102&&x[5]==116&&x[6]==121&&x[7]==112);return decoder.film(x);
        case 3:return sound(weights,x);
        default:throw new IllegalArgumentException("modality");
      }
    }catch(Exception invalid){return -1;}
  }
  static final class Report {
    final String decoded;
    final int unique,groups,agreed,rejected;
    Report(String d,int u,int n,int a,int r){decoded=d;unique=u;groups=n;agreed=a;rejected=r;}
    String stats(){return unique+"_"+groups+"_"+agreed+"_"+rejected;}
  }
  static float[][] weights(DataInputStream in)throws IOException{
    byte[] h=new byte[8];in.readFully(h);
    need(Arrays.equals(h,"GRD3101\n".getBytes(StandardCharsets.US_ASCII)));
    float[][] w=new float[4][97];
    for(float[] v:w)for(int j=0;j<v.length;j++){v[j]=in.readFloat();need(Float.isFinite(v[j]));}
    return w;
  }
  static Report consume(InputStream stream,Backend decoder)throws IOException{
    DataInputStream in=new DataInputStream(new BufferedInputStream(stream));
    float[][] w=weights(in);
    int u=in.readInt();need(u>0&&u<=256);
    int[] kind=new int[u],code=new int[u];
    long size=0;
    for(int i=0;i<u;i++){
      kind[i]=in.readUnsignedByte();int n=in.readInt();size+=n;
      need(kind[i]<4&&n>0&&n<=2000000&&size<=8000000);
      byte[] data=new byte[n];
      in.readFully(data);
      code[i]=decode(kind[i],data,w,decoder);
      need(code[i]>=-1&&code[i]<4);
    }
    // No index, position or grouping is supplied to any decoder above.
    int count=in.readInt();need(count>0&&count<=256);
    StringBuilder digits=new StringBuilder();
    int agree=0,reject=0;
    for(int i=0;i<count;i++){
      int first=-1;boolean same=true,bad=false;
      for(int j=0;j<4;j++){
        int a=in.readInt();need(a>=0&&a<u&&kind[a]==j);
        int z=code[a];
        if(z<0)bad=true;
        if(j==0)first=z;else if(z!=first)same=false;
        digits.append(z<0?'x':(char)('0'+z));
      }
      if(bad)reject++;else if(same)agree++;
    }
    need(in.read()==-1);
    return new Report(digits.toString(),u,count,agree,reject);
  }
}
