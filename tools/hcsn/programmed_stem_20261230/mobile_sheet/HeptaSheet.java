import java.io.InputStream;
import java.security.MessageDigest;
import java.util.Arrays;

/** One fixed proposal fixture, one private ledger, no host or device operations. */
public final class HeptaSheet {
    private static final int ROWS=12, COLS=4, STEPS=96, WIDTH=8;
    private static final String MODEL="1a0717a44db7bf9491f1aca494a2607767f10e5255e016359791ec4f956e13df";
    private static final String FRAME="a60e9196ade76a1a146733178f232f244ccc694dc8c42f13dced7b0d3f2f8fa8";
    private static final String HEADER="{\"schema\":\"hepta.lab.mobile-sheet.v1\","+
        "\"authority\":\"DENY_ALL\",\"external_actions\":0,\"persisted\":false";
    private static final String HEX="0123456789abcdef";

    private static void require(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }

    private static String hex(byte[] data) {
        StringBuilder s=new StringBuilder(2*data.length);
        for (byte b:data) {
            s.append(HEX.charAt((b>>>4)&15));
            s.append(HEX.charAt(b&15));
        }
        return s.toString();
    }

    private static String digest(long[] data) throws Exception {
        MessageDigest hash=MessageDigest.getInstance("SHA-256");
        for (long x:data) {
            for (int k=0;k<8;++k) hash.update((byte)(x>>>(8*k)));
        }
        return hex(hash.digest());
    }

    private static byte[] read(InputStream in) throws Exception {
        byte[] msg=new byte[40+2*STEPS];
        int pos=0;
        while (pos<msg.length) {
            int count=in.read(msg,pos,msg.length-pos);
            require(count>0);
            pos+=count;
        }
        require(in.read()==-1);
        require(Arrays.equals(Arrays.copyOf(msg,8),new byte[]{72,83,84,65,66,76,69,49}));
        require(MODEL.equals(hex(Arrays.copyOfRange(msg,8,40))));
        for (int p=40;p<msg.length;p+=2) {
            require(0<=msg[p] && msg[p]<=5 && 0<=msg[p+1] && msg[p+1]<COLS);
        }
        require(FRAME.equals(hex(MessageDigest.getInstance("SHA-256").digest(msg))));
        return msg;
    }

    private static long[] sheet() {
        long[] data=new long[ROWS*COLS];
        for (int r=0;r<ROWS;++r) {
            for (int c=0;c<COLS;++c) {
                data[r*COLS+c]=((r+3L)*(c+5L)*17L+11L*c)%97L-35L+4L*r;
            }
        }
        return data;
    }

    // Journal rows are op, column, prior step, prior n, prior d, new step, new n, new d.
    private static long[] execute(byte[] msg,long[] data,long[] state) {
        long[] log=new long[STEPS*WIDTH];
        for (int i=0;i<STEPS;++i) {
            int op=msg[40+2*i], c=msg[41+2*i];
            long first=data[c], max=first, min=first, count=0, sum=0;
            for (int r=0;r<ROWS;++r) {
                long x=data[r*COLS+c];
                min=Math.min(min,x);
                max=Math.max(max,x);
                sum+=x;
                ++count;
            }
            long n,d=1;
            switch (op) {
                case 0: n=first; break;
                case 1: n=max; break;
                case 2: n=min; break;
                case 3: n=count; break;
                case 4: n=sum; break;
                case 5: n=sum; d=count; break;
                default: throw new IllegalArgumentException();
            }
            int w=i*WIDTH, slot=3*c;
            log[w]=op;
            log[w+1]=c;
            System.arraycopy(state,slot,log,w+2,3);
            log[w+5]=i+1L;
            log[w+6]=n;
            log[w+7]=d;
            System.arraycopy(log,w+5,state,slot,3);
        }
        return log;
    }

    private static int rollback(long[] state,long[] log) {
        int steps=0;
        for (int i=STEPS-1;i>=0;--i) {
            int w=i*WIDTH;
            int slot=3*(int)log[w+1];
            require(log[w+5]==i+1L);
            for (int j=0;j<3;++j) require(state[slot+j]==log[w+5+j]);
            System.arraycopy(log,w+2,state,slot,3);
            ++steps;
        }
        for (long cell:state) require(cell==0L);
        return steps;
    }

    static String evaluate(InputStream in) throws Exception {
        byte[] msg=read(in);
        long[] source=sheet();
        String table=digest(source);
        long[] state=new long[3*COLS];
        long[] first=execute(msg,source,state);
        long[] checkpoint=state.clone();
        int undone=rollback(state,first);
        require(undone==STEPS && !Arrays.equals(checkpoint,state));
        long[] replay=execute(msg,source,state);
        require(Arrays.equals(state,checkpoint) && Arrays.equals(first,replay));
        require(digest(source).equals(table));
        StringBuilder results=new StringBuilder("[");
        for (int i=0;i<STEPS;++i) {
            if (i!=0) results.append(',');
            int offset=i*WIDTH+6;
            results.append('[').append(replay[offset]).append(',').append(replay[offset+1]).append(']');
        }
        results.append(']');
        return HEADER+",\"ok\":true,\"model_sha256\":\""+MODEL+"\",\"frame_sha256\":\""+FRAME+
            "\",\"table_sha256\":\""+table+"\",\"trace_sha256\":\""+digest(replay)+
            "\",\"steps\":"+STEPS+",\"rollback_steps\":"+undone+
            ",\"restored_empty\":true,\"replay_equal\":true,\"results\":"+results+"}";
    }

    public static void main(String[] args) {
        try {
            require(args.length==0);
            System.out.println(evaluate(System.in));
        } catch (Exception e) {
            System.out.println(HEADER+",\"ok\":false}");
        }
    }
}
