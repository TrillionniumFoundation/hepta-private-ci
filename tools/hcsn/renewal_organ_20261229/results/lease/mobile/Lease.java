package org.hepta.pixels;

import java.io.*;
import java.security.*;
import java.util.Arrays;
import static java.lang.StrictMath.*;

/**
 * Fixed profile of leased_stem_20261230.model.Stem on x[1] = -1 / +1 then blank.
 * Java FP64, no JNI. The exact receipt x[0] is ALWAYS zero.
 */
strictfp final class Lease {
  static final String HASH="b64183d01df7810ffdbf592ce56725a04277ab7fe2f4e6285c0bb5e42b2de7b0";
  static final int BASE=0,JOINT=1,HIDDEN=2,RESTORED=3;
  static void require(boolean ok){if(!ok)throw new IllegalArgumentException("lease");}
  static String hex(byte[] b){
    StringBuilder out=new StringBuilder();
    for(byte x:b)out.append(Integer.toHexString(256|(x&255)).substring(1));
    return out.toString();
  }
  static double[] read(DataInputStream in,int n,boolean f64)throws IOException{
    double[] y=new double[n];
    for(int j=0;j<n;j++){y[j]=f64?in.readDouble():in.readFloat();require(Double.isFinite(y[j]));}
    return y;
  }
  static double[] mat(double[] a,double[] x,double[] bias){
    int cols=x.length,rows=a.length/cols;
    require(cols*rows==a.length);
    double[] y=new double[rows];
    for(int i=0,p=0;i<rows;i++){
      double sum=0;
      for(double u:x)sum+=a[p++]*u;
      y[i]=sum+(bias==null?0:bias[i]);
      require(Double.isFinite(y[i]));
    }
    return y;
  }
  final double[][] w=new double[9][],b=new double[9][];
  final double[] rates,weights,parent,joint,hidden;
  final double residual;
  Lease(InputStream input)throws Exception{
    MessageDigest sum=MessageDigest.getInstance("SHA-256");
    try(DataInputStream in=new DataInputStream(new DigestInputStream(new BufferedInputStream(input),sum))){
      for(byte c:new byte[]{76,50,57,74,49})require(in.readByte()==c);
      residual=in.readDouble();
      for(int k=0;k<9;k++){w[k]=read(in,k==0?2048:4096,false);b[k]=read(in,64,false);}
      rates=read(in,15,true);weights=read(in,15,true);
      parent=read(in,28*71,false);joint=read(in,142,false);hidden=read(in,142,false);
      require(in.read()==-1&&HASH.equals(hex(sum.digest())));
    }
  }
  static double bound(double v){require(v>=-1e-12&&v<=1+1e-12);return v;}
  static double clip(double v){return min(700,max(-700,v));}
  static final class State {
    final double[] boundary=new double[128],ready=new double[128],theta=new double[60];
    int cursor;
    State(){
      Arrays.fill(boundary,.5);Arrays.fill(ready,.5);Arrays.fill(theta,.5);
    }
    State(State z){
      cursor=z.cursor;
      System.arraycopy(z.boundary,0,boundary,0,128);
      System.arraycopy(z.ready,0,ready,0,128);
      System.arraycopy(z.theta,0,theta,0,60);
    }
  }
  double[] step(State s,int bit){
    require((bit==-1||bit==0||bit==1)&&s.cursor>=0&&s.cursor<16);
    double[] input=new double[32];
    if(bit!=-1)input[1]=2*bit-1;
    double[] h=mat(w[0],input,b[0]);
    for(int layer=0;layer<2;layer++){
      int k=1+layer*4;
      double sq=0;
      for(double v:h)sq+=v*v;
      double norm=sqrt(sq/64+1e-6);
      double[] u=new double[64];
      for(int i=0;i<64;i++)u[i]=h[i]/norm;
      double[] drive=mat(w[k],u,b[k]),time=mat(w[k+1],u,b[k+1]),gate=mat(w[k+2],u,b[k+2]),mix=new double[64];
      for(int i=0;i<64;i++){
        double dt=.05+.95/(1+exp(-clip(time[i])));
        double distance=.825-drive[i],y=max(distance,0.),z=exp(-y),gap=-expm1(-y);
        double call=gap*gap*(469./2474*(2+z)+2944./11133*(3+2*z+z*z));
        call=min(1,max(0,call+640./3711*(y*exp(-4*y)-gap)));
        double put=(1+3*y)*exp(-3*y);
        double hit=distance>=0?(.625+.5*y)*z*z:1-.375*exp(2*distance);
        double lam=.5+hit,eq=.5/lam,steady=(3*call+9*put+4*eq*hit)/16;
        double db=exp(-.75*dt),da=exp(-lam*dt),a=abs(lam-.75)*dt;
        double g=.75*.25*hit*dt*exp(-min(lam,.75)*dt)*(a!=0?-expm1(-a)/a:1.);
        double rb=-expm1(-.75*dt)*steady-g*eq,ra=-expm1(-lam*dt)*eq;
        int p=layer*64+i;
        s.boundary[p]=bound(db*s.boundary[p]+g*s.ready[p]+rb);
        s.ready[p]=bound(da*s.ready[p]+ra);
        mix[i]=6*(s.boundary[p]-.375)/(1+exp(-clip(gate[i])));
      }
      double[] y=mat(w[k+3],mix,b[k+3]);
      for(int i=0;i<64;i++)h[i]+=residual*y[i];
    }
    double[] f=Arrays.copyOf(h,71);
    for(int i=0;i<4;i++){
      double val=0;
      for(int j=0;j<15;j++){
        int k=i*15+j;
        s.theta[k]=bound(exp(-rates[j])*s.theta[k]-expm1(-rates[j])*s.boundary[64+i]);
        val+=s.theta[k]*weights[j];
      }
      f[64+i]=2*(val-.5);
    }
    f[69]=1;f[70]=1;
    s.cursor++;
    return f;
  }
  double[] edit(int index){
    require(index>=0&&index<=3);
    double[] all=parent.clone();
    if(index!=BASE)System.arraycopy(index==HIDDEN?hidden:joint,0,all,4*71,142);
    if(index==RESTORED){
      require(!Arrays.equals(all,parent));
      System.arraycopy(parent,4*71,all,4*71,142);
      require(Arrays.equals(all,parent));
    }
    return all;
  }
  static int pair(double[] y){return (y[4]>0?1:0)|(y[5]>0?2:0);}
  final class Relay {
    private State s=new State();
    private final double[] head;
    int renewals,writes,steps;
    Relay(int arm){head=edit(arm);}
    private int advance(int bit){
      step(s,bit); double[] x=step(s,-1);steps+=2;
      return pair(mat(head,x,null));
    }
    int push(int bit){
      require((bit==0||bit==1)&&(s.cursor&1)==0&&s.cursor<16);
      writes++;
      int value=advance(bit);
      if(s.cursor==16){
        s=new State();renewals++;
        int latest=advance(bit);
        require(((value^latest)&1)==0);
      }
      return value;
    }
  }
  static void update(MessageDigest m,double[] values){
    for(double v:values){
      long z=round(v*1000000.0);
      for(int j=7;j>=0;j--)m.update((byte)(z>>>(8*j)));
    }
  }
  /** Exhaustive numerical digest is never used for inference. */
  String audit(DataOutputStream out)throws Exception{
    MessageDigest m=MessageDigest.getInstance("SHA-256");
    State[] a=new State[512];
    a[1]=new State();
    double[][] heads={edit(BASE),edit(JOINT),edit(HIDDEN),edit(RESTORED)};
    for(int pos=2;pos<512;pos++){
      State state=a[pos]=new State(a[pos/2]);
      for(int pass=0;pass<2;pass++){
        double[] f=step(state,pass==0?pos%2:-1);
        for(double[] v:new double[][]{state.boundary,state.ready,state.theta,f,
            mat(heads[0],f,null),mat(heads[1],f,null),mat(heads[2],f,null),mat(heads[3],f,null)}){
          update(m,v);if(out!=null)for(double x:v)out.writeDouble(x);
        }
      }
    }
    return hex(m.digest());
  }
}
