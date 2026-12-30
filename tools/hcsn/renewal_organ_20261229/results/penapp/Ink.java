package org.hepta.ink;
import java.io.*;
import java.security.MessageDigest;
import java.util.Arrays;

public strictfp final class Ink {
    public static final int N=7494,T=262,F=384;
    public static final String[] HEADS={"position","stroke","phase","silent","joint","joint_silent","tilt_stroke","tilt_joint"};
    static final long Q=1L<<24,P=1L<<27;
    static final String EXPECT="3273c35e7df108132f4d747e622fe96f2139700c665e231f65b281172661affc";
    final long[] w=new long[88];
    final byte[] labels=new byte[T],coords=new byte[N*16];
    final double[][] loc=new double[3][80*T],angles=new double[3][14*T];
    final double[] posVar=new double[3],dirVar=new double[3];
    final double[][] power=new double[4][8];
    final int[][] feature=new int[4][T*F];
    final MessageDigest trace,muted;
    static void need(boolean x){if(!x)throw new IllegalArgumentException("ink");}
    static String hex(byte[] data){
        StringBuilder s=new StringBuilder();
        for(byte a:data)s.append(Integer.toHexString(256+(a&255)).substring(1));
        return s.toString();
    }
    static MessageDigest digest() throws Exception {return MessageDigest.getInstance("SHA-256");}
    public Ink(InputStream input) throws Exception {
        byte[] data=new byte[624350];
        DataInputStream src=new DataInputStream(input);
        src.readFully(data);
        need(src.read()==-1 && hex(digest().digest(data)).equals(EXPECT));
        DataInputStream b=new DataInputStream(new ByteArrayInputStream(data));
        need(b.readInt()==0x50454e38);
        for(int i=0;i<w.length;i++)w[i]=b.readLong();
        b.readFully(labels);
        trace=digest();muted=digest();
        for(int k=0;k<3;k++){
            posVar[k]=b.readDouble();dirVar[k]=b.readDouble();
            for(int r=0;r<2;r++)for(int u=0;u<8;u++){
                double s=b.readDouble();
                if(r==0||k==0)power[r==0?k:3][u]=1/(384*s*s);
            }
            double[] a=loc[k];
            for(int j=0;j<a.length;j++)a[j]=b.readDouble();
            double[] t=new double[16];
            for(int i=0;i<T;i++){
                for(int j=0;j<8;j++){
                    t[2*j]=a[80*i+10*j+4];t[2*j+1]=a[80*i+10*j+5];
                }
                direction(t,angles[k],14*i);
                phase(t,true,feature[k],F*i,null);
                if(k==0)phase(t,false,feature[3],F*i,null);
            }
        }
        need(b.readInt()==N);b.readFully(coords);need(b.read()==-1);
    }
    static long ratio(long a,long b,int bits){
        long u=(a+2*b)/b-2,r=a-u*b;
        for(int i=0;i<bits;i++){
            r*=2;u*=2;
            if(r>=b){r-=b;u++;}
        }
        return 2*r>=b?u+1:u;
    }
    long horner(int at,long d){
        long u=w[at+6];
        for(int j=5;j>=0;j--)u=w[at+j]+((u*d+(Q>>1))>>24);
        return u;
    }
    static void put(MessageDigest h,int i){
        h.update((byte)i);h.update((byte)(i>>8));h.update((byte)(i>>16));h.update((byte)(i>>24));
    }
    void phase(double[] t,boolean feedback,int[] buf,int at,MessageDigest h){
        long[] p=new long[24],q=new long[24];
        Arrays.fill(q,P);
        for(int j=0;j<8;j++){
            long x=(long)Math.floor((2*t[2*j]-1)*Q+.5),y=(long)Math.floor((2*t[2*j+1]-1)*Q+.5);
            for(int i=0;i<24;i++){
                int k=14+3*i,idx=at+48*j+2*i;
                long add=j==0||!feedback?0:w[86]*buf[idx-48]+w[87]*buf[at+48*(j-1)+2*((i+23)%24)];
                long d=(w[k]*x+w[k+1]*y+w[k+2]*Q+add+64)>>7;
                long c=horner(0,d),s=horner(7,d);
                long u=c*p[i]+((d*s+(Q>>1))>>24)*q[i],v=c*q[i]-s*p[i];
                long scale=Math.max(Math.abs(u),Math.abs(v));
                p[i]=ratio(u,scale,27);q[i]=ratio(v,scale,27);
                long den=p[i]*p[i]+q[i]*q[i];
                buf[idx]=(int)ratio(2*p[i]*q[i],den,24);
                buf[idx+1]=(int)ratio(-2*p[i]*p[i],den,24);
                if(h!=null){put(h,buf[idx]);put(h,buf[idx+1]);}
            }
        }
    }
    static double sq(double x){return x*x;}
    static void direction(double[] t,double[] out,int at){
        for(int i=0;i<14;i+=2){
            double x=t[i+2]-t[i],y=t[i+3]-t[i+1],r=Math.max(.1,Math.sqrt(x*x+y*y));
            out[at+i]=x/r;out[at+i+1]=y/r;
        }
    }
    static double distance(int[] x,int[] y,int b,double[] scale){
        double sum=0;
        for(int i=0;i<8;i++){
            double d=0;
            for(int j=48*i;j<48*(i+1);j++)d+=sq((double)x[j]-y[b+j]);
            sum+=d*scale[i];
        }
        return sum/(Q*Q);
    }
    static void update(double[] best,byte[] pred,int h,int label,double val){
        if(val<best[h]||(val==best[h]&&label<pred[h])){best[h]=val;pred[h]=(byte)label;}
    }
    byte[] decide(int row){
        double[] x=new double[16],dir=new double[14],best=new double[8];
        Arrays.fill(best,Double.POSITIVE_INFINITY);
        for(int i=0;i<16;i++){int z=coords[16*row+i]&255;need(z<=100);x[i]=z/100.;}
        direction(x,dir,0);
        int[] a=new int[F],b=new int[F];
        phase(x,true,a,0,trace);phase(x,false,b,0,muted);
        byte[] pred=new byte[8];
        for(int k=0;k<3;k++){
            double[] pt=loc[k],ang=angles[k];
            for(int i=0;i<T;i++){
                int y=labels[i];
                double base=0,stroke=0,turn=0;
                for(int j=0;j<8;j++){
                    int u=i*80+j*10;
                    double tmp=Double.POSITIVE_INFINITY;
                    for(int h=0;h<5;h++){
                        double v=(sq(x[2*j]-pt[u+2*h])+sq(x[2*j+1]-pt[u+2*h+1]))*.5;
                        if(h==2)base+=v/8.;
                        tmp=Math.min(tmp,v+.0015*sq(h-2));
                    }
                    stroke+=tmp/8.;
                }
                for(int j=0;j<14;j++)turn+=sq(dir[j]-ang[14*i+j]);
                double geo=(.45*base+.35*stroke)/posVar[k]+.20*(turn/14)/dirVar[k];
                double score=distance(a,feature[k],F*i,power[k]);
                double joint=.75*geo+.25*score,charge=k==0?0:.03;
                if(k==0){
                    double quiet=distance(b,feature[3],F*i,power[3]);
                    update(best,pred,0,y,base);update(best,pred,1,y,geo);
                    update(best,pred,2,y,score);update(best,pred,3,y,quiet);
                    update(best,pred,4,y,joint);update(best,pred,5,y,.75*geo+.25*quiet);
                }
                update(best,pred,6,y,geo+charge);update(best,pred,7,y,joint+charge);
            }
        }
        return pred;
    }
    public byte[][] all(){
        byte[][] out=new byte[N][];
        for(int i=0;i<N;i++)out[i]=decide(i);
        return out;
    }
    public static String ids(byte[][] rows)throws Exception{
        MessageDigest[] h=new MessageDigest[8];
        for(int j=0;j<8;j++)h[j]=digest();
        need(rows.length==N);
        for(byte[] row:rows){
            need(row.length==8);
            for(int j=0;j<8;j++){need(row[j]>=0&&row[j]<=9);h[j].update(row[j]);}
        }
        StringBuilder out=new StringBuilder();
        for(int j=0;j<8;j++){if(j>0)out.append('-');out.append(hex(h[j].digest()));}
        return out.toString();
    }
    public static void main(String[] args) throws Exception {
        long t=System.nanoTime();
        Ink engine;
        try(InputStream f=new FileInputStream(args[0])){engine=new Ink(f);}
        byte[][] rows=engine.all();
        try(OutputStream out=new BufferedOutputStream(java.nio.file.Files.newOutputStream(
              new File(args[1]).toPath(),java.nio.file.StandardOpenOption.CREATE_NEW))){
            for(byte[] row:rows)out.write(row);
        }
        System.out.println(ids(rows));
        System.out.println(hex(engine.trace.digest()));
        System.out.println(hex(engine.muted.digest()));
        System.out.println((System.nanoTime()-t)*1.e-9);
    }
}
