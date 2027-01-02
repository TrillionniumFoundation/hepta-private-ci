import java.nio.file.*;import java.util.*;import java.io.*;import java.security.MessageDigest;
import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;import jdk.internal.org.objectweb.asm.util.*;
public final class MergeScopeDiscovery {
 static final String OWNER="org/trillionnium/hepta/background/PublicDormantRecentRead",OLD="org/trillionnium/hepta/background/SelectedUnassignedRecents";
 static final Set<String>NAMES=new HashSet<String>(Arrays.asList("physicalScopeSelectedIfPresent","taskLocationScopeSelectedIfPresent"));
 static final String DESC="(Ljava/lang/String;Lorg/trillionnium/hepta/background/ProfileInstallation;Lorg/trillionnium/hepta/background/ProfileTaskPolicy$Snapshot;)Lorg/trillionnium/hepta/background/SelectedUnassignedRecents;";
 static ClassNode read(byte[]b){ClassNode c=new ClassNode();new ClassReader(b).accept(c,0);return c;}
 static String key(MethodNode m){return m.name+m.desc;}
 static String code(MethodNode m){Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter s=new StringWriter();t.print(new PrintWriter(s));return m.access+"|"+m.name+"|"+m.desc+"|"+m.signature+"|"+m.exceptions+"\n"+s;}
 static String sha(String s)throws Exception{byte[]b=MessageDigest.getInstance("SHA-256").digest(s.getBytes("UTF-8"));StringBuilder v=new StringBuilder();for(byte x:b)v.append(String.format("%02x",x&255));return v.toString();}
 static void need(boolean b,String m){if(!b)throw new IllegalStateException(m);}
 static Map<String,MethodNode> methods(ClassNode c){Map<String,MethodNode>r=new LinkedHashMap<>();for(MethodNode m:c.methods)need(r.put(key(m),m)==null,"duplicate method");return r;}
 static void redirect(MethodNode m,MethodNode helper){
  int count=0;for(AbstractInsnNode x=m.instructions.getFirst();x!=null;x=x.getNext())if(x instanceof MethodInsnNode){
   MethodInsnNode a=(MethodInsnNode)x;if(a.owner.equals(OLD)&&a.name.equals("detect")&&a.desc.equals(DESC)){
    InsnList load=new InsnList();load.add(new VarInsnNode(Opcodes.LLOAD,3));load.add(new VarInsnNode(Opcodes.LLOAD,5));
    load.add(new VarInsnNode(Opcodes.ALOAD,7));load.add(new VarInsnNode(Opcodes.ALOAD,8));m.instructions.insertBefore(a,load);
    a.owner=OWNER;a.name=helper.name;a.desc=helper.desc;count++;
   }}
  need(count==1,"exact one old discovery call in "+m.name);m.maxStack=Math.max(m.maxStack,9);
 }
 static void reverse(MethodNode m){
  int count=0;for(AbstractInsnNode x=m.instructions.getFirst();x!=null;x=x.getNext())if(x instanceof MethodInsnNode){
   MethodInsnNode a=(MethodInsnNode)x;if(a.owner.equals(OWNER)&&a.name.equals("detectSelectedForScope")){
    int[]op={Opcodes.ALOAD,Opcodes.ALOAD,Opcodes.LLOAD,Opcodes.LLOAD};int[]var={8,7,5,3};
    for(int i=0;i<4;i++){AbstractInsnNode v=a.getPrevious();need(v instanceof VarInsnNode&&v.getOpcode()==op[i]&&((VarInsnNode)v).var==var[i],"scope arguments");m.instructions.remove(v);}
    a.owner=OLD;a.name="detect";a.desc=DESC;count++;
   }}
  need(count==1,"one reverse call");
 }
 public static void main(String[]args)throws Exception{
  byte[] parent=Files.readAllBytes(Paths.get(args[0]));ClassNode base=read(parent),donor=read(Files.readAllBytes(Paths.get(args[1])));
  need(base.name.equals(OWNER)&&donor.name.equals(OWNER),"owner");
  Map<String,MethodNode> before=methods(read(parent));MethodNode helper=null;
  for(MethodNode m:donor.methods)if(m.name.equals("detectSelectedForScope")){need(helper==null,"one helper");helper=m;}
  need(helper!=null&&(helper.access&Opcodes.ACC_PRIVATE)!=0&&(helper.access&Opcodes.ACC_STATIC)!=0,"private static helper");
  need(!before.containsKey(key(helper)),"new helper only");int changed=0;
  for(MethodNode m:base.methods)if(NAMES.contains(m.name)){redirect(m,helper);changed++;}
  need(changed==2,"two callers");base.methods.add(helper);
  ClassWriter writer=new ClassWriter(new ClassReader(parent),0);base.accept(writer);byte[] result=writer.toByteArray();
  ClassNode afterClass=read(result);Map<String,MethodNode> after=methods(afterClass);need(after.size()==before.size()+1,"method membership");
  StringBuilder proof=new StringBuilder("{\"changed_methods\":[");boolean first=true;int kept=0;
  for(Map.Entry<String,MethodNode> e:before.entrySet()){
   MethodNode a=after.get(e.getKey());need(a!=null,"preserved method "+e.getKey());String old=code(e.getValue()),now=code(a);
   if(NAMES.contains(a.name)){
    if(!first)proof.append(',');first=false;proof.append("{\"method\":\"").append(a.name).append("\",\"before_sha256\":\"").append(sha(old)).append("\",\"after_sha256\":\"").append(sha(now)).append("\"}");
    reverse(a);a.maxStack=e.getValue().maxStack;need(code(a).equals(old),"all non-discovery instructions unchanged "+a.name);
   }else{need(now.equals(old),"unchanged old method "+a.name);kept++;}
  }
  need(afterClass.fields.size()==read(parent).fields.size(),"no fields added");
  Files.write(Paths.get(args[2]),result);
  proof.append("],\"unchanged_old_methods\":").append(kept).append(",\"added_method\":\"detectSelectedForScope\",\"exact_reverse_of_two_call_redirects\":true,\"parent_other_methods_preserved\":true}");
  System.out.println(proof.toString());
 }
}
