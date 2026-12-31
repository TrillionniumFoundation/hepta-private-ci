import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Three exact budget operands in two existing methods. No source reconstruction. */
public final class PatchFlightPrepareBudget {
    static final String R="org/trillionnium/hepta/local/GeneralAppResource";
    static final String B="org/trillionnium/hepta/local/GeneralAppPrepareRequestBudget";
    static final String P="org/trillionnium/hepta/local/GeneralAppPermissionPreparation";
    static final String S="org/trillionnium/hepta/local/GeneralAppPreferences$Selection";
    static final String I="org/trillionnium/hepta/background/ProfileInstallation";
    static final String U="org/trillionnium/hepta/background/ProfileIdentity";
    static final String START="(L"+P+";)V";
    static final String RPC="(L"+P+";Ljava/lang/String;IILorg/trillionnium/hepta/local/HeptaAccessibilityService$Cancellation;J)Lorg/json/JSONObject;";
    static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
    static ClassNode parse(byte[] b){ClassNode n=new ClassNode();new ClassReader(b).accept(n,0);return n;}
    static MethodNode method(ClassNode c,String n,String d){
        MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(n)&&m.desc.equals(d)){need(found==null,"duplicate method");found=m;}
        need(found!=null,"missing exact method "+n+d);return found;
    }
    static AbstractInsnNode prev(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
    static AbstractInsnNode next(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
    static LdcInsnNode constant(MethodNode m,long value){
        LdcInsnNode found=null;for(AbstractInsnNode n:m.instructions)if(n instanceof LdcInsnNode&&Objects.equals(((LdcInsnNode)n).cst,Long.valueOf(value))){need(found==null,"duplicate operand "+m.name+" "+value);found=(LdcInsnNode)n;}
        need(found!=null,"missing operand "+m.name+" "+value);return found;
    }
    static void target(InsnList x){
        x.add(new VarInsnNode(Opcodes.ALOAD,0));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,R,"selected","L"+S+";"));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,S,"target","L"+I+";"));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,I,"packageName","Ljava/lang/String;"));
        x.add(new VarInsnNode(Opcodes.ALOAD,0));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,R,"selected","L"+S+";"));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,S,"target","L"+I+";"));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,I,"profile","L"+U+";"));
        x.add(new FieldInsnNode(Opcodes.GETFIELD,U,"userId","I"));
    }
    static InsnList hook(int which){
        InsnList x=new InsnList();
        if(which==2)x.add(new VarInsnNode(Opcodes.ALOAD,2));
        target(x);
        if(which==1){
            x.add(new VarInsnNode(Opcodes.LLOAD,8));
            x.add(new VarInsnNode(Opcodes.ALOAD,1));
            x.add(new FieldInsnNode(Opcodes.GETFIELD,P,"deadline","J"));
            x.add(new VarInsnNode(Opcodes.ALOAD,0));
            x.add(new FieldInsnNode(Opcodes.GETFIELD,R,"expires","J"));
        }
        String name=which==0?"firstRequestCeilingMillis":which==1?"prepareCapMillis":"socketCeilingMillis";
        String desc=which==0?"(Ljava/lang/String;I)J":which==1?"(Ljava/lang/String;IJJJ)J":"(Ljava/lang/String;Ljava/lang/String;I)J";
        x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,name,desc,false));return x;
    }
    static void apply(ClassNode c){
        need(c.name.equals(R),"exact Resource class");
        MethodNode start=method(c,"start",START),rpc=method(c,"permissionRpc",RPC);
        LdcInsnNode a=constant(start,9500L),b=constant(rpc,9500L),s=constant(rpc,10000L);
        AbstractInsnNode pa=prev(a);
        need(pa instanceof MethodInsnNode&&((MethodInsnNode)pa).owner.equals("android/os/SystemClock")&&((MethodInsnNode)pa).name.equals("elapsedRealtime")&&next(a).getOpcode()==Opcodes.LADD,"original start clock + cap");
        need(prev(b) instanceof JumpInsnNode&&prev(b).getOpcode()==Opcodes.IFEQ&&next(b).getOpcode()==Opcodes.GOTO,"original prepare-only cap branch");
        need(prev(s) instanceof VarInsnNode&&prev(s).getOpcode()==Opcodes.ALOAD&&((VarInsnNode)prev(s)).var==14,"original request object before socket cap");
        start.instructions.insertBefore(a,hook(0));start.instructions.remove(a);
        rpc.instructions.insertBefore(b,hook(1));rpc.instructions.remove(b);
        rpc.instructions.insertBefore(s,hook(2));rpc.instructions.remove(s);
    }
    public static void main(String[] a)throws Exception{
        need(a.length==2,"parent JAR and new class path required");
        byte[] b;try(ZipFile z=new ZipFile(a[0])){b=z.getInputStream(z.getEntry(R+".class")).readAllBytes();}
        ClassNode c=parse(b);apply(c);
        ClassWriter w=new ClassWriter(new ClassReader(b),ClassWriter.COMPUTE_MAXS);c.accept(w);
        Path out=Path.of(a[1]);Files.createDirectories(out.getParent());Files.write(out,w.toByteArray(),StandardOpenOption.CREATE_NEW);
        System.out.println("{\"pass\":true,\"changed_methods\":2,\"budget_operands_replaced\":3,\"phone_calls\":0}");
    }
}
