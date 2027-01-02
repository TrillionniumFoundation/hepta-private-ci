import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Whole-class inverse preservation plus exact new-method and corruption controls. */
public final class VerifyNormalEmptyClose {
 static int checks;
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);checks++;}
 static byte[] bytes(ZipFile z,String n)throws Exception{return z.getInputStream(z.getEntry(n+".class")).readAllBytes();}
 static byte[] canonical(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
 static MethodNode method(ClassNode c,String n,String d){return PatchNormalEmptyClose.method(c,n,d);}
 static void normalizeMax(ClassNode a,ClassNode b){for(MethodNode m:a.methods){MethodNode n=method(b,m.name,m.desc);m.maxStack=n.maxStack;m.maxLocals=n.maxLocals;}}
 static void same(ClassNode a,ClassNode b,String label){normalizeMax(a,b);need(Arrays.equals(canonical(a),canonical(b)),label);}
 static void inverse(ClassNode parent,ClassNode candidate){
  String name=parent.name;
  if(name.equals(PatchNormalEmptyClose.O)){
   need(candidate.methods.removeIf(m->m.name.equals("requireNormalClosedResponse")),"new normal parser present");
   need(candidate.methods.removeIf(m->m.name.equals("requireNormalEmptyDiagnostics")),"new normal diagnostic parser present");
  }else if(name.equals(PatchNormalEmptyClose.N)){
   need(candidate.methods.removeIf(m->m.name.equals("requireUnstartedClosePhase")),"new phase method present");
  }else{
   MethodNode m=method(candidate,"checkedProfileCleanup",PatchNormalEmptyClose.CHECK);int changed=0;
   for(AbstractInsnNode n:m.instructions)if(PatchNormalEmptyClose.call(n,PatchNormalEmptyClose.H,"requireClosedResponse")){
    MethodInsnNode v=(MethodInsnNode)n;AbstractInsnNode previous=n.getPrevious();
    while(previous!=null&&previous.getOpcode()<0)previous=previous.getPrevious();
    need(previous instanceof VarInsnNode&&previous.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)previous).var==6,"only original receipt passed to router");m.instructions.remove(previous);v.owner=PatchNormalEmptyClose.O;v.desc=PatchNormalEmptyClose.OLD;changed++;
   }
   need(changed==1,"unique empty branch router inverse");
  }
  same(candidate,parent,"all original class fields/methods/guards/handlers unchanged after explicit inverse: "+name);
 }
 static void check(byte[] parent,byte[] raw){
  ClassNode p=PatchNormalEmptyClose.parse(parent),c=PatchNormalEmptyClose.parse(raw),expected=PatchNormalEmptyClose.parse(parent);PatchNormalEmptyClose.apply(expected);
  same(c,expected,"only declared new-method and exact route delta: "+p.name);
  inverse(p,PatchNormalEmptyClose.parse(raw));
 }
 interface Mutation{void change(ClassNode c);}
 static void rejected(byte[] parent,byte[] raw,Mutation mutation,String label){
  ClassNode c=PatchNormalEmptyClose.parse(raw);mutation.change(c);int prior=checks;
  try{check(parent,canonical(c));}catch(IllegalStateException expected){checks=prior;need(true,"corruption rejected: "+label);return;}throw new IllegalStateException("corruption accepted "+label);
 }
 static void changeLiteral(MethodNode m){for(AbstractInsnNode n:m.instructions)if(n instanceof LdcInsnNode&&((LdcInsnNode)n).cst instanceof String){((LdcInsnNode)n).cst="unexpected-corruption";return;}throw new IllegalStateException("literal not found");}
 public static void main(String[] args)throws Exception{
  try(ZipFile p=new ZipFile(args[0]);ZipFile c=new ZipFile(args[1])){
   for(String n:new String[]{PatchNormalEmptyClose.O,PatchNormalEmptyClose.N,PatchNormalEmptyClose.S})check(bytes(p,n),bytes(c,n));
   String o=PatchNormalEmptyClose.O,n=PatchNormalEmptyClose.N,s=PatchNormalEmptyClose.S;
   rejected(bytes(p,o),bytes(c,o),x->changeLiteral(method(x,"requireClosedResponse",PatchNormalEmptyClose.OLD)),"original recovery method");
   rejected(bytes(p,o),bytes(c,o),x->changeLiteral(method(x,"requireNormalClosedResponse",PatchNormalEmptyClose.OLD)),"new clone field/identity guard");
   rejected(bytes(p,o),bytes(c,o),x->changeLiteral(method(x,"requireNormalEmptyDiagnostics","(Lorg/json/JSONObject;)V")),"original operation diagnostic checks");
   rejected(bytes(p,n),bytes(c,n),x->changeLiteral(method(x,"requireUnstartedClosePhase","(Lorg/json/JSONObject;)V")),"new clone current cap guard");
   rejected(bytes(p,n),bytes(c,n),x->{MethodNode m=x.methods.stream().filter(y->y.name.equals("claim")).findFirst().get();changeLiteral(m);},"original claim identity guard");
   rejected(bytes(p,s),bytes(c,s),x->{MethodNode m=method(x,"checkedProfileCleanup",PatchNormalEmptyClose.CHECK);for(AbstractInsnNode i:m.instructions)if(PatchNormalEmptyClose.call(i,PatchNormalEmptyClose.H,"requireClosedResponse")){((MethodInsnNode)i).owner="unreviewed/Route";return;}throw new IllegalStateException();},"unauthorized route");
  }
  System.out.println("{\"pass\":true,\"checks\":"+checks+",\"classes\":3,\"new_methods\":3,\"changed_original_methods\":1,\"corruption_controls\":6,\"original_methods_preserved_except_declared_router\":true,\"original_fields_and_synthetic_members_preserved\":true,\"phone_operations\":0}");
 }
}
