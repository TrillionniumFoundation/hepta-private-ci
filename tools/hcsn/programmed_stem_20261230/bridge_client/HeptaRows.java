import java.util.Arrays;
import java.io.InputStream;
import java.io.DataInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;

/** Bounded integer fixture only. No files, apps, device state or persistent journal. */
public final class HeptaRows {
    static final String PIN="052cef9d46121c38e85d167257d07187462281437febe07daa942edb7383272f";
    static final int LENGTH=1428, N=8, M=16;
    static final String PRE="{\"authority\":\"DENY_ALL\",\"external_actions\":0,\"ok\":";
    static void check(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }
    static boolean valid(int c,int v) {
        switch (c) {
            case 0:return v>=101 && v<=108;
            case 1:return v>=11 && v<=13;
            case 2:return v>=0 && v<=100;
            case 3:return v>=2000 && v<=2099;
            default:return false;
        }
    }
    static void syntax(int[] p) {
        if (p[0]==-1) {
            for (int k:p) check(k==-1);
            return;
        }
        int op=p[0],col=p[1],key=p[2],f=p[3],cmp=p[4],val=p[5],rank=p[6],a=p[7],b=p[8];
        check(op>=0 && op<=6);
        if (f==-1) check(cmp==-1 && val==0);
        else check(f>=1 && f<=3 && cmp>=0 && cmp<=2 && valid(f,val));
        if (op==6) check(col==-1);
        else check(col>=0 && col<=3);
        if (op<=1 || op==6) check(key==2 || key==3);
        else check(key==-1);
        check(rank>=1 && rank<=(op<=3?5:1));
        check(op>=4 ? valid(0,a) : a==0);
        check(op==6 ? valid(0,b) && a!=b : b==0);
    }
    static int locate(int[][] rows,int[] match,int n,int id) {
        for (int i=0;i<n;i++) if (rows[match[i]][0]==id) return i;
        return -1;
    }
    static int[] run(int[][] rows,int[] p,int[] other) {
        if (p[0]<0 || other[0]<0) return new int[]{1,0};
        if (!Arrays.equals(p,other)) return new int[]{2,0};
        int op=p[0],out=p[1],key=p[2],f=p[3],cmp=p[4],val=p[5],rank=p[6];
        int[] match=new int[N];
        int n=0;
        for (int i=0;i<N;i++) {
            if (f>=0) {
                int d=rows[i][f];
                boolean take=(cmp==0 ? d==val : cmp==1 ? d>val : d<val);
                if (!take) continue;
            }
            match[n++]=i;
        }
        int pos=-1;
        if (op<=1) {
            // Sort an independent key vector. Rank distinct values, then reject a duplicate hit.
            int[] keys=new int[n];
            for (int i=0;i<n;i++) keys[i]=rows[match[i]][key];
            Arrays.sort(keys);
            int seen=0;
            for (int i=0;i<n;i++) {
                int k=op==0?n-1-i:i;
                if (i>0 && keys[k]==keys[k+(op==0?1:-1)]) continue;
                if (++seen!=rank) continue;
                for (int j=0;j<n;j++) if (rows[match[j]][key]==keys[k]) {
                    if (pos>=0) return new int[]{4,0};
                    pos=j;
                }
                break;
            }
        } else if (op<=3) {
            pos=op==2?rank-1:n-rank;
        } else {
            int a=locate(rows,match,n,p[7]);
            if (a<0) return new int[]{3,0};
            if (op==6) {
                int b=locate(rows,match,n,p[8]);
                if (b<0) return new int[]{3,0};
                return new int[]{0,Math.abs(rows[match[a]][key]-rows[match[b]][key])};
            }
            pos=a+(op==4?1:-1);
        }
        if (pos<0 || pos>=n) return new int[]{3,0};
        return new int[]{0,rows[match[pos]][out]};
    }
    static boolean put(int[] pending,int id,int value) {
        if (pending[id]!=-1) return false;
        pending[id]=value;
        return true;
    }
    static String evaluate(InputStream raw) throws Exception {
        DataInputStream data=new DataInputStream(raw);
        byte[] msg=new byte[LENGTH];
        data.readFully(msg);
        check(data.read()==-1);
        MessageDigest h=MessageDigest.getInstance("SHA-256");
        h.update(msg,0,LENGTH-32);
        check(MessageDigest.isEqual(h.digest(),Arrays.copyOfRange(msg,LENGTH-32,LENGTH)));
        ByteBuffer b=ByteBuffer.wrap(msg).order(ByteOrder.LITTLE_ENDIAN);
        for (char c:"HTRBR001".toCharArray()) check(b.get()==(byte)c);
        for (int i=0;i<64;i+=2) check((b.get()&255)==Integer.parseInt(PIN.substring(i,i+2),16));
        check(b.getInt()==N && b.getInt()==4 && b.getInt()==M);
        int[][] rows=new int[N][4];
        boolean[] used=new boolean[10000];
        for (int[] row:rows) {
            for (int j=0;j<4;j++) check(valid(j,row[j]=b.getInt()));
            check(!used[row[0]]);
            used[row[0]]=true;
        }
        Arrays.fill(used,false);
        int[] ids=new int[M];
        int[][][] ops=new int[M][2][9];
        for (int i=0;i<M;i++) {
            int id=ids[i]=b.getInt();
            check(id>=1 && id<=9999 && !used[id]);
            used[id]=true;
            for (int[] p:ops[i]) {
                for (int k=0;k<p.length;k++) p[k]=b.getInt();
                syntax(p);
            }
        }
        check(b.position()==LENGTH-32);
        int[][] results=new int[M][];
        int[] pending=new int[10000];
        Arrays.fill(pending,-1);
        StringBuilder out=new StringBuilder(PRE+"true,\"results\":[");
        int applied=0;
        for (int step=0;step<2;step++) {
            int n=0;
            for (int j=0;j<M;j++) {
                int[] z=run(rows,ops[j][0],ops[j][1]);
                if (step==0) {
                    results[j]=z;
                    if (j!=0) out.append(',');
                    out.append('[').append(ids[j]).append(',').append(z[0]).append(',').append(z[1]).append(']');
                } else check(Arrays.equals(results[j],z));
                if (z[0]==0) {
                    check(put(pending,ids[j],z[1]));
                    check(!put(pending,ids[j],z[1]+1) && pending[ids[j]]==z[1]);
                    n++;
                }
            }
            if (step==0) applied=n;
            else check(n==applied);
            for (int j=M-1;j>=0;j--) if (results[j][0]==0) {
                check(pending[ids[j]]==results[j][1]);
                pending[ids[j]]=-1;
            }
            for (int x:pending) check(x==-1);
        }
        return out.append("],\"accepted\":").append(applied)
            .append(",\"replays_rejected\":").append(2*applied)
            .append(",\"undo\":").append(2*applied)
            .append(",\"passes\":2,\"empty\":true}").toString();
    }
    public static void main(String[] args) {
        try {
            check(args.length==0);
            System.out.println(evaluate(System.in));
        } catch (Exception ex) {
            System.out.println(PRE+"false}");
        }
    }
}
