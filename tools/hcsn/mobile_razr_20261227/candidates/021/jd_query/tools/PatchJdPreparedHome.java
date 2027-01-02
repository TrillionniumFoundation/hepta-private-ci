import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Two exact call-site routes. Original capture, continuity, final-input,
 * claim, exception tables and every nested Observation class are retained. */
public final class PatchJdPreparedHome implements Opcodes {
 static final String O="org/trillionnium/hepta/local/GeneralAppObservation";
 static final String H="org/trillionnium/hepta/local/GeneralAppHcsnJdPreparedInput";
 static final String P="org/trillionnium/hepta/local/GeneralAppProductSearchTool";
 static final String R="Lorg/trillionnium/hepta/local/GeneralAppSession$Run;";
 static final String A="Lorg/trillionnium/hepta/local/ActionDecision;";
 static final String W="Lorg/trillionnium/hepta/background/WindowOwnership;";
 static final String OD="L"+O+";";
 static final String CAP="("+R+"ZZJLjava/lang/String;)"+OD;
 static final String LIMIT="("+OD+A+"Ljava/lang/String;J)J";
 static final String CTOR="("+R+"JJL"+O+"$Graph;"+W+W+")V";
 static final String EXPECTED="80694925a4aa0fb47d3b03523e524ca7622eeb0ffbfd667cff48fa3b56f259ab";
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static void need(boolean x,String why){if(!x)throw new IllegalStateException(why);}
 static MethodNode find(ClassNode c,String name,String desc){
  MethodNode got=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(got==null,"duplicate method");got=m;}
  need(got!=null,"missing "+name+desc);return got;
 }
 static byte[] patch(byte[] bytes)throws Exception{
  need(sha(bytes).equals(EXPECTED),"exact020 Observation preimage required");
  ClassReader reader=new ClassReader(bytes);ClassNode c=new ClassNode();reader.accept(c,0);
  need(c.name.equals(O),"owner");for(MethodNode m:c.methods)need(!m.name.equals("captureOriginalJd021")&&!m.name.equals("constructJd021"),"already patched");
  MethodNode dispatch=find(c,"dispatch","("+A+"Ljava/lang/String;)Lorg/json/JSONObject;");
  int caps=0,limits=0;
  for(AbstractInsnNode n:dispatch.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode m=(MethodInsnNode)n;
   if(m.owner.equals(O)&&m.name.equals("capture")&&m.desc.equals(CAP)){
    need(m.getOpcode()==INVOKESTATIC&&!m.itf,"capture opcode");
    caps++;
    if(caps==1){InsnList args=new InsnList();args.add(new VarInsnNode(ALOAD,0));args.add(new VarInsnNode(ALOAD,1));args.add(new VarInsnNode(ALOAD,2));
    dispatch.instructions.insertBefore(m,args);
    m.owner=H;m.name="capture";m.desc="("+R+"ZZJLjava/lang/String;"+OD+A+"Ljava/lang/String;)"+OD;}
   }
   if(m.owner.equals(P)&&m.name.equals("normalSearchPreparationDeadline")&&m.desc.equals(LIMIT)){
    need(m.getOpcode()==INVOKESTATIC&&!m.itf,"limit opcode");m.owner=H;m.name="preparationDeadline";limits++;
   }
  }
  need(caps==2&&limits==1,"exact first capture plus untouched Product-only recovery capture required");
  find(c,"capture",CAP);find(c,"<init>",CTOR);
  MethodNode bridge=new MethodNode(ACC_STATIC,"captureOriginalJd021",CAP,null,new String[]{"java/lang/Exception"});
  bridge.instructions.add(new VarInsnNode(ALOAD,0));
  bridge.instructions.add(new VarInsnNode(ILOAD,1));bridge.instructions.add(new VarInsnNode(ILOAD,2));
  bridge.instructions.add(new VarInsnNode(LLOAD,3));bridge.instructions.add(new VarInsnNode(ALOAD,5));
  bridge.instructions.add(new MethodInsnNode(INVOKESTATIC,O,"capture",CAP,false));bridge.instructions.add(new InsnNode(ARETURN));c.methods.add(bridge);
  MethodNode ctor=new MethodNode(ACC_STATIC,"constructJd021",CTOR.substring(0,CTOR.length()-1)+OD,null,new String[]{"java/lang/Exception"});
  ctor.instructions.add(new TypeInsnNode(NEW,O));ctor.instructions.add(new InsnNode(DUP));
  ctor.instructions.add(new VarInsnNode(ALOAD,0));ctor.instructions.add(new VarInsnNode(LLOAD,1));
  ctor.instructions.add(new VarInsnNode(LLOAD,3));ctor.instructions.add(new VarInsnNode(ALOAD,5));
  ctor.instructions.add(new VarInsnNode(ALOAD,6));ctor.instructions.add(new VarInsnNode(ALOAD,7));
  ctor.instructions.add(new MethodInsnNode(INVOKESPECIAL,O,"<init>",CTOR,false));ctor.instructions.add(new InsnNode(ARETURN));c.methods.add(ctor);
  ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);c.accept(writer);return writer.toByteArray();
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"parent JAR / new class");byte[] before;
  try(JarFile jar=new JarFile(args[0])){before=jar.getInputStream(jar.getJarEntry(O+".class")).readAllBytes();}
  byte[] after=patch(before);Files.write(Paths.get(args[1]),after,StandardOpenOption.CREATE_NEW);
  System.out.println("{\"pass\":true,\"before_sha256\":\""+sha(before)+"\",\"after_sha256\":\""+sha(after)+"\",\"call_routes\":2,\"bridges\":2}");
 }
}
