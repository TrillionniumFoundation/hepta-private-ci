import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.security.MessageDigest;
import java.util.Arrays;

// Android or desktop JVM. No network, UI permission or external model runtime.
public final class PenDevice {
    static final int ROWS = 810, DIM = 192, M = 27;
    static final double[] gain = new double[M], weight = new double[M];

    static double[] encode(DataInputStream in) throws IOException {
        double[] f = new double[DIM];
        double[] a = new double[16], b = new double[16];
        Arrays.fill(a,1.0);
        Arrays.fill(b,.375);
        double[][] q = new double[16][M];
        double px = 0, py = 0;
        for(int i=0;i<8;i++) {
            int ix=in.readUnsignedByte(), iy=in.readUnsignedByte();
            if(ix>100 || iy>100) throw new IOException("coordinate out of range");
            double x=ix/50.-1, y=iy/50.-1;
            double vx=i==0?0:(x-px)*.5, vy=i==0?0:(y-py)*.5;
            double r=.7/Math.sqrt(vx*vx+vy*vy+.01);
            double[] u={x,y,vx,vy,(x+y)/2,(x-y)/2,r*vx,r*vy};
            px=x; py=y;
            for(int c=0;c<16;c++){
                int k=c%8, start=24*i+k;
                double sign=c<8?1.:-1.;
                double z=.825-sign*.6*u[k];
                double e=Math.exp(-z), d=-Math.expm1(-z);
                double call=d*d*((469./2474)*(2+e)+(2944./11133)*(3+2*e+e*e))
                    +(640./3711)*(z*e*e*e*e-d);
                double put=(1+3*z)*Math.exp(-3*z);
                double hit=(.625+.5*z)*e*e;
                double lambda=.5+hit, eq=.5/lambda;
                double steady=(3*Math.min(1,Math.max(0,call))+9*put+4*eq*hit)/16;
                double l=2*Math.abs(lambda-.75);
                double g=.375*hit*Math.exp(-2*Math.min(lambda,.75))*(l==0?1:-Math.expm1(-l)/l);
                b[c]+=-Math.expm1(-1.5)*(steady-b[c])+g*(a[c]-eq);
                a[c]+=-Math.expm1(-2*lambda)*(eq-a[c]);
                double m=0;
                for(int j=0;j<M;j++) {
                    q[c][j]+=gain[j]*(b[c]-q[c][j]);
                    m+=q[c][j]*weight[j];
                }
                f[start]+=sign*4*(b[c]-.375);
                f[start+8]+=sign*2*(.75-a[c]);
                f[start+16]+=sign*3*(m-.375);
            }
        }
        for(int i=7;i>0;i--) for(int j=0;j<8;j++)
            f[24*i+j]-=Math.exp(-1.5)*f[24*(i-1)+j];
        return f;
    }

    static String hex(byte[] bytes){
        StringBuilder b=new StringBuilder();
        for(byte v:bytes) b.append(String.format("%02x",v&255));
        return b.toString();
    }

    public static void main(String[] args) throws Exception {
        DataInputStream in=new DataInputStream(new BufferedInputStream(System.in));
        if(in.readInt()!=0x48504331) throw new IOException("bad header");
        int n=in.readInt();
        if(n<1 || n>3498) throw new IOException("rows");
        for(int j=0;j<M;j++){gain[j]=in.readDouble();weight[j]=in.readDouble();}
        int[] label=new int[ROWS];
        double[][] w=new double[ROWS][DIM];
        double[] bias=new double[ROWS];
        for(int j=0;j<ROWS;j++){
            label[j]=in.readUnsignedByte();
            double scale=in.readDouble();
            if(label[j]>9 || !(scale>0 && scale<.001)) throw new IOException("weight format");
            for(int k=0;k<DIM;k++){
                double t=in.readShort()*scale;
                w[j][k]=t;
                bias[j]-=.25*t*t;
            }
        }
        byte[] out=new byte[n];
        long start=System.nanoTime();
        for(int i=0;i<n;i++){
            double[] h=encode(in);
            double best=Double.NEGATIVE_INFINITY;
            int answer=-1;
            for(int j=0;j<ROWS;j++){
                double s=bias[j];
                for(int k=0;k<DIM;k++) s+=h[k]*w[j][k];
                if(s>best || (s==best && label[j]<answer)){best=s;answer=label[j];}
            }
            if(answer<0 || Double.isInfinite(best)) throw new ArithmeticException("bad score");
            out[i]=(byte)answer;
        }
        if(in.read()!=-1) throw new IOException("trailing bytes");
        System.out.println(n+" "+hex(MessageDigest.getInstance("SHA-256").digest(out))+
            " "+(System.nanoTime()-start)+" "+hex(Arrays.copyOf(out,Math.min(n,20))));
    }
}
