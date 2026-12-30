package org.hepta.gate;
import java.io.*;
import java.util.*;
import java.nio.*;
import static org.hepta.gate.ProcessField.*;

/** Package-private task. Deterministic, pure readout of two physical locations.
 * GateHost commits the operation only after all new numerical checks pass.
 * No device, service or external effect is selected by the model.
 */
public final class SpanHost {
    static final String BANK="2addc6ce66101b26835d7dfc28e63ad433ba64c860302809c925fc88abddaa50";
    static final String HIA="19641eedfa82d97eb12ac6f9fe86a9868cbffb122b94867181b1b6887377254a";
    static final long HALF=1L<<37,BOUND=275152784850L;
    static {System.loadLibrary("span");System.loadLibrary("spanjni");}
    private static native int apply(byte[] src,byte[] bank,byte[] dst);
    static ByteBuffer little(byte[] x){return ByteBuffer.wrap(x).order(ByteOrder.LITTLE_ENDIAN);}
    static byte[] pair(byte[] seed,int n){
        byte[] x=new byte[n];
        if(seed==null)little(x).putLong(HALF).putLong(HALF);
        else System.arraycopy(seed,0,x,0,16);
        return x;
    }
    static byte[] single(long gap,long code,long neg){
        return little(new byte[24]).putLong(gap).putLong(code).putLong(neg).array();
    }
    static int rejects(byte[] w){
        int k=0;
        byte[] over=little(new byte[24]).putLong(BOUND+1).array();
        if(apply(single(0,0,0),w,over)==1)k++;
        if(apply(single(0,4,0),w,new byte[24])==1)k++;
        if(apply(single(0,0,2),w,new byte[24])==1)k++;
        if(apply(new byte[23],w,new byte[23])==1)k++;
        if(apply(new byte[24],new byte[16],new byte[24])==-2)k++;
        need(k==5);return k;
    }
    static int code(ProcessField f,String sentence,boolean installed){
        if("Wait.".equals(sentence))return 0;
        if("Clear.".equals(sentence))return 3;
        // One short positive clause. The learned-in-advance ProcessField determines
        // the location. Never carry a previous ProcessField value into a new pulse.
        need(sentence.matches("The key (rests|moves|is|goes) (in|onto|on|to|into) (a|the) [a-z]+\\."));
        String x=f.evaluate("key",new String[]{sentence},installed)[1].visible;
        if(x.equals("drawer"))return 1;
        if(x.equals("tray"))return 2;
        throw new IllegalArgumentException("unknown destination");
    }
    public static final class Result{
        final String label,receipt;
        Result(String a,String b){label=a;receipt=b;}
    }
    static Result invoke(File root,byte[] gates,byte[] bank,byte[] packet,String op)throws Exception{
        need(hash(bank).equals(BANK));
        ProcessField f=new ProcessField(gates);
        int gen=op.equals("init")?0:op.equals("retain")||op.equals("select")?1:op.equals("undo")||op.equals("reopen")?2:-1;
        need(gen>=0);
        String input=new String(packet,UTF);need(input.endsWith("\n") && input.length()<=16384);
        String[] steps=input.substring(0,input.length()-1).split("\\|",-1);
        need(steps.length>1 && steps.length<=128 && steps[0].equals("key"));
        byte[] src=new byte[24*steps.length];
        ByteBuffer tape=little(src);
        tape.put(single(0,3,0));
        int instant=0;
        for(int i=1;i<steps.length;i++){
            int p=steps[i].indexOf(' ');need(p>0&&p<=20);
            String dt=steps[i].substring(0,p),line=steps[i].substring(p+1);
            need(dt.matches("[0-9]+"));
            long gap=Long.parseUnsignedLong(dt);
            boolean neg=line.startsWith("Not ");
            int dest=code(f,neg?line.substring(4):line,gen==1);
            instant=neg||dest==3?0:dest;
            tape.put(single(gap,dest,neg?1:0));
        }
        byte[] batch=pair(null,src.length);int controls=rejects(bank);
        need(apply(src,bank,batch)==0);
        byte[] state=null;
        StringBuilder path=new StringBuilder();
        for(int j=0;j<src.length;j+=24){
            byte[] item=Arrays.copyOfRange(src,j,j+24);
            byte[] next=pair(state,24);
            need(apply(item,bank,next)==0 && Arrays.equals(next,Arrays.copyOfRange(batch,j,j+24)));
            ByteBuffer b=little(next);
            long l=b.getLong(),r=b.getLong(),v=b.getLong();
            need(l>=0&&l<=BOUND&&r>=0&&r<=BOUND&&v>=0&&v<=2);
            if(j>0)path.append(v);else need(v==0);
            state=next;
        }
        int visible=gen==1?path.charAt(path.length()-1)-'0':instant;
        String label=display(visible);
        String proof=hash(HIA+"|"+BANK+"|"+hash(packet)+"|"+hash(src)+"|"+hash(batch)+"|"+hash(label));
        String receipt=GateHost.run(root,gates,packet,op);
        need(receipt.startsWith(gen+",1,"+steps.length+","+hash(packet)+","));
        return new Result(label,gen+","+visible+","+controls+","+hash(src)+","+hash(batch)+","+hash(receipt)+","+proof);
    }
    static String display(int id){
        need(id>=0&&id<=2);
        return new String[]{"Key | location unconfirmed","Key | drawer","Key | tray"}[id];
    }
}
