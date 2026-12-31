import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import java.security.MessageDigest;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Two straight-line hooks in the exact original first-request owner. */
public final class PatchPrepareBrokerBudget {
    static final String C="org/trillionnium/hepta/background/GeneralAppLaunchBudget$BrokerState";
    static final String B="org/trillionnium/hepta/background/GeneralAppPrepareBrokerBudget";
    static final String R="org/trillionnium/hepta/background/BrokerProtocol$Request";
    static final String G="org/trillionnium/hepta/background/BrokerProtocol$Config";
    static void need(boolean value,String reason){if(!value)throw new IllegalStateException(reason);}
    static ClassNode parse(byte[] raw){ClassNode c=new ClassNode();new ClassReader(raw).accept(c,0);return c;}
    static MethodNode method(ClassNode c,String name,String desc){
        MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(found==null,"duplicate method");found=m;}
        need(found!=null,"missing method "+name+desc);return found;
    }
    static AbstractInsnNode next(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
    static InsnList candidateHook(){
        InsnList x=new InsnList();x.add(new VarInsnNode(Opcodes.ILOAD,7));x.add(new VarInsnNode(Opcodes.ALOAD,1));
        x.add(new VarInsnNode(Opcodes.ALOAD,0));x.add(new FieldInsnNode(Opcodes.GETFIELD,C,"config","L"+G+";"));
        x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,"includeFirstPrepare","(ZL"+R+";L"+G+";)Z",false));
        x.add(new VarInsnNode(Opcodes.ISTORE,7));return x;
    }
    static InsnList deadlineHook(){
        InsnList x=new InsnList();x.add(new VarInsnNode(Opcodes.ALOAD,1));x.add(new VarInsnNode(Opcodes.ALOAD,0));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,C,"config","L"+G+";"));x.add(new VarInsnNode(Opcodes.LLOAD,2));
        x.add(new VarInsnNode(Opcodes.ALOAD,0));x.add(new FieldInsnNode(Opcodes.GETFIELD,C,"expires","J"));
        x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,"requirePrepareBudget","(L"+R+";L"+G+";JJ)V",false));return x;
    }
    static void apply(ClassNode c){
        need(c.name.equals(C),"exact BrokerState required");
        MethodNode accept=method(c,"accept","(L"+R+";IJZZ)V");
        need((accept.access&Opcodes.ACC_SYNCHRONIZED)!=0,"original synchronized acceptance");
        AbstractInsnNode slot=null;
        for(AbstractInsnNode n:accept.instructions)if(n instanceof VarInsnNode&&n.getOpcode()==Opcodes.ISTORE&&((VarInsnNode)n).var==7){need(slot==null,"unique original candidate store");slot=n;}
        need(slot!=null&&next(slot) instanceof VarInsnNode&&next(slot).getOpcode()==Opcodes.ILOAD&&((VarInsnNode)next(slot)).var==7,"original candidate before original first gate");
        accept.instructions.insert(slot,candidateHook());
        MethodNode deadline=method(c,"checkFirstDeadline","(L"+R+";J)V");AbstractInsnNode end=null;
        for(AbstractInsnNode n:deadline.instructions)if(n.getOpcode()==Opcodes.RETURN){need(end==null,"unique original successful deadline return");end=n;}
        need(end!=null,"deadline return required");deadline.instructions.insertBefore(end,deadlineHook());
    }
    public static void main(String[] args)throws Exception{
        need(args.length==2,"parent JAR and class output required");byte[] raw;
        try(ZipFile z=new ZipFile(args[0])){raw=z.getInputStream(z.getEntry(C+".class")).readAllBytes();}
        ClassNode c=parse(raw);apply(c);ClassWriter w=new ClassWriter(new ClassReader(raw),ClassWriter.COMPUTE_MAXS);c.accept(w);
        Path out=Path.of(args[1]);Files.createDirectories(out.getParent());Files.write(out,w.toByteArray(),StandardOpenOption.CREATE_NEW);
        System.out.println("{\"pass\":true,\"changed_methods\":2,\"inserted_instructions\":13,\"phone_operations\":0}");
    }
}
