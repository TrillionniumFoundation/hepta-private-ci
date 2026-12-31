import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Actual final-JAR ABI, original-method preservation, and new custody boundary.
 * No transformation is written back to a production class or archive. */
public final class VerifyJdNewRoundBoundary {
 static final String P="org/trillionnium/hepta/local/GeneralAppHcsnJdQuery";
 static final String Q=P+"$Request",RET=Q+"$HomeProposalRetirement";
 static int checks,originalMethods,abiMethods,abiFields,syntheticMethods;
 static void need(boolean b,String n){if(!b)throw new AssertionError(n);checks++;}
 static boolean family(String n){return n.equals(P+".class")||n.startsWith(P+"$")&&n.endsWith(".class");}
 static ClassNode read(ZipFile z,String n)throws Exception{
  ClassNode c=new ClassNode();new ClassReader(z.getInputStream(z.getEntry(n)).readAllBytes()).accept(c,0);return c;
 }
 static MethodNode method(ClassNode c,String n){return VerifyJdAuthenticationBoundary019.find(c,n,null);}
 static List<String> trace(MethodNode m){return VerifyJdAuthenticationBoundary019.trace(m);}
 static int calls(MethodNode m,String o,String n){return VerifyJdAuthenticationBoundary019.calls(m,o,n);}
 static String key(MethodNode m){return m.name+m.desc;}
 static AbstractInsnNode previousReal(AbstractInsnNode n){n=n.getPrevious();while(n!=null&&n.getOpcode()<0)n=n.getPrevious();return n;}
 static int indexOfCall(MethodNode m,String o,String n){
  int i=0,out=-1;for(AbstractInsnNode x:m.instructions){if(x instanceof MethodInsnNode){MethodInsnNode a=(MethodInsnNode)x;
   if(a.owner.equals(o)&&a.name.equals(n)){need(out==-1,"one call position "+n);out=i;}}if(x.getOpcode()>=0)i++;}
  need(out>=0,"required call "+n);return out;
 }
 static void preserve(ClassNode old,ClassNode now){
  need(old.name.equals(now.name)&&old.access==now.access&&Objects.equals(old.superName,now.superName)
   &&old.interfaces.equals(now.interfaces)&&Objects.equals(old.signature,now.signature),"original class identity "+old.name);
  Map<String,FieldNode> fs=new HashMap<>();for(FieldNode f:now.fields)fs.put(f.name+":"+f.desc,f);
  for(FieldNode f:old.fields){FieldNode n=fs.get(f.name+":"+f.desc);
   need(n!=null&&f.access==n.access&&Objects.equals(f.signature,n.signature)&&Objects.equals(f.value,n.value),"retained field "+old.name+"/"+f.name);
   if((f.access&Opcodes.ACC_PRIVATE)==0)abiFields++;}
  Map<String,MethodNode> ms=new HashMap<>();for(MethodNode m:now.methods)ms.put(key(m),m);
  for(MethodNode m:old.methods){MethodNode n=ms.get(key(m));
   need(n!=null&&m.access==n.access&&Objects.equals(m.signature,n.signature)&&m.exceptions.equals(n.exceptions),"retained method ABI "+old.name+"/"+key(m));
   if((m.access&Opcodes.ACC_PRIVATE)==0)abiMethods++;
   boolean changed=old.name.equals(Q)&&Arrays.asList("dispatchHome","dispatch","commit").contains(m.name);
   if(!changed){need(trace(m).equals(trace(n)),"unchanged original method "+old.name+"/"+key(m));originalMethods++;}
   if((m.access&Opcodes.ACC_SYNTHETIC)!=0){need(trace(m).equals(trace(n)),"unchanged synthetic body "+old.name+"/"+key(m));syntheticMethods++;}
  }
 }
 static AbstractInsnNode nextReal(AbstractInsnNode n){n=n.getNext();while(n!=null&&n.getOpcode()<0)n=n.getNext();return n;}
 static List<MethodInsnNode> sites(MethodNode m,String owner,String name){
  List<MethodInsnNode> out=new ArrayList<>();for(AbstractInsnNode x:m.instructions)if(x instanceof MethodInsnNode){
   MethodInsnNode v=(MethodInsnNode)x;if(v.owner.equals(owner)&&v.name.equals(name))out.add(v);}
  return out;
 }
 static void freshCleanup(MethodNode m){
  String observation="org/trillionnium/hepta/local/GeneralAppObservation";
  List<MethodInsnNode> capture=sites(m,observation,"capture"),close=sites(m,observation,"close");
  need(capture.size()==1&&close.size()==2,"one capture and javac normal/exception finally close copies");
  AbstractInsnNode store=nextReal(capture.get(0));need(store instanceof VarInsnNode&&store.getOpcode()==Opcodes.ASTORE,"captured live object retained");
  int fresh=((VarInsnNode)store).var;AbstractInsnNode zero=nextReal(store),keepStore=nextReal(zero);
  need(zero.getOpcode()==Opcodes.ICONST_0&&keepStore instanceof VarInsnNode&&keepStore.getOpcode()==Opcodes.ISTORE,"keep begins false after capture");
  int keep=((VarInsnNode)keepStore).var;
  for(MethodInsnNode x:close){AbstractInsnNode receiver=previousReal(x),branch=previousReal(receiver),condition=previousReal(branch);
   need(receiver instanceof VarInsnNode&&receiver.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)receiver).var==fresh,"both finally copies close same live fresh object");
   need(condition instanceof VarInsnNode&&condition.getOpcode()==Opcodes.ILOAD&&((VarInsnNode)condition).var==keep,"both copies read same keep flag");
   need(branch instanceof JumpInsnNode&&branch.getOpcode()==Opcodes.IFNE&&nextReal(((JumpInsnNode)branch).label)==nextReal(x),"only true keep skips its exact close");
  }
  List<MethodInsnNode> dispatch=sites(m,Q,"dispatch"),choose=sites(m,Q,"choose"),proof=sites(m,Q,"requireObservation");
  need(dispatch.size()==1&&choose.size()==1&&proof.size()==1,"one full proof choose dispatch for cleanup custody");
  int writes=0;
  for(AbstractInsnNode x:m.instructions)if(x instanceof VarInsnNode&&x.getOpcode()==Opcodes.ISTORE&&((VarInsnNode)x).var==keep){
   writes++;if(x==keepStore)continue;
   AbstractInsnNode one=previousReal(x);need(one.getOpcode()==Opcodes.ICONST_1&&previousReal(one)==dispatch.get(0),"keep true only after original dispatcher returns");
  }
  need(writes==2,"exact keep initialization and successful-return writes");
  int covered=0;
  for(TryCatchBlockNode t:m.tryCatchBlocks)if(t.type==null
    &&m.instructions.indexOf(t.start)<=m.instructions.indexOf(proof.get(0))
    &&m.instructions.indexOf(t.start)>m.instructions.indexOf(capture.get(0))
    &&m.instructions.indexOf(t.end)>m.instructions.indexOf(dispatch.get(0))){
   covered++;need(m.instructions.indexOf(t.end)<=m.instructions.indexOf(close.get(0))
     &&m.instructions.indexOf(t.handler)>m.instructions.indexOf(close.get(0))
     &&m.instructions.indexOf(t.handler)<m.instructions.indexOf(close.get(1)),"full read proof choose and dispatch flow to exception finally");
   AbstractInsnNode caught=nextReal(t.handler);need(caught instanceof VarInsnNode&&caught.getOpcode()==Opcodes.ASTORE,"finally retains original throwable");
   AbstractInsnNode load=nextReal(close.get(1)),thrower=nextReal(load);
   need(load instanceof VarInsnNode&&load.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)load).var==((VarInsnNode)caught).var&&thrower.getOpcode()==Opcodes.ATHROW,"exception finally rethrows original throwable");
  }
  need(covered==1,"exact covering exception finally for complete fresh lifecycle");
 }
 static void cleanupNegativeControls(MethodNode original){
  for(int mode=0;mode<6;mode++){
   MethodNode m=new MethodNode(original.access,original.name,original.desc,original.signature,original.exceptions.toArray(new String[0]));original.accept(m);
   List<MethodInsnNode> close=sites(m,"org/trillionnium/hepta/local/GeneralAppObservation","close");
   if(mode<2)m.instructions.remove(close.get(mode));
   if(mode==2)((VarInsnNode)previousReal(close.get(1))).var++;
   if(mode==3)m.tryCatchBlocks.clear();
   if(mode==4)((JumpInsnNode)previousReal(previousReal(close.get(1)))).setOpcode(Opcodes.IFEQ);
   if(mode==5){AbstractInsnNode d=sites(m,Q,"dispatch").get(0);m.instructions.set(nextReal(d),new InsnNode(Opcodes.ICONST_0));}
   int previousChecks=checks;boolean refused=false;try{freshCleanup(m);}catch(AssertionError expected){refused=true;}finally{checks=previousChecks;}
   need(refused,"in-memory missing/corrupt finally mutation rejected "+mode);
  }
 }
 static void newBoundary(ClassNode now,ClassNode retired){
  MethodNode eligible=method(now,"homeNewRoundEligible"),retire=method(now,"retireHomeSelection");
  MethodNode step=method(now,"retireHomeProposalForNewRound"),admit=method(now,"recordNewHomeAdmission");
  need(calls(eligible,"org/trillionnium/hepta/local/GeneralAppObservation","targetStateChangedStale")==1,"actual typed stale gate");
  need(calls(eligible,"org/trillionnium/hepta/local/GeneralAppSession$DispatchGate$UnclaimedBoundary","unchanged")==1,"actual unchanged Gate witness");
  need(calls(retire,Q,"homeNewRoundEligible")==1,"retirement rechecks original selected custody");
  int pendingWrites=0,retirementWrites=0;
  for(AbstractInsnNode x:retire.instructions)if(x instanceof FieldInsnNode&&x.getOpcode()==Opcodes.PUTFIELD){FieldInsnNode f=(FieldInsnNode)x;
   if(f.owner.equals(Q)&&f.name.equals("pending")){pendingWrites++;need(previousReal(x).getOpcode()==Opcodes.ACONST_NULL,"old pending explicitly cleared");}
   if(f.owner.equals(Q)&&f.name.equals("homeRetirement"))retirementWrites++;
   need(!Arrays.asList("state","verifiedInputs","forwards","decisions","actions","modelRounds").contains(f.name),"retirement cannot commit/reset counters "+f.name);
  }
  need(pendingWrites==1&&retirementWrites==1,"single irreversible retirement write");
  need(calls(retire,"org/trillionnium/hepta/local/GeneralAppSession$DispatchGate$UnclaimedBoundary","consume")==0,"consume alone is not retirement");
  String gate="org/trillionnium/hepta/local/GeneralAppSession$DispatchGate$UnclaimedBoundary";
  int a=indexOfCall(step,Q,"retireHomeSelection"),b=indexOfCall(step,gate,"consume"),c=indexOfCall(step,"org/trillionnium/hepta/local/GeneralAppSession$Run","boundHcsnRead");
  int d=indexOfCall(step,"org/trillionnium/hepta/local/GeneralAppObservation","capture"),e=indexOfCall(step,Q,"choose"),f=indexOfCall(step,Q,"dispatch");
  need(a<b&&b<c&&c<d&&d<e&&e<f,"retire then original boundary then new full read choose dispatch");
  need(calls(step,Q,"requireObservation")==1&&calls(step,Q,"sameHomeTask")==2,"new complete observation retains original task proof");
  freshCleanup(step);cleanupNegativeControls(step);
  need(calls(step,"org/trillionnium/hepta/local/GeneralAppSession$Run$HcsnReadLimit","close")>=2,"custody limit closes on success and exception");
  Map<LabelNode,Integer> labels=VerifyJdAuthenticationBoundary019.labels(step);int pos=0;
  for(AbstractInsnNode x:step.instructions){if(x instanceof JumpInsnNode)need(labels.get(((JumpInsnNode)x).label)>pos,"new route has no retry back edge");if(x.getOpcode()>=0)pos++;}
  need(calls(method(now,"dispatchHome"),Q,"homeNewRoundEligible")==1&&calls(method(now,"dispatchHome"),Q,"recoverHomeBeforeClaim")==1,"new protocol does not replace legacy recovery");
  need(calls(method(now,"dispatch"),Q,"recordNewHomeAdmission")==1,"new admission log only in original dispatch");
  need(calls(admit,Q,"requireScope")==1&&calls(admit,Q,"retiredHomeStateCurrent")==1,"admission log requires same live scope and retirement");
  Set<String> markers=new HashSet<>(Arrays.asList("lastVerifiedEffectKind","lastVerifiedEffectObservation","lastVerifiedEffectAttemptId","lastVerifiedEffectStateSha"));
  for(String marker:markers){int count=0;for(MethodNode m:now.methods)for(AbstractInsnNode x:m.instructions)
   if(x instanceof FieldInsnNode&&x.getOpcode()==Opcodes.PUTFIELD){FieldInsnNode v=(FieldInsnNode)x;
    if(v.owner.equals(Q)&&v.name.equals(marker)){count++;need(m.name.equals("commit"),"marker only from actual commit "+marker);}}
   need(count==1,"exact one marker write "+marker);}
  for(MethodNode m:now.methods)if(Arrays.asList("homeVerifiedPrefixCurrent","homeNewRoundEligible","retireHomeSelection","retiredHomeStateCurrent","retireHomeProposalForNewRound","recordNewHomeAdmission").contains(m.name))
   for(AbstractInsnNode x:m.instructions){
    if(x instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)x;
     need(!Arrays.asList("performAction","injectInputEvent","dispatchGesture","stop","claimAction","invoke").contains(v.name),"no direct platform/claim/reset "+m.name+"/"+v.name);}
    if(x instanceof FieldInsnNode&&x.getOpcode()==Opcodes.PUTFIELD){FieldInsnNode v=(FieldInsnNode)x;
     need(!Arrays.asList("state","verifiedInputs","forwards","decisions","actions","modelRounds","dispatchGate","originalTask","resource","runtime","expires").contains(v.name),"no new state/budget/owner replacement "+m.name+"/"+v.name);}
   }
  need(calls(method(retired,"<init>"),"java/util/UUID","randomUUID")==1,"one typed retirement nonce");
 }
 public static void main(String[] args)throws Exception{
  Set<String> before=new TreeSet<>(),after=new TreeSet<>();ClassNode request=null,retired=null;
  try(ZipFile old=new ZipFile(args[0]);ZipFile now=new ZipFile(args[1])){
   for(Enumeration<? extends ZipEntry> e=old.entries();e.hasMoreElements();){String n=e.nextElement().getName();if(family(n))before.add(n);}
   for(Enumeration<? extends ZipEntry> e=now.entries();e.hasMoreElements();){String n=e.nextElement().getName();if(family(n))after.add(n);}
   Set<String> expected=new TreeSet<>(before);expected.add(RET+".class");need(after.equals(expected),"only declared retirement class added");
   for(String n:before){ClassNode a=read(old,n),b=read(now,n);preserve(a,b);if(b.name.equals(Q))request=b;}
   retired=read(now,RET+".class");
  }
  need(request!=null,"original Request retained");newBoundary(request,retired);
  System.out.println("{\"pass\":true,\"check_count\":"+checks+",\"unchanged_original_methods\":"+originalMethods+
   ",\"retained_nonprivate_methods\":"+abiMethods+",\"retained_nonprivate_fields\":"+abiFields+",\"unchanged_synthetic_methods\":"+syntheticMethods+
   ",\"cleanup_mutation_controls\":6,\"bytecode_written\":false,\"phone_calls\":0,\"model_calls\":0,\"full_workflow_executed\":false}");
 }
}
