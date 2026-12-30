import java.io.InputStream;
import java.io.EOFException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.util.Arrays;

/** Pinned, offline selective readout. There are no Android calls, network or file I/O. */
public final class HeptaCue {
    static final String K="9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5";
    static final String D="065dda1ffa7ed8ac9a798db39d17cbfa5a03308fb0496cda8d31d65a98c4b950";
    static final String T="aa1449ca4c175d848ae963223b3f4d83dfd3f5a8549c902dbf7f301d7a63872d";
    static void require(boolean ok) { if (!ok) throw new IllegalArgumentException(); }
    static String hex(byte[] data) {
        String digits="0123456789abcdef";
        StringBuilder s=new StringBuilder();
        for (byte b:data) s.append(digits.charAt((b&255)>>>4)).append(digits.charAt(b&15));
        return s.toString();
    }
    static ByteBuffer frame(InputStream in,int count,String pin) throws Exception {
        byte[] buf=new byte[count];
        int at=0;
        while(at<count) {
            int got=in.read(buf,at,count-at);
            if(got<=0) throw new EOFException();
            at+=got;
        }
        require(hex(MessageDigest.getInstance("SHA-256").digest(buf)).equals(pin));
        return ByteBuffer.wrap(buf).order(ByteOrder.LITTLE_ENDIAN);
    }
    static int[] vector(ByteBuffer b) {
        int[] x=new int[384];
        for(int k=0;k<x.length;k++) {
            x[k]=b.getInt();
            require(x[k]>=-(1<<24) && x[k]<=1<<24);
        }
        return x;
    }
    static long dot(int[] x,int[] w) {
        long value=0;
        for(int i=0;i<384;i++) value+=(long)x[i]*w[i];
        return value;
    }
    static int mask(long[] a,long tau) {
        int best=0;
        for(int i=1;i<10;i++) if(a[i]>a[best]) best=i;
        for(int j=0;j<10;j++) if(j!=best && a[best]-a[j]<=tau) return 0;
        return 1<<best;
    }
    static int label(int bits) {
        require((bits&(bits-1))==0 && bits>=0 && bits<=1023);
        return bits==0 ? -1 : Integer.numberOfTrailingZeros(bits);
    }
    static int fuse(int[] a,int[] b,int[] c,boolean edited) {
        int p=a[0]&b[0]&c[0];
        if(!edited) return label(p);
        int q=a[1]&b[1]&c[1];
        int all=q|a[2]|b[2]|c[2];
        return label(all==1023 ? p|q : p);
    }
    static int[][][] model(int[][][] w,int[][] ids,long[] tau,int[][][] x,boolean edit) {
        int[][][] out=new int[3][20][3];
        for(int m=0;m<3;m++) for(int i=0;i<20;i++) {
            long[] a=new long[10];
            Arrays.fill(a,Long.MIN_VALUE);
            for(int j=0;j<40;j++) {
                int c=ids[m][j];
                a[c]=Math.max(a[c],dot(x[m][i],w[m][j]));
            }
            int[] r=out[m][i];
            r[0]=mask(a,0);
            if(!edit) continue;
            long top=a[0];
            for(long score:a) top=Math.max(score,top);
            for(int j=0;j<10;j++) if(top-a[j]>tau[m]) r[2]|=1<<j;
            for(int j=40;j<w[m].length;j++) {
                int c=ids[m][j];
                a[c]=Math.max(a[c],dot(x[m][i],w[m][j]));
            }
            r[1]=mask(a,tau[m]);
        }
        return out;
    }
    static int[] aligned(int[][][] state,boolean edit) {
        int[] out=new int[20];
        for(int j=0;j<20;j++) out[j]=fuse(state[0][j],state[1][j],state[2][j],edit);
        return out;
    }
    static String accept(InputStream in) throws Exception {
        ByteBuffer keys=frame(in,184320,K),d=frame(in,44617,D),t=frame(in,92160,T);
        require(in.read()==-1);
        byte[] tag=new byte[8];
        d.get(tag);
        require(Arrays.equals(tag,"HSCDEL01".getBytes("US-ASCII")));
        int[][][] w=new int[3][][];
        int[][] ids=new int[3][];
        long[] tau=new long[3];
        for(int m=0;m<3;m++) {
            int n=d.getInt();
            require(n==(m==0?18:m==1?11:0));
            tau[m]=d.getLong();
            require(tau[m]>0 && tau[m]<=384L*(1L<<48));
            w[m]=new int[n+40][];
            ids[m]=new int[n+40];
            for(int j=0;j<40+n;j++) {
                ids[m][j]=(j<40?j%10:d.get()&255);
                require(ids[m][j]<10);
            }
            for(int j=0;j<40+n;j++) w[m][j]=vector(j<40?keys:d);
        }
        int[][][] x=new int[3][20][];
        for(int g=0;g<2;g++) for(int m=0;m<3;m++) for(int i=0;i<10;i++) x[m][10*g+i]=vector(t);
        require(!keys.hasRemaining()&&!d.hasRemaining()&&!t.hasRemaining());
        int[][][] base=model(w,ids,tau,x,false);
        int[][][] child=model(w,ids,tau,x,true);
        int[] p=aligned(base,false),q=aligned(child,true);
        MessageDigest hash=MessageDigest.getInstance("SHA-256");
        int old=0,now=0;
        for(int a=0;a<20;a++) for(int b=0;b<20;b++) for(int c=0;c<20;c++) {
            int u=fuse(base[0][a],base[1][b],base[2][c],false);
            int v=fuse(child[0][a],child[1][b],child[2][c],true);
            require(u<0||u==v);
            hash.update((byte)u);
            hash.update((byte)v);
            if(u>=0) old++;
            if(v>=0) now++;
        }
        for(int m=0;m<3;m++) {
            w[m]=Arrays.copyOf(w[m],40);
            ids[m]=Arrays.copyOf(ids[m],40);
        }
        int[][][] restored=model(w,ids,tau,x,false);
        require(Arrays.deepEquals(base,restored));
        return "{\"authority\":\"DENY_ALL\",\"ok\":true,\"parent\":"+Arrays.toString(p)+
                ",\"child\":"+Arrays.toString(q)+",\"restored\":"+Arrays.toString(aligned(restored,false))+
                ",\"all_old\":"+old+",\"all_new\":"+now+",\"pair_digest\":\""+hex(hash.digest())+"\"}";
    }
    public static void main(String[] args) {
        try {
            require(args.length==0);
            System.out.println(accept(System.in));
        } catch(Exception e) {
            System.out.println("{\"authority\":\"DENY_ALL\",\"ok\":false}");
        }
    }
}
