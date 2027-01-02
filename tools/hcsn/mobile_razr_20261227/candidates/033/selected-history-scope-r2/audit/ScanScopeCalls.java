import java.util.*;import java.util.zip.*;import java.nio.file.*;import java.io.*;
import jdk.internal.org.objectweb.asm.*;
public final class ScanScopeCalls {
 static String q(String s){return"\""+s.replace("\\","\\\\").replace("\"","\\\"")+"\"";}
 public static void main(String[]args)throws Exception{
  List<String> rows=new ArrayList<>();
  try(ZipFile z=new ZipFile(args[0])){
   Enumeration<? extends ZipEntry> e=z.entries();
   while(e.hasMoreElements()){ZipEntry entry=e.nextElement();if(!entry.getName().startsWith("org/trillionnium/hepta/background/")||!entry.getName().endsWith(".class"))continue;
    byte[]bytes;try(InputStream in=z.getInputStream(entry)){bytes=in.readAllBytes();}
    ClassReader r=new ClassReader(bytes);
    r.accept(new ClassVisitor(Opcodes.ASM8){
     String owner;
     public void visit(int v,int a,String n,String sig,String sup,String[]ifs){owner=n;}
     public MethodVisitor visitMethod(int a,String n,String d,String sig,String[]ex){
      return new MethodVisitor(Opcodes.ASM8){
       public void visitMethodInsn(int op,String to,String name,String desc,boolean itf){
        boolean match=to.equals("org/trillionnium/hepta/background/SelectedUnassignedRecents")&&name.equals("detect")
          ||to.equals("org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence")&&name.equals("inspectHistoryCandidates")
          ||to.equals("org/trillionnium/hepta/background/PublicDormantRecentRead")&&(name.equals("physicalScopeSelectedIfPresent")||name.equals("taskLocationScopeSelectedIfPresent")||name.equals("readSelectedIfPresent")||name.equals("readPhysicalSelectedIfPresent"));
        if(match)rows.add("{\"caller\":"+q(owner)+" ,\"method\":"+q(n)+" ,\"descriptor\":"+q(d)+",\"callee\":"+q(to)+" ,\"called_method\":"+q(name)+",\"called_descriptor\":"+q(desc)+"}");
       }
      };
     }
    },ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
   }
  }
  System.out.println("["+String.join(",",rows)+"]");
 }
}
