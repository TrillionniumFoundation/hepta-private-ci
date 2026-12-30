import java.nio.file.*;
import java.util.*;
import java.io.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;
public final class PatchRecoveredPresentation {
 static final String OWNER="org/trillionnium/hepta/local/GeneralAppSession$Run";
 static final String HELPER="org/trillionnium/hepta/local/GeneralAppRecoveredPresentation";
 static ClassNode read(byte[] b){ClassNode n=new ClassNode();new ClassReader(b).accept(n,0);return n;}
 static MethodNode present(ClassNode n){for(MethodNode m:n.methods)if(m.name.equals("present")&&m.desc.equals("(Ljava/lang/String;)Ljava/lang/String;"))return m;throw new AssertionError("present missing");}
 static String trace(ClassNode n){StringWriter s=new StringWriter();n.accept(new TraceClassVisitor(new PrintWriter(s)));return s.toString();}
 static boolean accessor(AbstractInsnNode i){if(!(i instanceof MethodInsnNode))return false;MethodInsnNode c=(MethodInsnNode)i;return c.getOpcode()==Opcodes.INVOKESTATIC&&c.owner.equals(OWNER)&&c.name.equals("access$100")&&c.desc.equals("(L"+OWNER+";)Ljava/lang/String;");}
 public static void main(String[] args)throws Exception {
  byte[] old=Files.readAllBytes(Paths.get(args[0]));ClassNode original=read(old),n=read(old);
  if(!n.name.equals("org/trillionnium/hepta/local/GeneralAppSession$1"))throw new AssertionError("wrong class");
  MethodNode m=present(n);int matches=0,originalOps=0;
  for(MethodNode method:n.methods)for(AbstractInsnNode i:method.instructions)if(i.getOpcode()>=0)originalOps++;
  for(AbstractInsnNode i:m.instructions.toArray())if(accessor(i)){
   AbstractInsnNode next=i.getNext();
   if(!(next instanceof MethodInsnNode)||!((MethodInsnNode)next).owner.equals("java/lang/StringBuilder")||!((MethodInsnNode)next).name.equals("append"))throw new AssertionError("wrong insertion");
   InsnList x=new InsnList();x.add(new VarInsnNode(Opcodes.ALOAD,1));x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"originalForCurrentRecovery","(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",false));m.instructions.insert(i,x);matches++;
  }
  if(matches!=1)throw new AssertionError("ambiguous accessor "+matches);
  ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_MAXS);n.accept(writer);byte[] changed=writer.toByteArray();
  ClassNode check=read(changed);MethodNode after=present(check);int removed=0;
  for(AbstractInsnNode i:after.instructions.toArray())if(i instanceof MethodInsnNode&&((MethodInsnNode)i).owner.equals(HELPER)){
   AbstractInsnNode before=i.getPrevious();if(!(before instanceof VarInsnNode)||before.getOpcode()!=Opcodes.ALOAD||((VarInsnNode)before).var!=1||!accessor(before.getPrevious()))throw new AssertionError("patch shape");
   after.instructions.remove(before);after.instructions.remove(i);removed++;
  }
  if(removed!=1)throw new AssertionError("patch count");after.maxStack=present(original).maxStack;
  if(!trace(original).equals(trace(check)))throw new AssertionError("original class structure changed");
  Files.write(Paths.get(args[1]),changed,StandardOpenOption.CREATE_NEW);
  System.out.println("{\"pass\":true,\"original_methods\":"+n.methods.size()+",\"original_fields\":"+n.fields.size()+",\"original_instructions_preserved\":"+originalOps+",\"inserted_instructions\":2,\"run_and_cleanup_methods_unchanged\":true}");
 }
}
