import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Add a normal-only parser; original recovery parser and its methods are untouched. */
public final class PatchNormalEmptyClose {
 static final String O="org/trillionnium/hepta/background/ReleasedUndispatchedProfileOrigin";
 static final String B="org/trillionnium/hepta/background/GeneralAppNormalEmptyProtocol";
 static final String N="org/trillionnium/hepta/local/GeneralAppResource$NormalCleanupReply";
 static final String S="org/trillionnium/hepta/local/BackgroundSession";
 static final String H="org/trillionnium/hepta/local/GeneralAppNormalEmptyClose";
 static final String OLD="(Lorg/json/JSONObject;Lorg/trillionnium/hepta/background/ProfileInstallation;Ljava/lang/String;ILjava/lang/String;JLjava/lang/String;)V";
 static final String CHECK="(Lorg/json/JSONObject;Lorg/trillionnium/hepta/background/ProfileInstallation;Lorg/trillionnium/hepta/background/PublicOwnGroupPolicy$Scope;Ljava/lang/String;IZL"+N+";)Lorg/json/JSONObject;";
 static final String PHASE="(Lorg/json/JSONObject;JJJJJ)V";
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
 static ClassNode parse(byte[] raw){ClassNode c=new ClassNode();new ClassReader(raw).accept(c,0);return c;}
 static MethodNode method(ClassNode c,String name,String desc){MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(found==null,"duplicate method");found=m;}need(found!=null,"missing method "+name+desc);return found;}
 static MethodNode cloneMethod(MethodNode m,String name){MethodNode n=new MethodNode(m.access,name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
 static AbstractInsnNode next(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
 static boolean call(AbstractInsnNode n,String owner,String name){return n instanceof MethodInsnNode&&((MethodInsnNode)n).owner.equals(owner)&&((MethodInsnNode)n).name.equals(name);}
 static void requireNew(ClassNode c,String name){for(MethodNode m:c.methods)need(!m.name.equals(name),"new method already present");}
 static void origin(ClassNode c){
  need(c.name.equals(O),"exact old origin class");requireNew(c,"requireNormalClosedResponse");requireNew(c,"requireNormalEmptyDiagnostics");
  MethodNode body=cloneMethod(method(c,"requireClosedResponse",OLD),"requireNormalClosedResponse");int fields=0,diagnostics=0;
  for(AbstractInsnNode n:body.instructions){
   if(call(n,"org/trillionnium/hepta/background/PublicProfileBusinessAbsenceRecovery","keys")&&fields==0){MethodInsnNode m=(MethodInsnNode)n;need(m.desc.equals("(Lorg/json/JSONObject;[Ljava/lang/String;)V"),"original keys descriptor");m.owner=B;m.name="requireFields";fields++;}
   if(call(n,O,"requireEmptyDiagnostics")){((MethodInsnNode)n).name="requireNormalEmptyDiagnostics";diagnostics++;}
  }
  need(fields==1&&diagnostics==1,"exact normal-only parser hooks");
  MethodNode d=cloneMethod(method(c,"requireEmptyDiagnostics","(Lorg/json/JSONObject;)V"),"requireNormalEmptyDiagnostics");
  need(d.tryCatchBlocks.isEmpty()&&(d.localVariables==null||d.localVariables.isEmpty()),"no hidden handler/local variable ranges in diagnostic block");
  AbstractInsnNode start=null,end=null;
  for(AbstractInsnNode n:d.instructions){
   if(n instanceof VarInsnNode&&n.getOpcode()==Opcodes.ASTORE&&((VarInsnNode)n).var==3){need(start==null,"unique third diagnostic local");start=next(n);}
   if(start!=null&&call(n,O,"no")){end=n;break;}
  }
  need(start instanceof VarInsnNode&&start.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)start).var==1&&end!=null,"exact original first policy-diagnostic block");
  need(next(start).getOpcode()==Opcodes.ICONST_4,"original4 policy fields");
  InsnList hook=new InsnList();hook.add(new VarInsnNode(Opcodes.ALOAD,0));hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,"requirePolicyDiagnostics","(Lorg/json/JSONObject;)V",false));
  d.instructions.insertBefore(start,hook);AbstractInsnNode after=end.getNext();int removed=0;
  for(AbstractInsnNode n=start;n!=after;){AbstractInsnNode next=n.getNext();d.instructions.remove(n);removed++;n=next;}
  need(removed>30,"complete first policy block removed");
  // Removing the first policy block also removes its initial APPEND frame.
  // Recompute frames only for this newly added method; every original method remains untouched.
  ClassWriter frames=new ClassWriter(ClassWriter.COMPUTE_FRAMES|ClassWriter.COMPUTE_MAXS);
  frames.visit(c.version,c.access,c.name,c.signature,c.superName,c.interfaces.toArray(new String[0]));
  d.accept(frames);frames.visitEnd();ClassNode computed=parse(frames.toByteArray());
  need(computed.methods.size()==1,"only new diagnostic method recomputed");
  d=computed.methods.get(0);c.methods.add(body);c.methods.add(d);
 }
 static void reply(ClassNode c){
  need(c.name.equals(N),"exact original live reply");requireNew(c,"requireUnstartedClosePhase");
  MethodNode m=cloneMethod(method(c,"requirePhase","(Lorg/json/JSONObject;)V"),"requireUnstartedClosePhase");int changed=0;
  for(AbstractInsnNode n:m.instructions)if(call(n,S,"requireGeneralNormalCleanupPhase")){MethodInsnNode v=(MethodInsnNode)n;need(v.desc.equals(PHASE),"original private captured interval");v.owner=B;v.name="requireRpcPhase";changed++;}
  need(changed==1,"only terminal validation call changed; original cap guard retained");c.methods.add(m);
 }
 static void session(ClassNode c){
  need(c.name.equals(S),"exact BackgroundSession");MethodNode m=method(c,"checkedProfileCleanup",CHECK);int changed=0;
  for(AbstractInsnNode n:m.instructions)if(call(n,O,"requireClosedResponse")){
   MethodInsnNode v=(MethodInsnNode)n;need(v.desc.equals(OLD),"original empty-owned route");
   m.instructions.insertBefore(v,new VarInsnNode(Opcodes.ALOAD,6));v.owner=H;v.desc=OLD.substring(0,OLD.length()-2)+"L"+N+";)V";changed++;
  }
  need(changed==1,"only empty-owned normal route extended");
 }
 static void apply(ClassNode c){if(c.name.equals(O))origin(c);else if(c.name.equals(N))reply(c);else if(c.name.equals(S))session(c);else throw new IllegalStateException("unexpected class");}
 public static void main(String[] args)throws Exception{
  need(args.length==2,"parent JAR and output class directory");try(ZipFile z=new ZipFile(args[0])){
   for(String name:new String[]{O,N,S}){
    byte[] raw=z.getInputStream(z.getEntry(name+".class")).readAllBytes();ClassNode c=parse(raw);apply(c);ClassWriter w=new ClassWriter(new ClassReader(raw),ClassWriter.COMPUTE_MAXS);c.accept(w);
    Path out=Path.of(args[1],name+".class");Files.createDirectories(out.getParent());Files.write(out,w.toByteArray(),StandardOpenOption.CREATE_NEW);
   }
  }
  System.out.println("{\"pass\":true,\"modified_classes\":3,\"original_methods_changed\":1,\"new_methods\":3,\"phone_operations\":0}");
 }
}
