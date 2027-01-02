import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Exact inverse of13 declared instructions; whole original class is compared. */
public final class VerifyPrepareBrokerBudget {
 static int checks;
 static void yes(boolean v,String s){if(!v)throw new AssertionError(s);checks++;}
 static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
 static String instruction(AbstractInsnNode x){
  if(x instanceof VarInsnNode)return x.getOpcode()+"/"+((VarInsnNode)x).var;
  if(x instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)x;return x.getOpcode()+"/"+f.owner+"/"+f.name+"/"+f.desc;}
  if(x instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)x;return x.getOpcode()+"/"+m.owner+"/"+m.name+"/"+m.desc+"/"+m.itf;}
  throw new AssertionError("unexpected hook node");
 }
 static void removeHook(MethodNode m,InsnList expected){
  MethodInsnNode call=null;String name=((MethodInsnNode)(expected.getLast() instanceof MethodInsnNode?expected.getLast():expected.getLast().getPrevious())).name;
  for(AbstractInsnNode x:m.instructions)if(x instanceof MethodInsnNode&&((MethodInsnNode)x).owner.equals(PatchPrepareBrokerBudget.B)&&((MethodInsnNode)x).name.equals(name)){yes(call==null,"unique hook "+name);call=(MethodInsnNode)x;}
  yes(call!=null,"required hook "+name);AbstractInsnNode start=call;
  int index=0;for(AbstractInsnNode x:expected){if(x instanceof MethodInsnNode)break;index++;}
  for(int i=0;i<index;i++)start=start.getPrevious();List<AbstractInsnNode> actual=new ArrayList<AbstractInsnNode>();AbstractInsnNode n=start;
  for(AbstractInsnNode e:expected){yes(n!=null&&instruction(e).equals(instruction(n)),"exact hook operand "+name);actual.add(n);n=n.getNext();}
  for(AbstractInsnNode x:actual)m.instructions.remove(x);
 }
 static void verify(ClassNode parent,byte[] candidate){
  ClassNode c=PatchPrepareBrokerBudget.parse(candidate);
  removeHook(PatchPrepareBrokerBudget.method(c,"accept","(L"+PatchPrepareBrokerBudget.R+";IJZZ)V"),PatchPrepareBrokerBudget.candidateHook());
  removeHook(PatchPrepareBrokerBudget.method(c,"checkFirstDeadline","(L"+PatchPrepareBrokerBudget.R+";J)V"),PatchPrepareBrokerBudget.deadlineHook());
  yes(c.fields.size()==parent.fields.size()&&c.methods.size()==parent.methods.size(),"all original ABI members retained");
  for(MethodNode m:parent.methods)PatchPrepareBrokerBudget.method(c,m.name,m.desc).maxStack=m.maxStack;
  yes(Arrays.equals(bytes(parent),bytes(c)),"exact inverse retains whole authenticated first-owner/clock/wire/lease/default10s class");
 }
 public static void main(String[] args)throws Exception{
  byte[] p,n;try(ZipFile a=new ZipFile(args[0]);ZipFile b=new ZipFile(args[1])){p=a.getInputStream(a.getEntry(PatchPrepareBrokerBudget.C+".class")).readAllBytes();n=b.getInputStream(b.getEntry(PatchPrepareBrokerBudget.C+".class")).readAllBytes();}
  ClassNode parent=PatchPrepareBrokerBudget.parse(p);verify(parent,n);
  for(int mode=0;mode<6;mode++){
   ClassNode c=PatchPrepareBrokerBudget.parse(n);String name=mode==0?"authenticate":mode==1?"clone":mode==2?"checkDeadline":mode==3?"includeFirstPrepare":mode==4?"requirePrepareBudget":null;boolean changed=false;
   outer:for(MethodNode m:c.methods)for(AbstractInsnNode x:m.instructions){
    if(name!=null&&x instanceof MethodInsnNode&&((MethodInsnNode)x).name.equals(name)){m.instructions.remove(x);changed=true;break outer;}
    if(mode==5&&x instanceof FieldInsnNode&&((FieldInsnNode)x).name.equals("originalDeadline")){((FieldInsnNode)x).name="changedDeadline";changed=true;break outer;}}
   yes(changed,"inserted corruption "+mode);int prior=checks;boolean rejected=false;
   try{verify(parent,bytes(c));}catch(AssertionError|IllegalStateException e){rejected=true;}finally{checks=prior;}
   yes(rejected,"auth/wire/defaultcap/hooks/originaldeadline corruption rejected "+mode);
  }
  System.out.println("{\"pass\":true,\"checks\":"+checks+",\"original_methods\":"+parent.methods.size()+",\"original_fields\":"+parent.fields.size()+",\"mutation_controls\":6,\"phone_operations\":0}");
 }
}
