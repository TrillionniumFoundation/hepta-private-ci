package lab.hepta.eye;

import java.util.Arrays;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.charset.StandardCharsets;

/** One fixed comparison on two detached renderers. All inputs are lab constants. */
final class Pair {
    static final long FIRST=59385813209L,WITNESS=26741525712094413L;
    final MessageDigest digest;
    final int[][] stats=new int[15][13];
    final Lab.Surface surface;
    Pair(Lab.Surface s) {
        surface=s;
        try { digest=MessageDigest.getInstance("SHA-256"); }
        catch(NoSuchAlgorithmException impossible) {throw new IllegalStateException(impossible);}
    }
    private PixelFault trial(int group,int arm,int index,int step,int col,int value) {
        int overlay=group==1?PixelFault.SINGLE:group==2?PixelFault.FIRST4:
            group==3?PixelFault.PERMANENT:group==5?PixelFault.HIDE_FLAG:PixelFault.CLEAN;
        int mode=group==4?5:group==6?0:1;
        long seed=(group==2?WITNESS:FIRST)+31L*index;
        String goal=Lens.TARGET[index];
        PixelFault p=new PixelFault(surface,overlay,step,col,value);
        int noise=group==2?0:1;
        int[] v=arm==2 ? Lab.trialSparse(p,seed,Sparse.EARLY,mode,noise,goal):
            Lab.trialRobust(p,seed,arm,mode,noise,goal);
        Lab.need(v[3]==p.actions.length() && v[3]<=20 && v[7]==v[3]+1 && v[6]==v[16] && v[10]==1);
        if(group==1) Lab.need(p.changes==1);
        int pos=arm==2?14:7*arm+group;
        int[] r=stats[pos];
        r[0]++; r[1]+=v[0]; r[2]+=v[1]; r[3]+=v[9]; r[4]+=v[3];
        r[5]=Math.max(r[5],v[3]); r[6]+=v[14]; r[7]+=v[15];
        r[8]+=v[6]; r[9]+=v[5]; r[10]+=1-v[8];
        r[11]+=v[17]+v[18];
        // Staged storage can be different from the display.
        r[12]+=(v[9]==1 && v[2]==1 && v[5]==1 && v[8]==1 &&
                v[12]==Integer.parseInt(goal))?1:0;
        String detail=Arrays.toString(new int[]{group,arm,index,step,col,value,p.changes})+
                "/"+goal+"/"+seed+"/"+Arrays.toString(v)+"/"+p.actions+
                "/"+Arrays.toString(Arrays.copyOf(p.truth,v[7]))+
                "/"+Arrays.toString(Arrays.copyOf(p.shown,v[7]))+"\n";
        digest.update(detail.getBytes(StandardCharsets.US_ASCII));
        return p;
    }
    private void panel(int i,int arm) {
        PixelFault clean=trial(0,arm,i,-1,-1,-1);
        int opportunities=0;
        for(int step=1;step<clean.actions.length();step++) {
            String display=clean.truth[step];
            for(int j=0;j+1<display.length();j++) {
                int old=display.charAt(j+1)-'0';
                int y=(old+1+(i+step+j)%9)%10;
                PixelFault change=trial(1,arm,i,step,j,y);
                Lab.need(change.actions.substring(0,step).equals(clean.actions.substring(0,step)));
                opportunities++;
            }
        }
        Lab.need(opportunities==37);
        for(int g=2;g<7;g++) trial(g,arm,i,-1,-1,-1);
    }
    static String test(Lab.Surface canvas) {
        Pair p=new Pair(canvas);
        for(int i=0;i<Lens.TARGET.length;i++) {
            p.panel(i,0);
            p.panel(i,1);
            p.trial(2,2,i,-1,-1,-1);
        }
        StringBuilder h=new StringBuilder(64);
        for(byte b:p.digest.digest()) h.append(Integer.toHexString(256+(b&255)).substring(1));
        return "{\"observed_sha256\":\""+h+"\",\"stats\":"+Arrays.deepToString(p.stats)+"}";
    }
}
