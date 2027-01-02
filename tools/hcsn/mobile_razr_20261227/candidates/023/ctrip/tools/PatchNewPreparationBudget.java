import java.nio.file.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
/** Exact current022 straight-line selection hooks; no original branches removed. */
public final class PatchNewPreparationBudget {
 static final String L="org/trillionnium/hepta/local/", B="org/trillionnium/hepta/background/";
 static final String P=L+"GeneralAppPermissionPreparation",R=L+"GeneralAppResource",C=L+"GeneralAppPrepareRequestBudget",Q=B+"GeneralAppPermissionRequest",E=B+"GeneralAppPreparationEnvelopeBudget";
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
 static MethodNode method(ClassNode c,String n,String d){
  MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(n)&&(d==null||m.desc.equals(d))){need(found==null,"ambiguous "+n);found=m;}
  need(found!=null,"missing "+n);return found;
 }
 static InsnList runtime(int slot){
  InsnList x=new InsnList();x.add(new VarInsnNode(Opcodes.ALOAD,slot));
  x.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,P,"runtimeHandoffRequested","()Z",false));return x;
 }
 static void preparation(ClassNode c){
  MethodNode m=method(c,"<init>","(L"+L+"GeneralAppSession$Run;L"+P+"$Start;)V");int count=0;
  for(AbstractInsnNode x:m.instructions.toArray())if(x instanceof MethodInsnNode){
   MethodInsnNode v=(MethodInsnNode)x;
   if(v.getOpcode()==Opcodes.INVOKESTATIC&&v.owner.equals(P)&&v.name.equals("preparationDeadline")&&v.desc.equals("(JJ)J")){
    InsnList a=new InsnList();a.add(new VarInsnNode(Opcodes.ALOAD,0));a.add(new FieldInsnNode(Opcodes.GETFIELD,P,"resource","L"+R+";"));a.add(runtime(0));
    m.instructions.insertBefore(v,a);v.owner=C;v.name="preparationDeadlineMillis";v.desc="(JJL"+R+";Z)J";count++;
   }
  }need(count==1,"constructor hook");
 }
 static void hook(MethodNode m,String n,String d){
  int count=0;for(AbstractInsnNode x:m.instructions.toArray())if(x instanceof MethodInsnNode){
   MethodInsnNode v=(MethodInsnNode)x;
   if(v.getOpcode()==Opcodes.INVOKESTATIC&&v.owner.equals(C)&&v.name.equals(n)&&v.desc.equals(d)){
    m.instructions.insertBefore(v,runtime(1));v.desc=d.replace(")J","Z)J");count++;
   }
  }need(count==1,"caller hook "+n);
 }
 static void resource(ClassNode c){
  hook(method(c,"start","(L"+P+";)V"),"firstRequestCeilingMillis","(Ljava/lang/String;I)J");
  MethodNode m=method(c,"permissionRpc",null);
  hook(m,"prepareCapMillis","(Ljava/lang/String;IJJJ)J");
  hook(m,"socketCeilingMillis","(Ljava/lang/String;Ljava/lang/String;I)J");
 }
 static InsnList maximum(String n){
  InsnList x=new InsnList();x.add(new VarInsnNode(Opcodes.ALOAD,0));x.add(new FieldInsnNode(Opcodes.GETFIELD,Q,"packageName","Ljava/lang/String;"));
  x.add(new VarInsnNode(Opcodes.ALOAD,0));x.add(new FieldInsnNode(Opcodes.GETFIELD,Q,"runtimeHandoff","Z"));
  x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,E,n,"(Ljava/lang/String;Z)J",false));return x;
 }
 static void request(ClassNode c){
  MethodNode m=method(c,"<init>","(Ljava/util/Map;)V");int bound=0,overflow=0;
  for(AbstractInsnNode x:m.instructions.toArray())if(x instanceof LdcInsnNode){
   Object v=((LdcInsnNode)x).cst;
   if(Long.valueOf(21500L).equals(v)){m.instructions.insertBefore(x,maximum("maximumPreparationMillis"));m.instructions.remove(x);bound++;}
   else if(Long.valueOf(Long.MAX_VALUE-21500L).equals(v)){m.instructions.insertBefore(x,maximum("latestStartedMillis"));m.instructions.remove(x);overflow++;}
  }need(bound==1&&overflow==1,"protocol bound and overflow");
 }
 static void recovery(ClassNode c){
  MethodNode m=method(c,"requirePermission","(Lorg/json/JSONObject;Lorg/json/JSONObject;L"+B+"GeneralAppContract$Lease;J)V");
  int bound=0,retained=0;
  for(AbstractInsnNode x:m.instructions.toArray()){
   if(x instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)x;if(v.owner.equals(B+"GeneralAppUnadmittedPermissionRecovery")&&v.name.equals("require"))retained++;}
   if(x instanceof LdcInsnNode&&Long.valueOf(21500L).equals(((LdcInsnNode)x).cst)){
    InsnList a=new InsnList();a.add(new VarInsnNode(Opcodes.ALOAD,2));
    a.add(new FieldInsnNode(Opcodes.GETFIELD,B+"GeneralAppContract$Lease","target","L"+B+"ProfileInstallation;"));
    a.add(new VarInsnNode(Opcodes.ILOAD,5));
    a.add(new MethodInsnNode(Opcodes.INVOKESTATIC,E,"recoveryMaximumMillis","(L"+B+"ProfileInstallation;Z)J",false));
    m.instructions.insertBefore(x,a);m.instructions.remove(x);bound++;
   }
  }need(bound==1&&retained==1,"exact recovery envelope and existing unadmitted recovery retained");
 }
 public static void main(String[] a)throws Exception{
  need(a.length==2,"parent jar and output directory");
  try(ZipFile z=new ZipFile(a[0])){
   for(String n:new String[]{P,R,Q,B+"GeneralAppCompletedRecovery"}){
    byte[] b=z.getInputStream(z.getEntry(n+".class")).readAllBytes();ClassNode c=new ClassNode();new ClassReader(b).accept(c,0);need(c.name.equals(n),"class identity");
    if(n.equals(P))preparation(c);else if(n.equals(R))resource(c);else if(n.equals(Q))request(c);else recovery(c);
    ClassWriter w=new ClassWriter(new ClassReader(b),ClassWriter.COMPUTE_MAXS);c.accept(w);
    Path p=Path.of(a[1],n+".class");Files.createDirectories(p.getParent());Files.write(p,w.toByteArray(),StandardOpenOption.CREATE_NEW);
   }
  }
  System.out.println("{\"pass\":true,\"patched_classes\":4,\"changed_methods\":5,\"budget_hooks\":7,\"phone_operations\":0}");
 }
}
