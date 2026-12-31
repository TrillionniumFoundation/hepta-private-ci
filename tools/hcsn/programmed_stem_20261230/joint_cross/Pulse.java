package org.hepta.pixels;

/** Direct two-event HCSN response and two positive decay modes. No buffered cue IDs. */
final class Pulse {
  private final double[] fast=new double[7], slow=new double[7];
  private int seen,blank;
  private static final float DIAG=.5822405775303943f, OFF=.17573261782593086f;
  private static final float GAIN=(float)(1.0/(.5822405775303943-.17573261782593086));
  private static final double P=.5, Q=.875;
  static double[] flow(double x,double t,double b,double a){
    double y=.825-x;
    if(y<0)throw new IllegalArgumentException();
    double r=Math.exp(-y),d=-Math.expm1(-y);
    double c=d*d*((469./2474)*(2+r)+(2944./11133)*(3+2*r+r*r))+(640./3711)*(y*r*r*r*r-d);
    double p=(1+3*y)*Math.exp(-3*y), h=(.625+.5*y)*r*r;
    double lambda=.5+h,eq=.5/lambda;
    double stable=(3*Math.max(0,Math.min(c,1))+9*p+4*eq*h)/16;
    double db=Math.exp(-.75*t), da=Math.exp(-lambda*t);
    double gap=(lambda-.75)*t;
    double integral=gap==0 ? db*t : db*t*(-Math.expm1(-gap)/gap);
    double g=.1875*h*integral;
    return new double[]{db*b+g*a-Math.expm1(-.75*t)*stable-g*eq,da*a-Math.expm1(-lambda*t)*eq};
  }
  static double pulse(boolean on){
    double v=on?.8:0;
    double dt=.05+.95/(1+Math.exp(-Math.log(.30/.65)-.25*v));
    double[] first=flow(v,dt,.5,.5);
    double raw=6*(flow(0,.35,first[0],first[1])[0]-.375);
    if(Math.abs(raw-(on?DIAG:OFF))>1e-6)throw new IllegalStateException();
    return GAIN*(raw-OFF);
  }
  void feed(Eye.Scene scene){
    if(!scene.valid)throw new IllegalStateException();
    event(scene.cue);
  }
  void event(int p){
    if(p >= 7 || p < -1) throw new IllegalArgumentException();
    if(p>=0){if(seen>=2||blank!=0)throw new IllegalStateException(); seen++;}
    else {if(seen!=2||blank>=8)throw new IllegalStateException();blank++;}
    for(int j=0;j<7;j++){
      double x=p<0?0:pulse(p==j);
      fast[j]=P*fast[j]+(1-P)*x;
      slow[j]=Q*slow[j]+(1-Q)*x;
    }
  }
  double score(int slot,int k){
    if(seen!=2||slot<0||slot>1)throw new IllegalStateException();
    double f=fast[k]/((1-P)*Math.pow(P,blank));
    double s=slow[k]/((1-Q)*Math.pow(Q,blank));
    return slot==0?(s-f)/(Q-P):(Q*f-P*s)/(Q-P);
  }
  int choose(int slot){
    if(seen!=2)return -1;
    int id=-1;
    for(int k=0;k<7;k++){
      double v=score(slot,k);
      if(Math.abs(v-1)<1e-5){
        if(id>=0)return -1;
        id=k;
      }else if(!(Math.abs(v)<1e-5))return -1;
    }
    return id;
  }
  static int checkAll(){
    int total=0;
    for(int i=0;i<7;i++)for(int j=0;j<7;j++)for(int t=0;t<=8;t++){
      Pulse cell=new Pulse();
      cell.event(i);cell.event(j);
      for(int a=0;a<t;a++)cell.event(-1);
      if(cell.choose(0)!=i||cell.choose(1)!=j)throw new IllegalStateException();
      total++;
    }
    return total;
  }
}
