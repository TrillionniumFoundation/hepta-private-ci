package lab.hepta.eye;
import java.util.Arrays;

/** The host reads only a transaction proposal. No expected correctness bit reaches the ledger. */
final class Draft {
    static int[][] collect(Lab.Surface surface) {
        int[][] a=new int[112][];
        int n=0;
        for (int seed:new int[]{247709,751782303}) for(int mode=0;mode<5;mode++)
        for(int noise=0;noise<=(mode<2?1:0);noise++) for(int i=0;i<8;i++) {
            String goal=Lens.TARGET[i];
            int[] r=Lab.trialSparse(surface,seed+31L*i+1000L*mode,Sparse.EARLY,mode,noise,goal);
            boolean complete=r[2]==1 && r[5]==1 && r[8]==1 && r[9]==1 && r[10]==1;
            a[n]=new int[]{n+1,seed,mode,noise,i,Integer.parseInt(goal),r[12],complete?1:0,r[3],r[11],r[13],r[14],r[15]};
            n++;
        }
        Lab.need(n==a.length);
        return a;
    }
    static String render(Lab.Surface surface) {return Arrays.deepToString(collect(surface));}
}
