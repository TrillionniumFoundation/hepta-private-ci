import java.nio.file.*;
import java.io.*;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Verifies every original method instruction, frame, handler and annotation. */
public final class VerifyNotallyPreProofTransform {
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
 static ClassNode parse(byte[] b){ClassNode n=new ClassNode(Opcodes.ASM8);new ClassReader(b).accept(n,0);return n;}
 static String text(MethodNode m){Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter s=new StringWriter();t.print(new PrintWriter(s));return s.toString();}
 static String field(FieldNode f){return f.access+":"+f.name+":"+f.desc+":"+f.signature+":"+f.value;}
 public static void main(String[] args)throws Exception {
  need(args.length==2,"original transformed");ClassNode a=parse(Files.readAllBytes(Paths.get(args[0]))),b=parse(Files.readAllBytes(Paths.get(args[1])));
  need(a.name.equals(b.name)&&a.access==b.access&&a.version==b.version&&a.superName.equals(b.superName)&&a.interfaces.equals(b.interfaces),"class identity");
  need(a.fields.size()==b.fields.size()&&a.methods.size()==b.methods.size(),"member count");
  for(int i=0;i<a.fields.size();i++)need(field(a.fields.get(i)).equals(field(b.fields.get(i))),"field ABI");
  int altered=0,originalInstructions=0;
  for(int i=0;i<a.methods.size();i++) {
   MethodNode x=a.methods.get(i),y=b.methods.get(i);
   need(x.name.equals(y.name)&&x.desc.equals(y.desc)&&x.access==y.access&&Objects.equals(x.signature,y.signature)&&x.exceptions.equals(y.exceptions),"method ABI");
   if(x.name.equals("captureOnce")&&x.desc.equals(PatchNotallyPreProofRead.CAPTURE)) {
    MethodInsnNode call=null;int count=0;
    for(AbstractInsnNode n:y.instructions.toArray())if(n instanceof MethodInsnNode&&((MethodInsnNode)n).owner.equals(PatchNotallyPreProofRead.P+"NotallyPreProofStability")){call=(MethodInsnNode)n;count++;}
    need(count==1&&call.name.equals("beforeFirstOwnershipRead")&&call.desc.equals(PatchNotallyPreProofRead.HELPER)&&call.getOpcode()==Opcodes.INVOKESTATIC,"one exact helper call");
    AbstractInsnNode[] seq=new AbstractInsnNode[9];seq[8]=call;for(int k=7;k>=0;k--)seq[k]=seq[k+1].getPrevious();
    int[] op={Opcodes.ALOAD,Opcodes.ALOAD,Opcodes.LLOAD,Opcodes.ALOAD,Opcodes.GETFIELD,Opcodes.ILOAD,Opcodes.ILOAD,Opcodes.ALOAD,Opcodes.INVOKESTATIC};int[] slot={0,12,4,8,-1,1,6,7,-1};
    for(int k=0;k<9;k++){need(seq[k].getOpcode()==op[k],"inserted opcode "+k);if(slot[k]>=0)need(((VarInsnNode)seq[k]).var==slot[k],"inserted local "+k);}
    FieldInsnNode f=(FieldInsnNode)seq[4];need(f.owner.equals(PatchNotallyPreProofRead.O+"$CaptureReadTiming")&&f.name.equals("childRecovery")&&f.desc.equals(PatchNotallyPreProofRead.RECOVERY),"original recovery field");
    AbstractInsnNode before=seq[0].getPrevious();need(before instanceof VarInsnNode&&before.getOpcode()==Opcodes.ASTORE&&((VarInsnNode)before).var==12,"after first graph store");
    int at=y.instructions.indexOf(call),coverage=0;
    for(TryCatchBlockNode t:y.tryCatchBlocks)if(t.type==null&&y.instructions.indexOf(t.start)<=at&&at<y.instructions.indexOf(t.end))coverage++;
    need(coverage==2,"original timing and graph finally cover helper");
    for(AbstractInsnNode n:seq)y.instructions.remove(n);
    need(y.maxLocals==x.maxLocals,"locals unchanged");need(y.maxStack>=x.maxStack,"sufficient original operand stack");y.maxStack=x.maxStack;altered++;
   }
   need(text(x).equals(text(y)),"original instruction/frame/handler/debug changed: "+x.name+x.desc);
   for(AbstractInsnNode n:x.instructions.toArray())if(n.getOpcode()>=0)originalInstructions++;
  }
  need(altered==1,"one transformed method");
  System.out.println("{\"pass\":true,\"changed_methods\":1,\"inserted_instructions\":9,\"all_original_instruction_streams_preserved\":true,\"original_instruction_count\":"+originalInstructions+",\"method_count\":"+a.methods.size()+",\"field_count\":"+a.fields.size()+",\"original_finally_coverage_count\":2,\"original_deadline_predicate_unchanged\":true,\"original_dispatch_methods_unchanged\":true}");
 }
}
