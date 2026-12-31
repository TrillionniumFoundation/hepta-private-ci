import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Only the two existing prepared-input call owners change. Same descriptors,
 * stack, original capture bridges, final input guards, claims and handlers. */
public final class PatchCtripPreparedRoute implements Opcodes {
 static final String O="org/trillionnium/hepta/local/GeneralAppObservation";
 static final String OLD="org/trillionnium/hepta/local/GeneralAppHcsnJdPreparedInput";
 static final String H="org/trillionnium/hepta/local/GeneralAppHcsnFlightPreparedInput";
 static final String R="Lorg/trillionnium/hepta/local/GeneralAppSession$Run;";
 static final String A="Lorg/trillionnium/hepta/local/ActionDecision;",OD="L"+O+";";
 static final String CAP="("+R+"ZZJLjava/lang/String;"+OD+A+"Ljava/lang/String;)"+OD;
 static final String LIMIT="("+OD+A+"Ljava/lang/String;J)J";
 static final String EXPECTED="44e8ad6fc738b81e4dca07c05b37a07d3c32ab36044e3f80480d03cfa42b9d4c";
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static void need(boolean b,String why){if(!b)throw new IllegalStateException(why);}
 static MethodNode find(ClassNode c,String name,String desc){MethodNode got=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(got==null,"duplicate method");got=m;}need(got!=null,"missing "+name+desc);return got;}
 static byte[] patch(byte[] bytes)throws Exception{
  need(sha(bytes).equals(EXPECTED),"exact021 Observation preimage required");
  ClassReader reader=new ClassReader(bytes);ClassNode c=new ClassNode();reader.accept(c,0);need(c.name.equals(O),"owner");
  MethodNode dispatch=find(c,"dispatch","("+A+"Ljava/lang/String;)Lorg/json/JSONObject;");
  int captures=0,deadlines=0;
  for(AbstractInsnNode n:dispatch.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode m=(MethodInsnNode)n;
   if(m.owner.equals(OLD)&&m.name.equals("capture")&&m.desc.equals(CAP)){
    need(m.getOpcode()==INVOKESTATIC&&!m.itf,"capture opcode");m.owner=H;captures++;
   }else if(m.owner.equals(OLD)&&m.name.equals("preparationDeadline")&&m.desc.equals(LIMIT)){
    need(m.getOpcode()==INVOKESTATIC&&!m.itf,"deadline opcode");m.owner=H;deadlines++;
   }
  }
  need(captures==1&&deadlines==1,"exact existing two call sites");
  ClassWriter w=new ClassWriter(reader,0);c.accept(w);return w.toByteArray();
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"parent JAR / new class");byte[] before;
  try(JarFile jar=new JarFile(args[0])){before=jar.getInputStream(jar.getJarEntry(O+".class")).readAllBytes();}
  byte[] after=patch(before);Files.write(Paths.get(args[1]),after,StandardOpenOption.CREATE_NEW);
  System.out.println("{\"pass\":true,\"before_sha256\":\""+sha(before)+"\",\"after_sha256\":\""+sha(after)+"\",\"call_owner_changes\":2,\"new_bridges\":0}");
 }
}
