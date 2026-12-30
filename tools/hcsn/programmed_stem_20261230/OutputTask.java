import java.io.*;
import java.security.MessageDigest;
import java.util.Arrays;

// Noninteractive Android test. Only writes to newly created files in a test directory.
public final class OutputTask {
    static final int WIDTH=18, HEIGHT=30, RATE=8000, NS=800, FRAMES=5;
    // Explicit digit-to-segment weights in a,b,c,d,e,f,g order.
    static final int[] W={126,48,109,121,51,91,95,112,127,123};
    static final int[][] pos={{3,1,15,4},{14,3,17,15},{14,15,17,27},
                              {3,26,15,29},{1,15,4,27},{1,3,4,15},{3,13,15,17}};
    static byte[] glyph(int digit){
        byte[] image=new byte[WIDTH*HEIGHT];
        for(int j=0;j<7;j++)if((W[digit] & (64>>j))!=0){
            int[] p=pos[j];
            for(int y=p[1];y<p[3];y++)for(int x=p[0];x<p[2];x++)image[y*WIDTH+x]=(byte)255;
        }
        return image;
    }
    static void le(OutputStream os,int n,int len)throws IOException {
        for(int i=0;i<len;i++)os.write((n>>(8*i))&255);
    }
    static void ascii(OutputStream os,String s)throws IOException {os.write(s.getBytes("US-ASCII"));}
    static OutputStream fresh(String name)throws IOException {
        File f=new File(name);
        if(!f.createNewFile())throw new IOException("existing target");
        return new BufferedOutputStream(new FileOutputStream(f));
    }
    static void emit(byte[] predicted)throws IOException {
        try(OutputStream text=fresh("digits.txt");OutputStream img=fresh("digit.pgm");
            OutputStream pcm=fresh("codes.wav"); OutputStream film=fresh("digits.y4m")){
            ascii(img,"P5\n18 30\n255\n");
            img.write(glyph(predicted[0]));
            ascii(film,"YUV4MPEG2 W18 H30 F50:1 Ip A1:1 Cmono\n");
            ascii(pcm,"RIFF"); le(pcm,36+2*NS*predicted.length,4);ascii(pcm,"WAVEfmt ");
            le(pcm,16,4);le(pcm,1,2);le(pcm,1,2);le(pcm,RATE,4);le(pcm,RATE*2,4);
            le(pcm,2,2);le(pcm,16,2);ascii(pcm,"data");le(pcm,2*NS*predicted.length,4);
            for(byte k:predicted){
                text.write(48+k);
                for(int i=0;i<NS;i++){
                    double envelope=Math.pow(Math.sin(Math.PI*i/NS),2);
                    double t=i/(double)RATE;
                    le(pcm,(int)Math.round(16000*envelope*Math.sin(2*Math.PI*(400+100*k)*t)),2);
                }
                byte[] gray=glyph(k);
                for(int frame=0;frame<FRAMES;frame++){ascii(film,"FRAME\n");film.write(gray);}
            }
        }
    }
    public static void main(String[] args)throws Exception{
        DataInputStream in=new DataInputStream(new BufferedInputStream(System.in));
        if(in.readInt()!=0x48504331||in.readInt()!=3498)throw new IOException("expected HPC1");
        for(int j=0;j<PenDevice.M;j++){PenDevice.gain[j]=in.readDouble();PenDevice.weight[j]=in.readDouble();}
        double[][] w=new double[810][192];double[] bias=new double[810];int[] ids=new int[810];
        for(int i=0;i<810;i++){
            ids[i]=in.readUnsignedByte();double step=in.readDouble();
            if(ids[i]>9||!(step>0 && step<.001))throw new IOException("weight profile");
            for(int k=0;k<192;k++){
                double c=in.readShort()*step;w[i][k]=c;bias[i]-=.25*c*c;
            }
        }
        byte[] digits=new byte[20];
        for(int j=0;j<20;j++){
            double[] x=PenDevice.encode(in);
            double best=Double.NEGATIVE_INFINITY;int id=10;
            for(int i=0;i<810;i++){
                double a=bias[i];
                for(int k=0;k<x.length;k++)a+=x[k]*w[i][k];
                if(a>best||(a==best && ids[i]<id)){id=ids[i];best=a;}
            }
            if(id>9)throw new IOException("no prediction");
            digits[j]=(byte)id;
        }
        emit(digits);
        System.out.println(PenDevice.hex(digits));
    }
}
