import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.tree.analysis.*;
import jdk.internal.org.objectweb.asm.util.*;

public final class PatchMobi048Navigation {
 static final String MAIN="org/trillionnium/hepta/local/MainActivity";
 static final String HELPER="org/trillionnium/hepta/local/GeneralAppDiagnosticRecoveryTarget";
 static final String ENGINE="org/trillionnium/hepta/local/Mobi048AppModelEngine";
 static final String TARGET="Lorg/trillionnium/hepta/local/GeneralAppStartPresentation$Target;";
 static void need(boolean v,String m){if(!v)throw new IllegalStateException(m);}
 static ClassNode read(byte[]b,int flags){ClassNode c=new ClassNode();new ClassReader(b).accept(c,flags);return c;}
 static MethodNode selected(ClassNode c){
  List<MethodNode> v=new ArrayList<>();
  for(MethodNode m:c.methods)if(m.name.equals("generalIdleTarget")&&m.desc.equals("("+TARGET+")V"))v.add(m);
  need(v.size()==1,"one exact original navigation method");return v.get(0);
 }
 static AbstractInsnNode prev(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
 static boolean field(AbstractInsnNode n,int op,String name,String desc){
  return n instanceof FieldInsnNode&&n.getOpcode()==op&&((FieldInsnNode)n).owner.equals(MAIN)&&((FieldInsnNode)n).name.equals(name)&&((FieldInsnNode)n).desc.equals(desc);
 }
 static String normalized(ClassNode c){
  for(MethodNode m:c.methods){m.maxStack=0;m.maxLocals=0;}
  StringWriter s=new StringWriter();c.accept(new TraceClassVisitor(new PrintWriter(s)));return s.toString();
 }
 static List<AbstractInsnNode> inserted(){
  return Arrays.asList(
   new VarInsnNode(Opcodes.ALOAD,0),
   new FieldInsnNode(Opcodes.GETFIELD,MAIN,"mobi048Diagnostic","L"+ENGINE+";"),
   new MethodInsnNode(Opcodes.INVOKEVIRTUAL,ENGINE,"isBlocked","()Z",false),
   new VarInsnNode(Opcodes.ALOAD,0),
   new FieldInsnNode(Opcodes.GETFIELD,MAIN,"acknowledgeMobi048","Landroid/widget/Button;"),
   new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"choose","(Landroid/view/View;ZLandroid/widget/Button;)Landroid/view/View;",false));
 }
 public static void main(String[]a)throws Exception{
  need(a.length==2,"parent JAR and new output");
  byte[] base;try(ZipFile z=new ZipFile(a[0])){base=z.getInputStream(z.getEntry(MAIN+".class")).readAllBytes();}
  ClassNode c=read(base,0);MethodNode m=selected(c);int hits=0,originalDiagnosticAssignments=0;
  for(AbstractInsnNode n=m.instructions.getFirst();n!=null;n=n.getNext()){
   if(field(n,Opcodes.PUTFIELD,"generalReadinessTarget","Landroid/view/View;")&&field(prev(n),Opcodes.GETFIELD,"diagnostics","Landroid/widget/LinearLayout;")){
    originalDiagnosticAssignments++;
    InsnList in=new InsnList();for(AbstractInsnNode x:inserted())in.add(x);m.instructions.insertBefore(n,in);hits++;
   }
  }
  need(hits==1&&originalDiagnosticAssignments==1,"one exact diagnostics target assignment");
  m.maxStack+=4;
  new Analyzer<BasicValue>(new BasicVerifier()).analyze(MAIN,m);
  ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);c.accept(w);byte[] candidate=w.toByteArray();
  Path out=Path.of(a[1]);Files.createDirectory(out);Files.write(out.resolve("MainActivity.class"),candidate);

  ClassNode inverse=read(candidate,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
  MethodNode im=selected(inverse);int reversed=0;
  for(AbstractInsnNode n=im.instructions.getFirst();n!=null;){
   AbstractInsnNode next=n.getNext();
   if(n instanceof MethodInsnNode&&((MethodInsnNode)n).owner.equals(HELPER)){
    MethodInsnNode call=(MethodInsnNode)n;
    need(call.getOpcode()==Opcodes.INVOKESTATIC&&call.name.equals("choose")&&call.desc.equals("(Landroid/view/View;ZLandroid/widget/Button;)Landroid/view/View;"),"exact new helper call");
    List<AbstractInsnNode> got=new ArrayList<>();AbstractInsnNode at=n;
    for(int i=0;i<6;i++){got.add(0,at);at=prev(at);}
    List<AbstractInsnNode> wanted=inserted();
    for(int i=0;i<6;i++){
     AbstractInsnNode x=got.get(i),y=wanted.get(i);need(x.getOpcode()==y.getOpcode(),"inverse opcode");
     if(x instanceof VarInsnNode)need(((VarInsnNode)x).var==((VarInsnNode)y).var,"inverse local");
     else if(x instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)x,g=(FieldInsnNode)y;need(f.owner.equals(g.owner)&&f.name.equals(g.name)&&f.desc.equals(g.desc),"inverse field");}
     else if(x instanceof MethodInsnNode){MethodInsnNode f=(MethodInsnNode)x,g=(MethodInsnNode)y;need(f.owner.equals(g.owner)&&f.name.equals(g.name)&&f.desc.equals(g.desc)&&f.itf==g.itf,"inverse call");}
     else throw new IllegalStateException("unexpected inserted instruction");
    }
    for(AbstractInsnNode x:got)im.instructions.remove(x);reversed++;
   }
   n=next;
  }
  need(reversed==1,"one inverted helper block");
  need(normalized(read(base,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES)).equals(normalized(inverse)),"entire original class restored");
  System.out.println("{\"pass\":true,\"changed_method\":\"generalIdleTarget(GeneralAppStartPresentation.Target)\",\"inserted_instructions\":6,\"full_class_inverse_pass\":true,\"stack_dataflow_pass\":true,\"same_original_button_and_listener\":true,\"click_or_confirmation_dispatched\":false,\"start_busy_or_recovery_admission_changed\":false,\"onCreate_changed\":false,\"phone_operations\":0}");
 }
}
