// Pure local projector. The parent relays exactly one request while the local gate is held.
import java.io.*;
import java.nio.channels.*;
import java.nio.file.*;
import java.util.*;
import static java.nio.file.StandardOpenOption.WRITE;

final class JGuard {
    static final int[][] PAIRS={{0,0},{1,0},{2,0},{3,0},{2,1},{2,2},{2,3}};
    static void need(boolean ok)throws JHandoff.Hold {JHandoff.need(ok);}
    static String line()throws Exception {
        StringBuilder b=new StringBuilder();
        for(;;){
            int i=System.in.read();
            if(i==10)return b.toString();
            need(i>=32&&i<127&&b.length()<4096);
            b.append((char)i);
        }
    }
    static boolean ancestor(int v,int target){
        return v==target||v==0||(v==1&&target==3);
    }
    static String command(JHandoff j,String slot,String body)throws Exception {
        if(slot.equals("sync")||slot.equals("read")){
            need(body.isEmpty());return slot;
        }
        byte[] token=JHandoff.file(slot);
        if(Arrays.equals(token,JHandoff.bytes(j.base+"retire"))){
            need(body.isEmpty());return "stop";
        }
        need(Arrays.equals(token,JHandoff.bytes(j.base+"apply 10 20")));
        need(new String(JHandoff.file("clock"),"US-ASCII").matches("1[0-9]"));
        need(Arrays.equals(JHandoff.bytes(body),j.request));return "put";
    }
    static String project(JHandoff j,String slot,String fail,String body)throws Exception {
        int f=j.read("fence"),s=j.read("stock");
        int t=new String(JHandoff.file("identity"),"US-ASCII").endsWith(" A")?0:1;
        String cmd=command(j,slot,body);
        String q="J2 "+j.base.substring(3)+UUID.randomUUID().toString()+" "+cmd+" "+f+" "+s;
        System.out.println(q);System.out.flush();
        String reply=line();
        need(reply.startsWith(q+" "));
        String suffix=reply.substring(q.length()+1);
        need(suffix.matches("[0-6] [0-6] (sync|read|changed|repeat)"));
        int g=suffix.charAt(0)-'0',h=suffix.charAt(2)-'0';
        String status=suffix.substring(4);
        int v=PAIRS[g][t],w=PAIRS[h][t];
        need(PAIRS[g][1-t]==PAIRS[h][1-t]&&ancestor(f,v)&&ancestor(s,v));
        if(cmd.equals("sync")){
            need(g==h&&status.equals("sync"));
        }else{
            need(f==v&&s==v);
            if(cmd.equals("read"))need(g==h&&status.equals("read"));
            else{
                need(t==0||PAIRS[g][0]==2);
                if(cmd.equals("put"))need(v<=1&&w==1);
                else need(w==(v<2?v+2:v));
                need(status.equals(v==w?"repeat":"changed"));
            }
        }
        // A stale local reply can never initiate a change. A fresh probe is mandatory.
        need(f==j.read("fence")&&s==j.read("stock")&&command(j,slot,body).equals(cmd));
        if(f!=w)j.replace("fence",w,fail);
        JHandoff.quit("between",fail,72);
        if(s!=w)j.replace("stock",w,"");
        JHandoff.quit("post",fail,73);
        need(j.read("stock")==w&&j.read("fence")==w);
        String phase=JHandoff.PHASES[w],sha=JHandoff.sha(j.image(w));
        if(cmd.equals("sync"))return "aligned";
        if(cmd.equals("read"))return "view "+phase+" "+sha;
        return status+" "+j.base+phase+" "+sha;
    }
    public static void main(String[] args)throws Exception {
        try{
            need(args.length==2&&args[0].matches("read|sync|mail[01]")&&args[1].matches("pre|between|post|ok"));
            need(Paths.get(".").toRealPath().getParent().getFileName().toString().startsWith("jguard-"));
            String input=line();
            need(JHandoff.file("gate").length==0);
            try(FileChannel gate=FileChannel.open(Paths.get("gate"),WRITE);FileLock lock=gate.lock()){
                need(lock.isValid());
                System.out.println(project(new JHandoff(),args[0],args[1],input));
            }
        }catch(JHandoff.Hold denied){System.out.println("hold");}
    }
}
