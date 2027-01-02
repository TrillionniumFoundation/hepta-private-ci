import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Apply an allowlisted method overlay to the actual JAR, retaining later route overlays. */
public final class ApplyReadScopeOverlay {
  static final String PREFIX="org/trillionnium/hepta/local/";
  static final String REQUEST=PREFIX+"GeneralAppHcsnSearchProposal$Request";
  static final String PROPOSAL=PREFIX+"GeneralAppHcsnSearchProposal$Proposal";
  static final String ORIGIN=PREFIX+"GeneralAppSearchOrigin";
  static final String ACTUAL_SHA="13bc27f0b2a7c7ea55ef6a6989515477974ddf2b4bdd280af1bbdf25697ed178";
  static void need(boolean b,String reason){if(!b)throw new IllegalStateException(reason);}
  static String hash(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
  static ClassNode read(byte[] b){ClassNode n=new ClassNode(Opcodes.ASM7);new ClassReader(b).accept(n,0);return n;}
  static MethodNode method(ClassNode c,String name,String desc){MethodNode r=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(r==null,"ambiguous method "+name);r=m;}need(r!=null,"missing method "+name);return r;}
  static MethodNode cloneMethod(MethodNode m){MethodNode n=new MethodNode(Opcodes.ASM7,m.access,m.name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
  static String semantic(MethodNode m){
    ClassNode holder=new ClassNode(Opcodes.ASM7);holder.version=Opcodes.V1_8;holder.access=Opcodes.ACC_PUBLIC;holder.name="Holder";holder.superName="java/lang/Object";holder.methods.add(cloneMethod(m));
    ClassWriter out=new ClassWriter(0);holder.accept(out);ClassNode stripped=new ClassNode(Opcodes.ASM7);new ClassReader(out.toByteArray()).accept(stripped,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
    Textifier p=new Textifier();stripped.methods.get(0).accept(new TraceMethodVisitor(p));StringWriter w=new StringWriter();p.print(new PrintWriter(w));return m.access+"\n"+m.desc+"\n"+w;
  }
  static void sameBaseline(ClassNode actual,ClassNode base,String name,String desc){need(semantic(method(actual,name,desc)).equals(semantic(method(base,name,desc))),"affected method differs from actual baseline: "+actual.name+"."+name);}
  static void replace(ClassNode actual,ClassNode candidate,String name){MethodNode old=method(actual,name,null),fresh=method(candidate,name,old.desc);actual.methods.set(actual.methods.indexOf(old),cloneMethod(fresh));}
  static void add(ClassNode actual,MethodNode fresh){for(MethodNode m:actual.methods)need(!m.name.equals(fresh.name)||!m.desc.equals(fresh.desc),"new method already exists");actual.methods.add(fresh);}
  static AbstractInsnNode previousReal(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
  public static void main(String[] args)throws Exception {
    need(args.length==4,"actual, baseline compiled jar, candidate compiled jar, fresh output required");
    Path actualPath=Path.of(args[0]),output=Path.of(args[3]);need(!Files.exists(output),"fresh output required");
    need(hash(Files.readAllBytes(actualPath)).equals(ACTUAL_SHA),"actual JAR pin changed");
    Map<String,byte[]> patches=new LinkedHashMap<>();
    try(JarFile actualJar=new JarFile(args[0]);JarFile baseJar=new JarFile(args[1]);JarFile candidateJar=new JarFile(args[2])) {
      for(String name:new String[]{REQUEST,PROPOSAL,ORIGIN}) {
        String entry=name+".class";
        ClassNode actual=read(actualJar.getInputStream(actualJar.getJarEntry(entry)).readAllBytes());
        ClassNode base=read(baseJar.getInputStream(baseJar.getJarEntry(entry)).readAllBytes());
        ClassNode candidate=read(candidateJar.getInputStream(candidateJar.getJarEntry(entry)).readAllBytes());
        if(name.equals(REQUEST)) {
          String ctor="(L"+PREFIX+"GeneralAppSession$Run;L"+PREFIX+"GeneralAppObservation;)V";
          sameBaseline(actual,base,"<init>",ctor);sameBaseline(actual,base,"requireScope","()V");
          MethodNode constructor=method(actual,"<init>",ctor);int rebound=0;
          for(AbstractInsnNode n:constructor.instructions)if(n instanceof InvokeDynamicInsnNode) {
            InvokeDynamicInsnNode call=(InvokeDynamicInsnNode)n;
            for(int i=0;i<call.bsmArgs.length;i++)if(call.bsmArgs[i] instanceof Handle) {
              Handle h=(Handle)call.bsmArgs[i];
              if(h.getOwner().equals(REQUEST)&&h.getName().equals("requireScope")&&h.getDesc().equals("()V")) {
                call.bsmArgs[i]=new Handle(h.getTag(),h.getOwner(),"requireReadScope",h.getDesc(),h.isInterface());rebound++;
              }
            }
          }
          need(rebound==1,"exactly one CurrentTask callback must be rebound");
          MethodNode read=cloneMethod(method(actual,"requireScope","()V"));read.name="requireReadScope";int removed=0;
          for(AbstractInsnNode n=read.instructions.getFirst();n!=null;) {
            AbstractInsnNode next=n.getNext();
            if(n instanceof FieldInsnNode) {
              FieldInsnNode f=(FieldInsnNode)n;
              if(f.getOpcode()==Opcodes.GETFIELD&&f.owner.equals(REQUEST)&&f.name.equals("thread")&&f.desc.equals("Ljava/lang/Thread;")) {
                AbstractInsnNode receiver=previousReal(f),current=previousReal(receiver),branch=f.getNext();
                while(branch!=null&&branch.getOpcode()<0)branch=branch.getNext();
                need(receiver instanceof VarInsnNode&&receiver.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)receiver).var==0,"thread owner receiver changed");
                need(current instanceof MethodInsnNode&&current.getOpcode()==Opcodes.INVOKESTATIC&&((MethodInsnNode)current).owner.equals("java/lang/Thread")&&((MethodInsnNode)current).name.equals("currentThread"),"current thread check changed");
                need(branch instanceof JumpInsnNode&&branch.getOpcode()==Opcodes.IF_ACMPNE,"thread rejection branch changed");
                next=branch.getNext();read.instructions.remove(current);read.instructions.remove(receiver);read.instructions.remove(f);read.instructions.remove(branch);removed++;
              }
            }
            n=next;
          }
          need(removed==1,"exactly one thread predicate must be separated");
          need(semantic(read).equals(semantic(method(candidate,"requireReadScope","()V"))),"compiled read-scope body differs from all retained original predicates");
          replace(actual,candidate,"requireScope");add(actual,read);
        } else if(name.equals(PROPOSAL)) {
          sameBaseline(actual,base,"requireCurrent",null);
          MethodNode read=cloneMethod(method(actual,"requireCurrent",null));read.name="requireReadCurrent";int changed=0;
          for(AbstractInsnNode n:read.instructions)if(n instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)n;if(m.owner.equals(REQUEST)&&m.name.equals("requireScope")&&m.desc.equals("()V")){m.name="requireReadScope";changed++;}}
          need(changed==1,"one Proposal liveness call required");
          need(semantic(read).equals(semantic(method(candidate,"requireReadCurrent",null))),"read Proposal predicates changed");add(actual,read);
        } else {
          for(String method:new String[]{"requireSource","publish","claimCalendar","claimArrivalCity","claimFlightQuery"}) {
            sameBaseline(actual,base,method,null);replace(actual,candidate,method);
          }
          add(actual,cloneMethod(method(candidate,"requireOwnerThread","()V")));
        }
        ClassWriter writer=new ClassWriter(0);actual.accept(writer);patches.put(entry,writer.toByteArray());
      }
      try(JarOutputStream out=new JarOutputStream(Files.newOutputStream(output,StandardOpenOption.CREATE_NEW))) {
        Enumeration<JarEntry> entries=actualJar.entries();
        while(entries.hasMoreElements()) {
          JarEntry original=entries.nextElement();byte[] bytes=patches.get(original.getName());if(bytes==null)bytes=actualJar.getInputStream(original).readAllBytes();
          JarEntry fresh=new JarEntry(original.getName());fresh.setTime(original.getTime());out.putNextEntry(fresh);out.write(bytes);out.closeEntry();
        }
      }
    }
    System.out.println("HOST_METHOD_OVERLAY_CREATED classes="+patches.size()+" sha256="+hash(Files.readAllBytes(output)));
  }
}
