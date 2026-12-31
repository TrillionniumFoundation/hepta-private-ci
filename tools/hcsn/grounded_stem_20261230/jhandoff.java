// Pure Java 8 source. One process, one local inbox, no Android, IPC, network or UI calls.
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.regex.*;
import static java.nio.charset.StandardCharsets.US_ASCII;
import static java.nio.file.StandardOpenOption.*;

final class JHandoff {
    static final String SOURCE="e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386";
    static final String PLAN="e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c";
    static final String[] PHASES={"fresh","saved","unused","restored"};
    static final String[] REGIONS={"AF","AS","EU","NA","OC","SA"};
    static final class Hold extends Exception {}
    static void need(boolean ok)throws Hold { if(!ok)throw new Hold(); }
    static byte[] bytes(String s){return s.getBytes(US_ASCII);}
    static String sha(byte[] b)throws Exception {
        StringBuilder out=new StringBuilder();
        for(byte x:MessageDigest.getInstance("SHA-256").digest(b))
            out.append(Integer.toHexString((x&255)+256).substring(1));
        return out.toString();
    }
    static Path path(String n){return Paths.get(n);}
    static byte[] file(String n)throws Exception {
        Path p=path(n);
        need(Files.isRegularFile(p,LinkOption.NOFOLLOW_LINKS)&&Files.size(p)<=4096);
        return Files.readAllBytes(p);
    }
    static byte[] proposal()throws Exception {
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        for(int x;(x=System.in.read())!=-1;){need(b.size()<4096);b.write(x);}
        return b.toByteArray();
    }

    final String base;
    final String[] csv=new String[2];
    final byte[] request;
    JHandoff()throws Exception {
        String local=new String(file("identity"),US_ASCII);
        need(local.matches("[0-9a-f]{32} [AB]"));
        String who=local.substring(33);
        need(path(".").toRealPath().getFileName().toString().equals(who));
        base="J1 "+local+(who.equals("A")?" 1 ":" 2 ")+SOURCE+" "+PLAN+" ";
        request=file("rows");
        need(sha(request).equals(PLAN));
        String s=new String(request,US_ASCII);
        String[] rows=s.substring(2,s.length()-2).split("\\],\\[",-1);
        need(rows.length==6);
        StringBuilder old=new StringBuilder(),saved=new StringBuilder();
        int total=0;
        for(int j=0;j<6;j++){
            Matcher m=Pattern.compile("\"([A-Z]{2})\",100,([1-9][0-9]{2})").matcher(rows[j]);
            need(m.matches()&&m.group(1).equals(REGIONS[j]));
            int n=Integer.parseInt(m.group(2));
            need(n>100&&n%10==0);
            old.append(REGIONS[j]+",100,100,0\n");
            saved.append(REGIONS[j]+",100,"+n+","+(n-100)+"\n");
            total+=n;
        }
        need(total==860);
        csv[0]=old.toString(); csv[1]=saved.toString();
    }
    byte[] image(int n){return bytes(base+PHASES[n]+"\n"+csv[n==1?1:0]);}
    int read(String name)throws Exception{
        byte[] actual=file(name);
        for(int i=0;i<4;i++)if(Arrays.equals(actual,image(i)))return i;
        throw new Hold();
    }
    static boolean edge(int a,int b){return (a==0&&(b==1||b==2))||(a==1&&b==3);}
    static void quit(String point,String fail,int code){
        if(point.equals(fail))Runtime.getRuntime().halt(code);
    }
    void replace(String name,int n,String fail)throws Exception {
        Path tmp=path("pending");
        // Only this owner under the stable lock can have an uncommitted staging file.
        Files.deleteIfExists(tmp);
        try(FileChannel c=FileChannel.open(tmp,WRITE,CREATE_NEW)){
            ByteBuffer b=ByteBuffer.wrap(image(n));
            while(b.hasRemaining())c.write(b);
            c.force(true);
        }
        quit("pre",fail,71);
        Files.move(tmp,path(name),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
        try(FileChannel d=FileChannel.open(path("."),READ)){d.force(true);}
    }
    int reconcile()throws Exception {
        int a=read("fence"),b=read("stock");
        if(a==b)return a;
        if(edge(a,b)){replace("fence",b,"");return b;}
        if(edge(b,a)){replace("stock",a,"");return a;}
        throw new Hold();
    }
    String serve(String slot,String fail,byte[] body)throws Exception {
        int a=reconcile();
        if(slot.equals("read")){
            need(body.length==0);
            return "view "+PHASES[a]+" "+sha(image(a));
        }
        byte[] control=file(slot);
        boolean put=Arrays.equals(control,bytes(base+"apply 10 20"));
        need(put||Arrays.equals(control,bytes(base+"retire")));
        int b;
        if(put){
            // The test clock and control are provided by the trusted fixture, never by the proposal.
            String time=new String(file("clock"),US_ASCII);
            need(time.matches("1[0-9]")&&Arrays.equals(body,request)&&a<2);
            b=1;
        }else{
            need(body.length==0);
            b=a==0?2:a==1?3:a;
        }
        if(a!=b){
            need(edge(a,b));
            replace("fence",b,fail);
            quit("between",fail,72);
            replace("stock",b,"");
            quit("post",fail,73);
        }
        need(read("fence")==b&&read("stock")==b);
        return (a==b?"repeat ":"changed ")+base+PHASES[b]+" "+sha(image(b));
    }
    public static void main(String[] args)throws Exception {
        try {
            need(args.length==2&&args[0].matches("read|mail[01]")&&args[1].matches("pre|between|post|ok|queue"));
            need(path(".").toRealPath().getParent().getFileName().toString().startsWith("jhandoff-"));
            byte[] payload=proposal();
            need(file("gate").length==0);
            if(args[1].equals("queue")){System.out.println("queued");System.out.flush();}
            try(FileChannel gate=FileChannel.open(path("gate"),WRITE);FileLock lock=gate.lock()){
                need(lock.isValid());
                System.out.println(new JHandoff().serve(args[0],args[1],payload));
            }
        }catch(Hold rejected){System.out.println("hold");}
    }
}
