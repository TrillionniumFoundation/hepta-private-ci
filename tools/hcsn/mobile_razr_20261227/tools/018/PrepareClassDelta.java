import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Compares executable instructions, old ABI and exception tables, excluding debug metadata. */
public final class PrepareClassDelta {
    static final String P="org/trillionnium/hepta/background/";
    static final String B=P+"BackgroundDisplayBroker";
    static final String A=B+"$PublicPolicyFailureAudit";
    static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
    static ClassNode read(byte[] b){ClassNode n=new ClassNode(Opcodes.ASM8);new ClassReader(b).accept(n,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);return n;}
    static String key(MethodNode m){return m.name+m.desc;}
    static int at(MethodNode m,LabelNode l){int i=0;for(AbstractInsnNode n:m.instructions){if(n==l)return i;if(n.getOpcode()>=0)i++;}throw new IllegalStateException("label missing");}
    static List<String> code(MethodNode m){
        List<String> a=new ArrayList<>();
        for(AbstractInsnNode n:m.instructions){
            int op=n.getOpcode();if(op<0)continue;String s=""+op;
            if(n instanceof VarInsnNode)s+=":"+((VarInsnNode)n).var;
            else if(n instanceof IntInsnNode)s+=":"+((IntInsnNode)n).operand;
            else if(n instanceof TypeInsnNode)s+=":"+((TypeInsnNode)n).desc;
            else if(n instanceof FieldInsnNode){FieldInsnNode x=(FieldInsnNode)n;s+=":"+x.owner+":"+x.name+":"+x.desc;}
            else if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;s+=":"+x.owner+":"+x.name+":"+x.desc+":"+x.itf;}
            else if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode x=(InvokeDynamicInsnNode)n;s+=":"+x.name+":"+x.desc+":"+x.bsm+":"+Arrays.deepToString(x.bsmArgs);}
            else if(n instanceof JumpInsnNode)s+=":"+at(m,((JumpInsnNode)n).label);
            else if(n instanceof LdcInsnNode)s+=":"+String.valueOf(((LdcInsnNode)n).cst);
            else if(n instanceof IincInsnNode){IincInsnNode x=(IincInsnNode)n;s+=":"+x.var+":"+x.incr;}
            else if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode x=(TableSwitchInsnNode)n;s+=":"+x.min+":"+x.max+":"+at(m,x.dflt);for(LabelNode l:x.labels)s+=":"+at(m,l);}
            else if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode x=(LookupSwitchInsnNode)n;s+=":"+x.keys+":"+at(m,x.dflt);for(LabelNode l:x.labels)s+=":"+at(m,l);}
            else if(n instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode x=(MultiANewArrayInsnNode)n;s+=":"+x.desc+":"+x.dims;}
            a.add(s);
        }
        for(TryCatchBlockNode t:m.tryCatchBlocks)a.add("catch:"+at(m,t.start)+":"+at(m,t.end)+":"+at(m,t.handler)+":"+t.type);
        return a;
    }
    static List<String> compare(byte[] oldBytes,byte[] newBytes,boolean allowChanges){
        ClassNode o=read(oldBytes),n=read(newBytes);need(o.name.equals(n.name),"class name");
        need(o.access==n.access&&Objects.equals(o.superName,n.superName)&&o.interfaces.equals(n.interfaces),"class ABI "+o.name);
        Map<String,FieldNode> nf=new HashMap<>();for(FieldNode f:n.fields)nf.put(f.name+f.desc,f);
        for(FieldNode f:o.fields){FieldNode g=nf.get(f.name+f.desc);need(g!=null&&f.access==g.access&&Objects.equals(f.value,g.value),"old field "+o.name+"."+f.name);}
        Map<String,MethodNode> nm=new HashMap<>();for(MethodNode m:n.methods)nm.put(key(m),m);
        List<String> changed=new ArrayList<>();
        for(MethodNode m:o.methods){MethodNode v=nm.get(key(m));need(v!=null&&m.access==v.access&&m.exceptions.equals(v.exceptions),"old method "+o.name+"."+key(m));
            if(!code(m).equals(code(v))){changed.add(key(m));need(allowChanges,"unrelated executable changed "+o.name+"."+key(m));}}
        return changed;
    }
    public static void main(String[] args)throws Exception{
        need(args.length==2,"parent JAR compiled classes");Path dir=Paths.get(args[1]);List<String> changes=new ArrayList<>();int compared=0;
        Set<String> allowedBroker=new HashSet<>(Arrays.asList("perform(L"+P+"BrokerProtocol$Request;)[B","launchProfile(L"+P+"BrokerProtocol$Request;Z)Z"));
        Set<String> allowedAudit=new HashSet<>(Arrays.asList("<init>()V","operationPhase(L"+A+"$OperationPhase;)V","recordOperation(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;J)V","operationEvidence()Ljava/util/Map;"));
        try(JarFile j=new JarFile(args[0])){
            for(Path f:(Iterable<Path>)Files.walk(dir)::iterator){if(!f.toString().endsWith(".class"))continue;String e=dir.relativize(f).toString().replace('\\','/');
                JarEntry z=j.getJarEntry(e);if(z==null){need(e.equals(P+"GeneralAppPrepareStageTiming.class"),"unexpected new class "+e);continue;}
                String name=e.substring(0,e.length()-6);boolean selected=name.equals(B)||name.equals(A);
                List<String> delta=compare(j.getInputStream(z).readAllBytes(),Files.readAllBytes(f),selected);compared++;
                if(selected){Set<String> allowed=name.equals(B)?allowedBroker:allowedAudit;for(String d:delta)need(allowed.contains(d),"outside selected methods "+name+"."+d);need(new HashSet<>(delta).equals(allowed),"expected exact method delta "+name+" "+delta);changes.add(name+":"+delta);}
                else need(delta.isEmpty(),"other nested class changed");
            }
        }
        need(compared>=2,"compiled family missing");System.out.println("{\"pass\":true,\"old_class_abis_checked\":"+compared+",\"selected_changed_classes\":2,\"unchanged_other_method_instructions_and_handlers\":true,\"changed_methods\":\""+changes.toString().replace("\\","\\\\").replace("\"","\\\"")+"\"}");
    }
}
