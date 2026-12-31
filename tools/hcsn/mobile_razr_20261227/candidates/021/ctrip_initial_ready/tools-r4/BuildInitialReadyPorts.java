import java.io.*;import java.nio.file.*;import java.util.*;import java.util.zip.*;import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;
/** Only these explicit HOST ports are substituted. No production helper or new custody method changes. */
public final class BuildInitialReadyPorts {
 static final String P="org/trillionnium/hepta/local/";
 static void need(boolean v,String s){if(!v)throw new IllegalStateException(s);}
 static void replace(ClassNode c,String name,String desc,String host,String hostDesc,int...loads){
  MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(found==null,"ambiguous port");found=m;}
  need(found!=null,"missing port "+name);found.instructions.clear();found.tryCatchBlocks.clear();if(found.localVariables!=null)found.localVariables.clear();
  for(int i:loads)found.instructions.add(new VarInsnNode(Opcodes.ALOAD,i));
  found.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,P+"InitialReadyHostPorts",host,hostDesc,false));
  found.instructions.add(new InsnNode(desc.endsWith("Ljava/lang/String;")?Opcodes.ARETURN:Opcodes.RETURN));
 }
 public static void main(String[]a)throws Exception{
  need(a.length==2,"candidate.jar new-output");Path out=Path.of(a[1]);Files.createDirectory(out);
  try(ZipFile z=new ZipFile(a[0])){
   for(String n:new String[]{"GeneralAppPermissionPreparation","GeneralAppResource","ProfilePermissionUiSession$Work"}){
    String entry=P+n+".class";ClassNode c=new ClassNode(Opcodes.ASM8);try(InputStream in=z.getInputStream(z.getEntry(entry))){new ClassReader(in.readAllBytes()).accept(c,0);}
    if(n.equals("GeneralAppPermissionPreparation"))replace(c,"requireCurrent","()V","current","(Ljava/lang/Object;)V",0);
    else if(n.equals("GeneralAppResource"))replace(c,"requirePermissionPreparationActive","(L"+P+"GeneralAppPermissionPreparation;)V","active","(Ljava/lang/Object;Ljava/lang/Object;)V",0,1);
    else {replace(c,"state","()Ljava/lang/String;","originalRead","()Ljava/lang/String;");replace(c,"readyOrPermission","()Ljava/lang/String;","originalRead","()Ljava/lang/String;");}
    ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS|ClassWriter.COMPUTE_FRAMES){protected ClassLoader getClassLoader(){return BuildInitialReadyPorts.class.getClassLoader();}};c.accept(w);Path f=out.resolve(entry);Files.createDirectories(f.getParent());Files.write(f,w.toByteArray(),StandardOpenOption.CREATE_NEW);System.out.println(entry);
   }
  }
 }
}
