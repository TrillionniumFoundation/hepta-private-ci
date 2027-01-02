import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Independent read-only method inventory of the actual packaged JAR. */
public final class MonitorBytecodeAudit030 {
    static final String P="org/trillionnium/hepta/background/";
    static final String[] CLASSES={P+"ProfileTaskPolicy$MonitorRead",P+"BackgroundDisplayBroker$PublicPolicyFailureAudit",
        P+"BackgroundDisplayBroker",P+"GeneralMonitorRequestCompletion"};
    static String sha(byte[] bytes)throws Exception{
        StringBuilder s=new StringBuilder();for(byte b:MessageDigest.getInstance("SHA-256").digest(bytes))s.append(String.format("%02x",b&255));return s.toString();
    }
    public static void main(String[] args)throws Exception{
        if(args.length!=1)throw new IllegalArgumentException("one actual JAR required");
        try(JarFile jar=new JarFile(args[0])){
            for(int i=0;i<CLASSES.length;i++){
                String name=CLASSES[i];JarEntry entry=jar.getJarEntry(name+".class");
                if(entry==null){if(i==3)continue;throw new IllegalStateException("missing original class: "+name);}
                byte[] bytes;try(InputStream in=jar.getInputStream(entry)){bytes=in.readAllBytes();}
                ClassNode node=new ClassNode(Opcodes.ASM7);new ClassReader(bytes).accept(node,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
                Set<String> seen=new HashSet<>();
                for(MethodNode method:node.methods){
                    String id=method.name+method.desc;if(!seen.add(id))throw new IllegalStateException("duplicate method");
                    Textifier printer=new Textifier();method.accept(new TraceMethodVisitor(printer));StringWriter text=new StringWriter();printer.print(new PrintWriter(text));
                    byte[] raw=(method.access+"\n"+method.desc+"\n"+text).getBytes(StandardCharsets.UTF_8);
                    System.out.println("METHOD\t"+name+"\t"+id+"\t"+sha(raw)+"\t"+Base64.getEncoder().encodeToString(raw));
                }
            }
        }
    }
}
