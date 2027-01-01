import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** HOST-only inspection. This never rewrites a class. */
public final class ScopeBytecodeAudit {
  static String b64(String s){return Base64.getEncoder().encodeToString(s.getBytes(java.nio.charset.StandardCharsets.UTF_8));}
  public static void main(String[] args)throws Exception {
    try(JarFile jar=new JarFile(args[0])) {
      Enumeration<JarEntry> entries=jar.entries();
      while(entries.hasMoreElements()) {
        JarEntry entry=entries.nextElement();
        if(!entry.getName().endsWith(".class"))continue;
        ClassNode node=new ClassNode(Opcodes.ASM7);
        new ClassReader(jar.getInputStream(entry).readAllBytes()).accept(node,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
        boolean selected=node.name.startsWith("org/trillionnium/hepta/local/GeneralAppHcsnSearchProposal")
            ||node.name.equals("org/trillionnium/hepta/local/GeneralAppSearchOrigin");
        for(MethodNode method:node.methods) {
          if(selected) {
            Textifier printer=new Textifier();method.accept(new TraceMethodVisitor(printer));
            StringWriter writer=new StringWriter();printer.print(new PrintWriter(writer));
            System.out.println("METHOD\t"+node.name+"\t"+method.name+method.desc+"\t"+method.access+"\t"+b64(writer.toString()));
          }
          for(AbstractInsnNode insn:method.instructions)if(insn instanceof MethodInsnNode) {
            MethodInsnNode call=(MethodInsnNode)insn;
            if(call.owner.startsWith("org/trillionnium/hepta/local/GeneralAppHcsnSearchProposal")
                ||call.owner.equals("org/trillionnium/hepta/local/GeneralAppSearchOrigin"))
              System.out.println("CALL\t"+node.name+"\t"+method.name+method.desc+"\t"+call.owner+"\t"+call.name+call.desc);
          }
        }
      }
    }
    if(args.length>1)for(String name:args[1].split(",")) {
      Class<?> type=Class.forName("org.trillionnium.hepta."+name,false,ScopeBytecodeAudit.class.getClassLoader());
      for(java.lang.reflect.Field f:type.getDeclaredFields())
        System.out.println("FIELD\t"+type.getName()+"\t"+f.getName()+"\t"+f.getType().getName());
    }
  }
}
