import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** HOST FIXTURE ONLY. Three platform boundaries; never include this output in an APK. */
public final class ScopeTestPlatform {
  public static void main(String[] args)throws Exception {
    Path output=Path.of(args[1]);if(Files.exists(output))throw new IllegalStateException("fresh test-fakes output required");
    String p="org/trillionnium/hepta/local/",env=p+"ScopeHostEnvironment";
    Map<String,String> names=new LinkedHashMap<>();names.put("GeneralAppSession$Run","requireCurrent");
    names.put("TaskAuthorization$Gate","ready");names.put("GeneralAppSearchProposal$Spec","parseProposal");
    try(JarFile jar=new JarFile(args[0]);JarOutputStream out=new JarOutputStream(Files.newOutputStream(output,StandardOpenOption.CREATE_NEW))) {
      for(Map.Entry<String,String> entry:names.entrySet()) {
        String file=p+entry.getKey()+".class";ClassNode c=new ClassNode(Opcodes.ASM7);
        new ClassReader(jar.getInputStream(jar.getJarEntry(file)).readAllBytes()).accept(c,0);int count=0;
        for(MethodNode m:c.methods)if(m.name.equals(entry.getValue())) {
          m.instructions.clear();m.tryCatchBlocks.clear();m.localVariables=null;
          if(entry.getKey().endsWith("$Spec")) {
            m.instructions.add(new VarInsnNode(Opcodes.ALOAD,1));
            m.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,env,"requireRaw","(Ljava/lang/String;)V",false));
            m.instructions.add(new InsnNode(Opcodes.ACONST_NULL));m.instructions.add(new InsnNode(Opcodes.ARETURN));m.maxStack=1;m.maxLocals=2;
          } else {
            m.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,env,entry.getKey().startsWith("Task")?"requireGate":"requireRun","()V",false));
            m.instructions.add(new InsnNode(Opcodes.RETURN));m.maxStack=0;m.maxLocals=1;
          }
          count++;
        }
        if(count!=1)throw new IllegalStateException("fixture method count changed "+entry);
        ClassWriter w=new ClassWriter(0);c.accept(w);out.putNextEntry(new JarEntry(file));out.write(w.toByteArray());out.closeEntry();
      }
    }
    System.out.println("HOST_TEST_PLATFORM_FAKES_ONLY classes=3");
  }
}
