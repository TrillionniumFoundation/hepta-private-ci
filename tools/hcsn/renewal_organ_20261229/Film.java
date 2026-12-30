package org.hepta.cinema;
import java.io.*;
import java.util.Arrays;
import java.util.TreeSet;
import java.security.MessageDigest;

public final class Film {
    static void need(boolean ok) {
        if (!ok) throw new IllegalArgumentException("invalid weight stream");
    }
    static final int N=78186;
    final int[] marks,offset,len,edges,heads,parents;
    final int[][] banks,slots;
    final String[] routes;
    static int read24(int digit) {
        need(0<=digit && digit<(1<<24));
        long weight=((long)digit)<<14;
        long result=weight*(1L<<24);
        need((result&((1L<<38)-1))==0);
        return (int)(result>>>38);
    }
    public Film(InputStream src) throws IOException {
        DataInputStream d=new DataInputStream(new BufferedInputStream(src,65536));
        need(d.readInt()==0x48434338 && d.readInt()==43234);
        int ranges=d.readInt(),n=d.readInt(),p=d.readInt();
        need(ranges==112864 && n==267164 && p==49);
        routes=new String[p+1];
        routes[0]="";
        for(int i=1;i<=p;i++){
            int r=d.readUnsignedByte();
            need(r>0 && r<=3);
            byte[] code=new byte[r];
            d.readFully(code);
            routes[i]=new String(code,"US-ASCII");
            need(routes[i].matches("[ADWGYLTRVadwgyltrv]+"));
        }
        marks=new int[ranges]; offset=new int[ranges]; len=new int[ranges];
        int end=1;
        for(int i=0;i<ranges;i++){
            int h=d.readInt(),rel=d.readUnsignedByte();
            marks[i]=(h<<8)|rel;
            offset[i]=read24(d.readInt());len[i]=read24(d.readInt());
            need(h>0 && h<=43234 && (i==0 || marks[i]>marks[i-1]));
            need(offset[i]==end && len[i]>0);
            end+=len[i];
        }
        need(end==n+1);
        edges=new int[n+1];
        for(int j=1;j<=n;j++){
            int t=read24(d.readInt());
            need(t>0 && t<=43234);
            edges[j]=t;
        }
        int nf=d.readInt();
        need(nf==3956);
        banks=new int[3][nf+1];
        for (int k=1;k<=2;k++)for(int j=1;j<=nf;j++){
            int value=read24(d.readUnsignedByte());
            need(value<=p);
            banks[k][j]=value;
        }
        need(d.readInt()==N);
        heads=new int[N];parents=new int[N];slots=new int[3][N];
        for(int j=0;j<N;j++){
            heads[j]=d.readInt();parents[j]=d.readUnsignedByte();
            need(0<=heads[j] && heads[j]<=43234 && parents[j]<=p);
            for(int k=0;k<3;k++){
                slots[k][j]=d.readUnsignedShort();
                need(slots[k][j]<=nf);
            }
        }
        need(d.read()==-1);
        d.close();
    }
    int find(int h,int rel){return Arrays.binarySearch(marks,(h<<8)|rel);}
    int route(int k,int j){
        for(int level=0;level<3;level++){
            int candidate=banks[k][slots[level][j]];
            if(candidate!=0){
                if(find(heads[j],routes[candidate].charAt(0))>=0)return candidate;
                break;
            }
        }
        return parents[j];
    }
    int[] answers(int row,int which){
        int origin=heads[row];
        String program=routes[which];
        if(origin==0 || program.isEmpty())return new int[0];
        int[] a={origin};
        for(int t=0;t<program.length();t++){
            TreeSet<Integer> next=new TreeSet<Integer>();
            for(int x:a){
                int m=find(x,program.charAt(t));
                if(m<0)continue;
                for(int j=offset[m];j<offset[m]+len[m];j++)
                    if(edges[j]!=origin)next.add(edges[j]);
            }
            int j=0;
            a=new int[next.size()];
            for(int item:next)a[j++]=item;
        }
        return a;
    }
    public interface Receiver {
        void accept(int row,int program,int[] targets) throws Exception;
    }
    public static void word(MessageDigest h,int x){
        h.update((byte)(x>>>24));h.update((byte)(x>>>16));h.update((byte)(x>>>8));h.update((byte)x);
    }
    public static String hex(byte[] b){
        StringBuilder q=new StringBuilder();
        for(byte v:b)q.append(Integer.toHexString((v&255)|256).substring(1));
        return q.toString();
    }
    public String execute(int k,Receiver sink) throws Exception {
        MessageDigest h=MessageDigest.getInstance("SHA-256");
        int changed=0,nonempty=0;
        for(int j=0;j<N;j++){
            int r=route(k,j);
            if(r!=parents[j])changed++;
            int[] out=answers(j,r);
            if(out.length>0)nonempty++;
            word(h,j);word(h,out.length);
            for(int t:out)word(h,t);
            if(sink!=null)sink.accept(j,r,out);
        }
        return hex(h.digest())+"-"+nonempty+"-"+changed;
    }
}
