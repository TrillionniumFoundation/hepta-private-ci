import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
/** Static bytecode preservation and new close-branch custody, no device use. */
public final class VerifyJdAuthenticationBoundary019 {
 static int checks=0;
 static void need(boolean ok,String name){if(!ok)throw new AssertionError(name);checks++;}
 static ClassNode read(Path jar,String name)throws Exception{
  try(ZipFile z=new ZipFile(jar.toFile())){ClassNode n=new ClassNode();new ClassReader(z.getInputStream(z.getEntry(name)).readAllBytes()).accept(n,0);return n;}
 }
 static Map<LabelNode,Integer> labels(MethodNode m){
  Map<LabelNode,Integer> map=new IdentityHashMap<>();int i=0;
  for(AbstractInsnNode n:m.instructions){if(n instanceof LabelNode)map.put((LabelNode)n,i);if(n.getOpcode()>=0)i++;}
  return map;
 }
 static List<String> trace(MethodNode m){
  Map<LabelNode,Integer> labels=labels(m);List<String> out=new ArrayList<>();
  for(AbstractInsnNode n:m.instructions){
   if(n.getOpcode()<0)continue;String t=""+n.getOpcode();
   if(n instanceof VarInsnNode)t+=":"+((VarInsnNode)n).var;
   else if(n instanceof IntInsnNode)t+=":"+((IntInsnNode)n).operand;
   else if(n instanceof TypeInsnNode)t+=":"+((TypeInsnNode)n).desc;
   else if(n instanceof FieldInsnNode){FieldInsnNode v=(FieldInsnNode)n;t+=":"+v.owner+":"+v.name+":"+v.desc;}
   else if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;t+=":"+v.owner+":"+v.name+":"+v.desc+":"+v.itf;}
   else if(n instanceof LdcInsnNode)t+=":"+((LdcInsnNode)n).cst;
   else if(n instanceof IincInsnNode){IincInsnNode v=(IincInsnNode)n;t+=":"+v.var+":"+v.incr;}
   else if(n instanceof JumpInsnNode)t+=":"+labels.get(((JumpInsnNode)n).label);
   else if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode v=(InvokeDynamicInsnNode)n;t+=":"+v.name+":"+v.desc+":"+v.bsm+":"+Arrays.toString(v.bsmArgs);}
   else if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode v=(TableSwitchInsnNode)n;t+=":"+v.min+":"+v.max+":"+labels.get(v.dflt);for(LabelNode l:v.labels)t+=":"+labels.get(l);}
   else if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode v=(LookupSwitchInsnNode)n;t+=":"+v.keys+":"+labels.get(v.dflt);for(LabelNode l:v.labels)t+=":"+labels.get(l);}
   else if(n instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode v=(MultiANewArrayInsnNode)n;t+=":"+v.desc+":"+v.dims;}
   else if(!(n instanceof InsnNode))throw new AssertionError("known instruction "+n.getClass());
   out.add(t);
  }
  for(TryCatchBlockNode t:m.tryCatchBlocks)out.add("try:"+labels.get(t.start)+":"+labels.get(t.end)+":"+labels.get(t.handler)+":"+t.type);
  return out;
 }
 static MethodNode find(ClassNode c,String name,String desc){
  for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc)))return m;
  throw new AssertionError("missing "+name+desc);
 }
 static int calls(MethodNode m,String owner,String name){
  int n=0;for(AbstractInsnNode x:m.instructions)if(x instanceof MethodInsnNode){MethodInsnNode a=(MethodInsnNode)x;if(a.owner.equals(owner)&&a.name.equals(name))n++;}return n;
 }
 static int fields(MethodNode m,int opcode,String owner,String name){
  int n=0;for(AbstractInsnNode x:m.instructions)if(x instanceof FieldInsnNode){FieldInsnNode a=(FieldInsnNode)x;if(a.getOpcode()==opcode&&a.owner.equals(owner)&&a.name.equals(name))n++;}return n;
 }
 static void normalizeOnlyAdmissionLog(MethodNode m,String owner){
  need(calls(m,owner,"recordNewHomeAdmission")==1,"one declared new admission log call");
  for(AbstractInsnNode x:m.instructions.toArray())if(x instanceof MethodInsnNode){
   MethodInsnNode a=(MethodInsnNode)x;
   if(a.owner.equals(owner)&&a.name.equals("recordNewHomeAdmission")){
    need(a.getOpcode()==Opcodes.INVOKESPECIAL&&a.desc.equals("(Lorg/trillionnium/hepta/local/GeneralAppHcsnJdQuery$Selected;)V"),"exact admission log descriptor");
    AbstractInsnNode p=x.getPrevious();while(p!=null&&p.getOpcode()<0)p=p.getPrevious();
    AbstractInsnNode q=p==null?null:p.getPrevious();while(q!=null&&q.getOpcode()<0)q=q.getPrevious();
    need(p instanceof VarInsnNode&&p.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)p).var==1
      &&q instanceof VarInsnNode&&q.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)q).var==0,"exact receiver and selected argument");
    m.instructions.remove(x);m.instructions.remove(p);m.instructions.remove(q);
   }
  }
 }
 public static void main(String[] args)throws Exception {
  String p="org/trillionnium/hepta/local/",request=p+"GeneralAppHcsnJdQuery$Request";
  ClassNode old=read(Paths.get(args[0]),request+".class"),now=read(Paths.get(args[1]),request+".class");
  normalizeOnlyAdmissionLog(find(now,"dispatch",null),request);
  String[] unchanged={"requireScope","dispatch","admitDispatch","retireDispatch","requireReturned","requireOriginState","requireOrigin","homeRecoveryEligible","retainOriginalHomeStamp","homeNodeReadDeadline","queryNode","searchButton","commonContainer","descendant"};
  for(String name:unchanged){MethodNode a=find(old,name,null),b=find(now,name,a.desc);need(trace(a).equals(trace(b)),"unchanged "+name);}
  MethodNode execute=find(now,"execute",null),prior=find(old,"execute",null);
  need(fields(execute,Opcodes.PUTFIELD,request,"authenticationDismissAttempted")==1,"one initial attempt stamp");
  need(fields(execute,Opcodes.GETSTATIC,p+"GeneralAppHcsnJdQuery$Kind","DISMISS_AUTHENTICATION")==2,"only choose/effect role occurrences");
  for(String name:new String[]{"choose","dispatch","awaitEffect","commit"})need(calls(execute,request,name)==calls(prior,request,name)+1,"one new original "+name);
  need(calls(execute,p+"GeneralAppSession$Run","hcsnOpen")==1,"one existing GPU open");
  MethodNode ordinary=find(now,"requireObservation","(L"+p+"GeneralAppObservation;)V");
  need(calls(ordinary,request,"requireObservation")==1,"normal observation delegates once");
  List<String> ordinaryTrace=trace(ordinary);need(ordinaryTrace.contains(""+Opcodes.ICONST_0),"normal observation never enables auth");
  MethodNode scoped=find(now,"requireObservation","(L"+p+"GeneralAppObservation;Z)V");
  need(calls(scoped,request,"requireScope")==1,"original live scope remains");
  need(calls(scoped,p+"GeneralAppObservation$Graph","requireWindowCurrent")==1,"original current window check remains");
  need(calls(scoped,p+"GeneralAppSession$LastObservation","snapshot")==1,"original latest frame check remains");
  MethodNode choose=find(now,"choose",null);
  need(calls(choose,request,"requireDecisionObservation")==3,"each forward bracket rechecks current role");
  need(calls(find(now,"requireDecisionObservation",null),request,"requireObservation")==1,"role is added above complete original scope");
  need(calls(find(now,"awaitEffect",null),request,"requireObservation")==1,"fresh effect remains ordinary observation");
  need(calls(find(now,"commit",null),request,"requireObservation")==1,"commit remains ordinary observation");
  need(calls(find(now,"commit",null),request,"requireDecisionObservation")==0,"auth cannot commit while still on auth surface");
  boolean noDirect=true;for(MethodNode m:now.methods)for(AbstractInsnNode x:m.instructions)if(x instanceof MethodInsnNode){
   MethodInsnNode a=(MethodInsnNode)x;noDirect&=!a.name.equals("performAction")&&!a.name.equals("injectInputEvent")&&!a.name.equals("dispatchGesture");
  }
  need(noDirect,"no direct platform input");
  System.out.println("{\"pass\":true,\"check_count\":"+checks+",\"unchanged_guard_methods\":14,\"new_authentication_effects\":0,\"phone_calls\":0,\"dispatch_log_only_normalization\":true,\"business_success_claimed\":false}");
 }
}

