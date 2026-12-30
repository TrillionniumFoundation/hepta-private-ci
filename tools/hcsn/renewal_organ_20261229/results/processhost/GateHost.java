package org.hepta.gate;
import java.io.*;
import java.nio.channels.*;
import java.util.*;
import static org.hepta.gate.ProcessField.*;

/** One paragraph or a synthetic suite. Only the generation, operation and
 * input digest are persisted. No input, feature row or answer is stored.
 */
public final class GateHost {
    static String state(int g,String input)throws Exception{
        String base=g+"|"+ID+"|"+input;
        return base+"|"+hash(base);
    }
    static void replace(File folder,String value)throws Exception{
        File dest=new File(folder,"receipt");
        File tmp=File.createTempFile("gate",".pending",folder);
        try{
            try(FileOutputStream f=new FileOutputStream(tmp)){
                f.write(value.getBytes(UTF));f.getFD().sync();
            }
            need(tmp.renameTo(dest));
        }finally{if(tmp.exists())need(tmp.delete());}
    }
    public static String run(File folder,byte[] weights,byte[] packet,String operation)throws Exception{
        need(folder.isDirectory()&&packet.length>0&&packet.length<65536);
        ProcessField net=new ProcessField(weights);
        String id=hash(packet);
        File marker=new File(folder,"receipt");
        int generation;
        try(RandomAccessFile f=new RandomAccessFile(new File(folder,"lease"),"rw");FileLock lock=f.getChannel().lock()){
            generation=-1;
            if(marker.exists()){
                String stored;
                try(InputStream in=new FileInputStream(marker)){stored=new String(read(in),UTF);}
                for(int i=0;i<=2;i++)if(stored.equals(state(i,id)))generation=i;
                need(generation>=0);
            }
            boolean change=false;
            switch(operation){
                case "init":need(generation==-1);generation=0;change=true;break;
                case "select":need(generation==0);generation=1;change=true;break;
                case "retain":need(generation==1);break;
                case "undo":need(generation==1);generation=2;change=true;break;
                case "reopen":need(generation==2);break;
                default: throw new IllegalArgumentException("operation");
            }
            StringBuilder trace=new StringBuilder(),values=new StringBuilder();
            int total=0,rows=0;
            String data=new String(packet,UTF);need(data.endsWith("\n"));
            String[] pp=data.substring(0,data.length()-1).split("\n",-1);
            for(String p:pp){
                String[] fields=p.split("\\|",-1);need(fields.length>=2);
                ProcessField.Row[] out=net.evaluate(fields[0],Arrays.copyOfRange(fields,1,fields.length),generation==1);
                total++;
                for(ProcessField.Row x:out){trace.append(x.trace);values.append(x.visible).append('\n');rows++;}
            }
            if(change)replace(folder,state(generation,id));
            return generation+","+total+","+rows+","+id+","+net.decision+","+hash(trace.toString())+","+hash(values.toString());
        }
    }
    public static void main(String[] args)throws Exception{
        need(args.length==4);
        try(InputStream w=new FileInputStream(args[0]);InputStream in=new FileInputStream(args[1])){
            try{System.out.println(run(new File(args[2]),read(w),read(in),args[3]));}
            catch(IllegalArgumentException e){System.out.println("REJECTED");}
        }
    }
}