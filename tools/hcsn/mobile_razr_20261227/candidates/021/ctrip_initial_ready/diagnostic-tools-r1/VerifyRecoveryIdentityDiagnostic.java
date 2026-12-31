import java.io.*;import java.util.*;import java.util.zip.*;import org.json.*;import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;
/** Exact inverse of only failure diagnostics. Every original guard is compared. */
public final class VerifyRecoveryIdentityDiagnostic {
 static final String G="org/trillionnium/hepta/background/",P=G+"ProfileRecoveryProcesses",M=G+"GeneralAppRecoveryMain",H=G+"ProfileRecoveryIdentityConflict";
 static final List<String> checks=new ArrayList<>();
 static void yes(boolean ok,String s){if(!ok)throw new IllegalStateException(s);checks.add(s);}
 static AbstractInsnNode prev(AbstractInsnNode n){return VerifyInitialReadyPreservation.prev(n);}
 static void inverse(ClassNode c){
  if(c.name.equals(P)){int total=0;
   for(MethodNode m:c.methods){int ordinal=0;for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
    MethodInsnNode q=(MethodInsnNode)n;if(!q.owner.equals(H)||!q.name.equals("require"))continue;
    yes(q.desc.equals("(ZLjava/lang/String;ILjava/lang/String;)V"),"exact diagnostic descriptor / "+m.name+"/"+ordinal);
    AbstractInsnNode stage=prev(q),pid=prev(stage),error=prev(pid);
    String[] expected=m.name.equals("verifyRow")?new String[]{"RETRY_DIRECTORY_CHANGED","RETRY_KERNEL_IDENTITY_CHANGED","ROW_KERNEL_IDENTITY_CHANGED","ROW_DIRECTORY_CHANGED"}:
      m.name.equals("captureBusiness")?new String[]{"VANISHED_PID_PRESENT_AT_WAVE","VANISHED_PID_PRESENT_AT_CLOSING_LIST","VANISHED_PID_PRESENT_AT_CLOSING_READ","CLOSING_DIRECTORY_CHANGED"}:
      m.name.equals("presentDefunct")?new String[]{"DEFUNCT_ROW_CHANGED"}:new String[0];
    yes(ordinal<expected.length&&stage instanceof LdcInsnNode&&expected[ordinal].equals(((LdcInsnNode)stage).cst),"exact original guard phase / "+m.name+"/"+ordinal);
    yes(pid instanceof VarInsnNode&&pid.getOpcode()==Opcodes.ILOAD&&error instanceof LdcInsnNode&&"RECOVERY_PROC_IDENTITY_CHANGED".equals(((LdcInsnNode)error).cst),"unchanged error/PID producer / "+m.name+"/"+ordinal);
    int slot=((VarInsnNode)pid).var;
    int expectedSlot=m.name.equals("verifyRow")?1:m.name.equals("presentDefunct")?5:PatchRecoveryIdentityDiagnostic.pidArgument(error,ordinal==3);
    yes(slot==expectedSlot,"PID from exact original predicate / "+m.name+"/"+ordinal);
    m.instructions.remove(stage);m.instructions.remove(pid);q.owner=P;q.name="need";q.desc="(ZLjava/lang/String;)V";ordinal++;total++;
   }}
   yes(total==9,"all nine guards classified with no extra predicate");return;
  }
  yes(c.name.equals(M),"checker class identity");MethodNode f=null;for(MethodNode m:c.methods)if(m.name.equals("failure")&&m.desc.endsWith("Ljava/lang/Throwable;)V"))f=m;
  yes(f!=null,"exact original throwable failure overload");
  MethodInsnNode call=VerifyInitialReadyPreservation.one(f,H,"emitIfExact");AbstractInsnNode start=call;for(int i=0;i<4;i++)start=prev(start);
  for(int i=0;i<4;i++){VerifyInitialReadyPreservation.requireVar(start,Opcodes.ALOAD,i);start=VerifyInitialReadyPreservation.next(start);}
  AbstractInsnNode first=call;for(int i=0;i<4;i++)first=prev(first);
  AbstractInsnNode branch=VerifyInitialReadyPreservation.next(call),ret=VerifyInitialReadyPreservation.next(branch);
  yes(branch instanceof JumpInsnNode&&branch.getOpcode()==Opcodes.IFEQ&&ret.getOpcode()==Opcodes.RETURN,"formatting failure retains original fallback");
  VerifyInitialReadyPreservation.removeReal(f,first,7);
 }
 static void compare(ClassNode before,ClassNode after){
  Map<String,String>a=VerifyInitialReadyPreservation.abi(before),b=VerifyInitialReadyPreservation.abi(after);
  yes(a.equals(b),"all original nonprivate members unchanged / "+before.name);
  inverse(after);yes(VerifyInitialReadyPreservation.fields(before).equals(VerifyInitialReadyPreservation.fields(after)),"all original fields unchanged / "+before.name);
  Map<String,String>x=new TreeMap<>(),y=new TreeMap<>();for(MethodNode m:before.methods)x.put(m.name+m.desc,VerifyInitialReadyPreservation.body(m));for(MethodNode m:after.methods)y.put(m.name+m.desc,VerifyInitialReadyPreservation.body(m));
  yes(x.keySet().equals(y.keySet()),"no original methods added/removed / "+before.name);
  for(String n:x.keySet())if(!x.get(n).equals(y.get(n)))throw new IllegalStateException("original predicate/control flow changed "+before.name+"."+n);
  checks.add("all original instructions/exception tables after diagnostic inverse / "+before.name);
 }
 public static void main(String[]a)throws Exception{
  if(a.length!=2)throw new IllegalArgumentException("parent final");try(ZipFile p=new ZipFile(a[0]);ZipFile f=new ZipFile(a[1])){
   for(String n:new String[]{P,M})compare(VerifyInitialReadyPreservation.node(VerifyInitialReadyPreservation.bytes(p,n)),VerifyInitialReadyPreservation.node(VerifyInitialReadyPreservation.bytes(f,n)));
   int nested=0;Enumeration<? extends ZipEntry> entries=p.entries();while(entries.hasMoreElements()){
    String n=entries.nextElement().getName();if(n.startsWith(P+"$")||n.startsWith(M+"$")){
     try(InputStream i=p.getInputStream(p.getEntry(n));InputStream j=f.getInputStream(f.getEntry(n))){yes(Arrays.equals(i.readAllBytes(),j.readAllBytes()),"original nested class unchanged / "+n);nested++;}
    }
   }yes(nested>0,"original native proc adapter/selfpin/row/parser classes retained");
  }
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks)
   .put("original_conflict_predicates_unchanged",true).put("new_retry_logic",false).put("new_proc_reads",0).put("phone_operations",0));
 }
}
