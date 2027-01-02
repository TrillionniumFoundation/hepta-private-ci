import java.nio.file.*;
import java.util.*;
import java.io.*;
import java.security.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** HOST-only exact call-site transform; the observed decoder is retained. */
public final class PatchUnadmittedPermissionRecovery {
 static final String OWNER="org/trillionnium/hepta/background/GeneralAppCompletedRecovery";
 static final String HELPER="org/trillionnium/hepta/background/GeneralAppUnadmittedPermissionRecovery";
 static final String DESC="(Lorg/json/JSONObject;Lorg/json/JSONObject;Lorg/trillionnium/hepta/background/GeneralAppContract$Lease;J)V";
 static final String BRIDGE="requireObservedRuntimePermission";
 static ClassNode read(byte[] b){ClassNode n=new ClassNode();new ClassReader(b).accept(n,0);return n;}
 static String trace(ClassNode n){StringWriter s=new StringWriter();n.accept(new TraceClassVisitor(new PrintWriter(s)));return s.toString();}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static MethodNode method(ClassNode n,String name){for(MethodNode m:n.methods)if(m.name.equals(name)&&m.desc.equals(DESC))return m;throw new AssertionError("missing "+name);}
 static void need(boolean v,String m){if(!v)throw new AssertionError(m);}
 static boolean target(AbstractInsnNode i,String owner,String name){
  if(!(i instanceof MethodInsnNode))return false;MethodInsnNode c=(MethodInsnNode)i;
  return c.getOpcode()==Opcodes.INVOKESTATIC&&c.owner.equals(owner)&&c.name.equals(name)&&c.desc.equals(DESC)&&!c.itf;
 }
 static void verify(byte[] before,byte[] after)throws Exception{
  ClassNode original=read(before),restored=read(after);need(restored.name.equals(OWNER),"wrong class");
  int bridges=0;
  for(MethodNode m:new ArrayList<>(restored.methods))if(m.name.equals(BRIDGE)){
   need(m.desc.equals(DESC)&&m.access==Opcodes.ACC_STATIC,"bridge ABI");
   List<AbstractInsnNode> ops=new ArrayList<>();for(AbstractInsnNode i:m.instructions)if(i.getOpcode()>=0)ops.add(i);
   need(ops.size()==6,"bridge instruction count");
   for(int x=0;x<3;x++)need(ops.get(x) instanceof VarInsnNode&&ops.get(x).getOpcode()==Opcodes.ALOAD&&((VarInsnNode)ops.get(x)).var==x,"bridge argument");
   need(ops.get(3) instanceof VarInsnNode&&ops.get(3).getOpcode()==Opcodes.LLOAD&&((VarInsnNode)ops.get(3)).var==3,"bridge clock");
   need(target(ops.get(4),OWNER,"requireRuntimePermission")&&ops.get(5).getOpcode()==Opcodes.RETURN,"bridge target");
   need(m.tryCatchBlocks.isEmpty(),"bridge catches");restored.methods.remove(m);bridges++;
  }
  need(bridges==1,"one bridge");
  MethodNode caller=method(restored,"requirePermission");int restoredCalls=0;
  for(AbstractInsnNode i:caller.instructions)if(target(i,HELPER,"require")){
   MethodInsnNode c=(MethodInsnNode)i;c.owner=OWNER;c.name="requireRuntimePermission";restoredCalls++;
  }
  need(restoredCalls==1,"one original call");need(trace(original).equals(trace(restored)),"original class instructions/fields/methods/handlers changed");
 }
 public static void main(String[] a)throws Exception{
  need(a.length==3||a.length==4,"input output expected-preimage [verify]");
  byte[] before=Files.readAllBytes(Paths.get(a[0]));need(sha(before).equals(a[2]),"preimage SHA");
  if(a.length==4){verify(before,Files.readAllBytes(Paths.get(a[1])));System.out.println("{\"pass\":true,\"inverse_verified\":true}");return;}
  ClassNode n=read(before);need(n.name.equals(OWNER),"original owner");method(n,"requireRuntimePermission");
  for(MethodNode m:n.methods)need(!m.name.equals(BRIDGE),"bridge already exists");
  int count=0,ops=0;for(MethodNode m:n.methods)for(AbstractInsnNode i:m.instructions)if(i.getOpcode()>=0)ops++;
  MethodNode caller=method(n,"requirePermission");
  for(AbstractInsnNode i:caller.instructions)if(target(i,OWNER,"requireRuntimePermission")){
   MethodInsnNode c=(MethodInsnNode)i;c.owner=HELPER;c.name="require";count++;
  }
  need(count==1,"exact original call");
  MethodNode b=new MethodNode(Opcodes.ACC_STATIC,BRIDGE,DESC,null,new String[]{"java/lang/Exception"});
  b.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));b.instructions.add(new VarInsnNode(Opcodes.ALOAD,1));
  b.instructions.add(new VarInsnNode(Opcodes.ALOAD,2));b.instructions.add(new VarInsnNode(Opcodes.LLOAD,3));
  b.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,OWNER,"requireRuntimePermission",DESC,false));b.instructions.add(new InsnNode(Opcodes.RETURN));
  b.maxLocals=5;b.maxStack=5;n.methods.add(b);
  ClassWriter w=new ClassWriter(0);n.accept(w);byte[] after=w.toByteArray();verify(before,after);
  Files.write(Paths.get(a[1]),after,StandardOpenOption.CREATE_NEW);
  System.out.println("{\"pass\":true,\"original_methods\":"+(n.methods.size()-1)+",\"original_fields\":"+n.fields.size()+",\"original_instructions_preserved\":"+ops+",\"replaced_exact_call_sites\":1,\"added_bridge_instructions\":6,\"observed_decoder_instructions_unchanged\":true}");
 }
}
