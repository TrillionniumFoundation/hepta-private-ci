import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;
/** Reverse only the declared numeric-selection hooks, then compare entire normalized classes. */
public final class VerifyNewPreparationBudget {
 static final String L="org/trillionnium/hepta/local/",B="org/trillionnium/hepta/background/";
 static final String P=L+"GeneralAppPermissionPreparation",R=L+"GeneralAppResource",C=L+"GeneralAppPrepareRequestBudget",Q=B+"GeneralAppPermissionRequest",E=B+"GeneralAppPreparationEnvelopeBudget";
 static int hooks=0,methods=0;
 static final List<String> changes=new ArrayList<>();
 static void need(boolean ok,String why){if(!ok)throw new IllegalStateException(why);}
 static ClassNode read(ZipFile z,String n)throws Exception{
  ClassNode c=new ClassNode();new ClassReader(z.getInputStream(z.getEntry(n+".class")).readAllBytes()).accept(c,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);return c;
 }
 static MethodNode method(ClassNode c,String name,String desc){
  MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(found==null,"ambiguous method "+name);found=m;}
  need(found!=null,"missing method "+name);return found;
 }
 static void var(AbstractInsnNode n,int opcode,int slot){need(n instanceof VarInsnNode&&n.getOpcode()==opcode&&((VarInsnNode)n).var==slot,"variable hook");}
 static void field(AbstractInsnNode n,String owner,String name,String desc){need(n instanceof FieldInsnNode&&n.getOpcode()==Opcodes.GETFIELD&&((FieldInsnNode)n).owner.equals(owner)&&((FieldInsnNode)n).name.equals(name)&&((FieldInsnNode)n).desc.equals(desc),"field hook "+name);}
 static void call(AbstractInsnNode n,int opcode,String owner,String name,String desc){need(n instanceof MethodInsnNode&&n.getOpcode()==opcode&&((MethodInsnNode)n).owner.equals(owner)&&((MethodInsnNode)n).name.equals(name)&&((MethodInsnNode)n).desc.equals(desc),"call hook "+name);}
 static void removeBefore(MethodNode m,AbstractInsnNode n,int count){for(int i=0;i<count;i++)m.instructions.remove(n.getPrevious());}
 static void runtime(MethodNode m,MethodInsnNode n,int slot){
  call(n.getPrevious(),Opcodes.INVOKEVIRTUAL,P,"runtimeHandoffRequested","()Z");var(n.getPrevious().getPrevious(),Opcodes.ALOAD,slot);removeBefore(m,n,2);
 }
 static int reverseCall(MethodNode m,String name,String desc){
  int found=0;for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof MethodInsnNode){
   MethodInsnNode n=(MethodInsnNode)a;if(n.owner.equals(C)&&n.name.equals(name)&&n.desc.equals(desc.replace(")J","Z)J"))){
    runtime(m,n,1);n.desc=desc;found++;hooks++;
   }
  }need(found==1,"single caller hook "+name);return found;
 }
 static void changed(ClassNode c,MethodNode m){changes.add(c.name+"."+m.name+m.desc);methods++;}
 static void reverseClass(ClassNode c){
  if(c.name.equals(P)){
   MethodNode m=method(c,"<init>","(L"+L+"GeneralAppSession$Run;L"+P+"$Start;)V");int count=0;
   for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof MethodInsnNode){
    MethodInsnNode n=(MethodInsnNode)a;if(n.owner.equals(C)&&n.name.equals("preparationDeadlineMillis")){
     need(n.desc.equals("(JJL"+R+";Z)J"),"constructor descriptor");runtime(m,n,0);
     field(n.getPrevious(),P,"resource","L"+R+";");var(n.getPrevious().getPrevious(),Opcodes.ALOAD,0);removeBefore(m,n,2);
     n.owner=P;n.name="preparationDeadline";n.desc="(JJ)J";count++;hooks++;
    }
   }need(count==1,"single constructor hook");changed(c,m);
  }else if(c.name.equals(R)){
   MethodNode start=method(c,"start","(L"+P+";)V");reverseCall(start,"firstRequestCeilingMillis","(Ljava/lang/String;I)J");changed(c,start);
   MethodNode rpc=method(c,"permissionRpc",null);reverseCall(rpc,"prepareCapMillis","(Ljava/lang/String;IJJJ)J");reverseCall(rpc,"socketCeilingMillis","(Ljava/lang/String;Ljava/lang/String;I)J");changed(c,rpc);
  }else if(c.name.equals(Q)){
   MethodNode m=method(c,"<init>","(Ljava/util/Map;)V");int count=0;
   for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof MethodInsnNode){
    MethodInsnNode n=(MethodInsnNode)a;if(n.owner.equals(E)){
     need(n.name.equals("maximumPreparationMillis")||n.name.equals("latestStartedMillis"),"request helper name");
     need(n.desc.equals("(Ljava/lang/String;Z)J"),"request helper descriptor");
     field(n.getPrevious(),Q,"runtimeHandoff","Z");var(n.getPrevious().getPrevious(),Opcodes.ALOAD,0);
     field(n.getPrevious().getPrevious().getPrevious(),Q,"packageName","Ljava/lang/String;");var(n.getPrevious().getPrevious().getPrevious().getPrevious(),Opcodes.ALOAD,0);
     removeBefore(m,n,4);m.instructions.set(n,new LdcInsnNode(n.name.equals("maximumPreparationMillis")?21500L:Long.MAX_VALUE-21500L));count++;hooks++;
    }
   }need(count==2,"two protocol bound hooks");changed(c,m);
  }else if(c.name.equals(B+"GeneralAppCompletedRecovery")){
   MethodNode m=method(c,"requirePermission","(Lorg/json/JSONObject;Lorg/json/JSONObject;L"+B+"GeneralAppContract$Lease;J)V");int count=0;
   for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof MethodInsnNode){
    MethodInsnNode n=(MethodInsnNode)a;if(n.owner.equals(E)){
     need(n.name.equals("recoveryMaximumMillis")&&n.desc.equals("(L"+B+"ProfileInstallation;Z)J"),"recovery hook");
     var(n.getPrevious(),Opcodes.ILOAD,5);field(n.getPrevious().getPrevious(),B+"GeneralAppContract$Lease","target","L"+B+"ProfileInstallation;");
     var(n.getPrevious().getPrevious().getPrevious(),Opcodes.ALOAD,2);removeBefore(m,n,3);m.instructions.set(n,new LdcInsnNode(21500L));count++;hooks++;
    }
   }need(count==1,"single recovery hook");changed(c,m);
  }
 }
 static void reverseBrokerHelper(ClassNode c){
  MethodNode m=method(c,"requirePrepareBudget",null);int maximum=0,first=0;
  for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof MethodInsnNode){
   MethodInsnNode n=(MethodInsnNode)a;
   if(n.owner.equals(E)&&n.name.equals("maximumPreparationMillis")){
    need(n.desc.equals("(Ljava/lang/String;Z)J"),"broker maximum descriptor");
    field(n.getPrevious(),Q,"runtimeHandoff","Z");var(n.getPrevious().getPrevious(),Opcodes.ALOAD,6);
    field(n.getPrevious().getPrevious().getPrevious(),Q,"packageName","Ljava/lang/String;");var(n.getPrevious().getPrevious().getPrevious().getPrevious(),Opcodes.ALOAD,6);
    removeBefore(m,n,4);m.instructions.set(n,new LdcInsnNode(21500L));maximum++;
   }
  }
  for(AbstractInsnNode a:m.instructions.toArray())if(a instanceof LdcInsnNode&&Long.valueOf(18000L).equals(((LdcInsnNode)a).cst)){
   AbstractInsnNode branch=a.getPrevious(),f=branch.getPrevious(),v=f.getPrevious(),go=a.getNext(),otherwise=go.getNext(),old=otherwise.getNext(),join=old.getNext();
   var(v,Opcodes.ALOAD,6);field(f,Q,"runtimeHandoff","Z");
   need(branch instanceof JumpInsnNode&&branch.getOpcode()==Opcodes.IFEQ&&((JumpInsnNode)branch).label==otherwise,"broker conditional start");
   need(go instanceof JumpInsnNode&&go.getOpcode()==Opcodes.GOTO&&((JumpInsnNode)go).label==join,"broker conditional end");
   need(otherwise instanceof LabelNode&&join instanceof LabelNode&&old instanceof LdcInsnNode&&Long.valueOf(12000L).equals(((LdcInsnNode)old).cst),"broker legacy branch");
   for(AbstractInsnNode x:m.instructions.toArray())if(x instanceof JumpInsnNode&&x!=branch&&x!=go)need(((JumpInsnNode)x).label!=otherwise&&((JumpInsnNode)x).label!=join,"no external branch to numeric selection");
   m.instructions.insertBefore(v,new LdcInsnNode(12000L));
   AbstractInsnNode x=v;for(;;){AbstractInsnNode next=x.getNext();m.instructions.remove(x);if(x==join)break;x=next;}
   first++;
  }
  need(maximum==1&&first==1,"two broker numeric selections");
 }
 static String text(ClassNode c){
  for(MethodNode m:c.methods){m.maxStack=0;m.maxLocals=0;}
  StringWriter w=new StringWriter();c.accept(new TraceClassVisitor(new PrintWriter(w)));return w.toString();
 }
 static String methodText(MethodNode m){
  m.maxStack=0;m.maxLocals=0;Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter w=new StringWriter();t.print(new PrintWriter(w));return w.toString();
 }
 static String json(String s){return "\""+s.replace("\\","\\\\").replace("\"","\\\"")+"\"";}
 public static void main(String[] args)throws Exception{
  try(ZipFile before=new ZipFile(args[0]);ZipFile after=new ZipFile(args[1])){
   for(String n:new String[]{P,R,Q,B+"GeneralAppCompletedRecovery"}){
    ClassNode a=read(before,n),b=read(after,n);reverseClass(b);
    String at=text(a),bt=text(b);
    if(!at.equals(bt)){Files.writeString(Path.of(args[2],n.substring(n.lastIndexOf('/')+1)+"-before.txt"),at);Files.writeString(Path.of(args[2],n.substring(n.lastIndexOf('/')+1)+"-inverse.txt"),bt);}
    need(at.equals(bt),"all original methods and branches preserved in "+n);
   }
   ClassNode oldBroker=read(before,B+"GeneralAppPrepareBrokerBudget"),newBroker=read(after,B+"GeneralAppPrepareBrokerBudget");
   reverseBrokerHelper(newBroker);need(text(oldBroker).equals(text(newBroker)),"whole broker helper restored after numeric inverse");
   ClassNode oldHelper=read(before,C),newHelper=read(after,C);
   for(MethodNode m:oldHelper.methods){
    MethodNode newer=method(newHelper,m.name,m.desc);
    need(methodText(m).equals(methodText(newer)),"legacy helper unchanged "+m.name+m.desc);
   }
  }
  need(hooks==7&&methods==5,"exact hook and method count");
  System.out.println("{\"pass\":true,\"whole_production_classes_restored_after_inverse\":4,\"changed_original_methods\":5,\"numeric_selection_hooks\":7,\"legacy_client_helper_methods_unchanged\":true,\"debug_and_stack_maxima_ignored\":true,\"phone_operations\":0,\"methods\":["+String.join(",",changes.stream().map(VerifyNewPreparationBudget::json).toArray(String[]::new))+"]}");
 }
}
