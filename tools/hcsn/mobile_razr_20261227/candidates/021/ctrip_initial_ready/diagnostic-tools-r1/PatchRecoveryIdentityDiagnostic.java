import java.io.*;import java.nio.file.*;import java.util.*;import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;
/** Adds failure-only phase/PID context. Original predicates, refusals, retries,
 * /proc reads, branch targets and success paths are retained. */
public final class PatchRecoveryIdentityDiagnostic {
 static final String G="org/trillionnium/hepta/background/",P=G+"ProfileRecoveryProcesses",M=G+"GeneralAppRecoveryMain",H=G+"ProfileRecoveryIdentityConflict";
 static void need(boolean x,String m){if(!x)throw new IllegalStateException(m);}
 static AbstractInsnNode prev(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
 static int pidArgument(AbstractInsnNode at,boolean directory){
  AbstractInsnNode p=at;
  for(int i=0;i<32;i++){
   p=prev(p);need(p!=null,"missing predicate argument");
   if(!(p instanceof MethodInsnNode))continue;MethodInsnNode m=(MethodInsnNode)p;
   if(directory&&m.owner.equals(P+"$Proc")&&m.name.equals("directory")&&m.desc.equals("(I)L"+P+"$Directory;")){
    AbstractInsnNode arg=prev(p);need(arg instanceof VarInsnNode&&arg.getOpcode()==Opcodes.ILOAD,"directory pid argument");return ((VarInsnNode)arg).var;
   }
   if(!directory&&m.owner.equals("java/util/Set")&&m.name.equals("contains")&&m.desc.equals("(Ljava/lang/Object;)Z")){
    AbstractInsnNode box=prev(p);need(box instanceof MethodInsnNode&&((MethodInsnNode)box).owner.equals("java/lang/Integer")&&((MethodInsnNode)box).name.equals("valueOf")&&((MethodInsnNode)box).desc.equals("(I)Ljava/lang/Integer;"),"set boxed pid");
    AbstractInsnNode arg=prev(box);need(arg instanceof VarInsnNode&&arg.getOpcode()==Opcodes.ILOAD,"set pid argument");return ((VarInsnNode)arg).var;
   }
  }
  throw new IllegalStateException("no exact predicate PID producer");
 }
 static void processes(ClassNode c){
  int total=0;
  for(MethodNode m:c.methods){
   int ordinal=0;
   for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
    MethodInsnNode call=(MethodInsnNode)n;
    if(call.getOpcode()!=Opcodes.INVOKESTATIC||!call.owner.equals(P)||!call.name.equals("need")||!call.desc.equals("(ZLjava/lang/String;)V"))continue;
    AbstractInsnNode literal=prev(call);if(!(literal instanceof LdcInsnNode)||!"RECOVERY_PROC_IDENTITY_CHANGED".equals(((LdcInsnNode)literal).cst))continue;
    String stage;int pid;
    if(m.name.equals("verifyRow")){
     String[] stages={"RETRY_DIRECTORY_CHANGED","RETRY_KERNEL_IDENTITY_CHANGED","ROW_KERNEL_IDENTITY_CHANGED","ROW_DIRECTORY_CHANGED"};
     need(ordinal<stages.length,"extra verifyRow conflict");stage=stages[ordinal];pid=1;
    }else if(m.name.equals("captureBusiness")){
     String[] stages={"VANISHED_PID_PRESENT_AT_WAVE","VANISHED_PID_PRESENT_AT_CLOSING_LIST","VANISHED_PID_PRESENT_AT_CLOSING_READ","CLOSING_DIRECTORY_CHANGED"};
     need(ordinal<stages.length,"extra business conflict");stage=stages[ordinal];pid=pidArgument(call,ordinal==3);
    }else if(m.name.equals("presentDefunct")){
     need(ordinal==0,"extra defunct conflict");stage="DEFUNCT_ROW_CHANGED";pid=5;
    }else throw new IllegalStateException("unexpected identity conflict method "+m.name);
    InsnList q=new InsnList();q.add(new VarInsnNode(Opcodes.ILOAD,pid));q.add(new LdcInsnNode(stage));m.instructions.insertBefore(call,q);
    call.owner=H;call.name="require";call.desc="(ZLjava/lang/String;ILjava/lang/String;)V";
    System.out.println(m.name+" conflict="+ordinal+" pid_local="+pid+" stage="+stage);ordinal++;total++;
   }
   if(m.name.equals("verifyRow"))need(ordinal==4,"verifyRow identity checks");
   if(m.name.equals("presentDefunct"))need(ordinal==1,"defunct identity checks");
   if(m.name.equals("captureBusiness")&&m.desc.contains("CensusScope"))need(ordinal==4,"business identity checks");
  }
  need(total==9,"all nine identity checks");
 }
 static void mainClass(ClassNode c){
  MethodNode f=null;for(MethodNode m:c.methods)if(m.name.equals("failure")&&m.desc.equals("(Ljava/util/concurrent/atomic/AtomicBoolean;Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)V"))f=m;
  need(f!=null,"original failure overload");
  InsnList q=new InsnList();for(int i=0;i<4;i++)q.add(new VarInsnNode(Opcodes.ALOAD,i));
  q.add(new MethodInsnNode(Opcodes.INVOKESTATIC,H,"emitIfExact",f.desc.substring(0,f.desc.length()-1)+"Z",false));
  LabelNode ordinary=new LabelNode();q.add(new JumpInsnNode(Opcodes.IFEQ,ordinary));q.add(new InsnNode(Opcodes.RETURN));q.add(ordinary);f.instructions.insert(q);
 }
 public static void main(String[]a)throws Exception{
  need(a.length==2,"parent.jar new-output");Path out=Path.of(a[1]);Files.createDirectory(out);
  try(ZipFile z=new ZipFile(a[0])){
   for(String name:new String[]{P,M}){
    ClassNode c=new ClassNode(Opcodes.ASM8);try(InputStream in=z.getInputStream(z.getEntry(name+".class"))){new ClassReader(in.readAllBytes()).accept(c,0);}
    if(name.equals(P))processes(c);else mainClass(c);
    ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS|ClassWriter.COMPUTE_FRAMES){protected ClassLoader getClassLoader(){return PatchRecoveryIdentityDiagnostic.class.getClassLoader();}};c.accept(w);
    Path p=out.resolve(name+".class");Files.createDirectories(p.getParent());Files.write(p,w.toByteArray(),StandardOpenOption.CREATE_NEW);
   }
  }
 }
}
