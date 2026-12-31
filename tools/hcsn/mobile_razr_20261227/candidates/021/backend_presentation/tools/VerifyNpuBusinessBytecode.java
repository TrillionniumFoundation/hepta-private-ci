import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.jar.*;
import java.util.stream.Collectors;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** HOST-only verification of actual class control flow. No class transformation or execution. */
public final class VerifyNpuBusinessBytecode implements Opcodes {
    static int checks;static final String A="org/trillionnium/hepta/local/HcsnLocalInferenceAdapter";
    static final String GPU="org/trillionnium/hepta/hcsn/HcsnGpuForward";
    static void need(boolean v,String text){checks++;if(!v)throw new AssertionError(text);}
    static byte[] bytes(JarFile jar,String n)throws Exception{return jar.getInputStream(jar.getJarEntry(n+".class")).readAllBytes();}
    static ClassNode parse(byte[] bytes){ClassNode out=new ClassNode();new ClassReader(bytes).accept(out,0);return out;}
    static MethodNode method(ClassNode c,String n,String d){return c.methods.stream().filter(m->m.name.equals(n)&&(d==null||m.desc.equals(d))).reduce((a,b)->{throw new AssertionError("ambiguous method "+n);}).orElseThrow(()->new AssertionError("missing method "+n));}
    static List<AbstractInsnNode> code(MethodNode m){List<AbstractInsnNode> out=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(n.getOpcode()>=0)out.add(n);return out;}
    static int target(MethodNode m,LabelNode label){AbstractInsnNode n=label;while(n!=null&&n.getOpcode()<0)n=n.getNext();return n==null?code(m).size():code(m).indexOf(n);}
    static String token(AbstractInsnNode n,MethodNode m){
        String p=n.getOpcode()+":";
        if(n instanceof MethodInsnNode){MethodInsnNode a=(MethodInsnNode)n;return p+a.owner+"."+a.name+a.desc+":"+a.itf;}
        if(n instanceof FieldInsnNode){FieldInsnNode a=(FieldInsnNode)n;return p+a.owner+"."+a.name+a.desc;}
        if(n instanceof VarInsnNode)return p+((VarInsnNode)n).var;
        if(n instanceof IntInsnNode)return p+((IntInsnNode)n).operand;
        if(n instanceof TypeInsnNode)return p+((TypeInsnNode)n).desc;
        if(n instanceof LdcInsnNode)return p+String.valueOf(((LdcInsnNode)n).cst);
        if(n instanceof JumpInsnNode)return p+target(m,((JumpInsnNode)n).label);
        if(n instanceof IincInsnNode){IincInsnNode a=(IincInsnNode)n;return p+a.var+","+a.incr;}
        if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode a=(InvokeDynamicInsnNode)n;return p+a.name+a.desc+a.bsm+Arrays.toString(a.bsmArgs);}
        if(n instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode a=(MultiANewArrayInsnNode)n;return p+a.desc+":"+a.dims;}
        if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode a=(TableSwitchInsnNode)n;return p+a.min+":"+a.max+":"+target(m,a.dflt)+":"+a.labels.stream().map(l->target(m,l)).collect(Collectors.toList());}
        if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode a=(LookupSwitchInsnNode)n;return p+a.keys+":"+target(m,a.dflt)+":"+a.labels.stream().map(l->target(m,l)).collect(Collectors.toList());}
        return p;
    }
    static String normalized(MethodNode m){
        List<String> out=new ArrayList<>();out.add(m.access+":"+m.desc+":"+m.maxLocals+":"+m.maxStack+":"+m.exceptions);
        for(AbstractInsnNode n:code(m))out.add(token(n,m));
        for(TryCatchBlockNode t:m.tryCatchBlocks)out.add("catch:"+target(m,t.start)+":"+target(m,t.end)+":"+target(m,t.handler)+":"+t.type);
        return out.toString();
    }
    static boolean predicate(AbstractInsnNode n){return n instanceof MethodInsnNode&&((MethodInsnNode)n).owner.equals("org/trillionnium/hepta/local/LocalRuntimeConfig")&&((MethodInsnNode)n).name.equals("hcsnNpuBusinessConfiguration")&&((MethodInsnNode)n).desc.equals("()Z");}
    static Set<Integer> reach(MethodNode m,boolean npu){
        List<AbstractInsnNode> ns=code(m);Set<Integer> seen=new TreeSet<>();ArrayDeque<Integer> todo=new ArrayDeque<>();todo.add(0);
        while(!todo.isEmpty()){
            int i=todo.removeFirst();if(i<0||i>=ns.size()||!seen.add(i))continue;AbstractInsnNode n=ns.get(i);int op=n.getOpcode();
            for(TryCatchBlockNode t:m.tryCatchBlocks)if(i>=target(m,t.start)&&i<target(m,t.end))todo.add(target(m,t.handler));
            if(n instanceof JumpInsnNode){int dest=target(m,((JumpInsnNode)n).label);
                if(i>0&&predicate(ns.get(i-1))){need(op==IFEQ||op==IFNE,"unsupported explicit configuration branch");boolean taken=op==IFEQ?!npu:npu;todo.add(taken?dest:i+1);}
                else {todo.add(dest);if(op!=GOTO)todo.add(i+1);}continue;
            }
            if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode s=(TableSwitchInsnNode)n;todo.add(target(m,s.dflt));for(LabelNode l:s.labels)todo.add(target(m,l));continue;}
            if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode s=(LookupSwitchInsnNode)n;todo.add(target(m,s.dflt));for(LabelNode l:s.labels)todo.add(target(m,l));continue;}
            if(op==ATHROW||op>=IRETURN&&op<=RETURN)continue;todo.add(i+1);
        }return seen;
    }
    static boolean gpu(AbstractInsnNode n){
        if(n instanceof TypeInsnNode&&((TypeInsnNode)n).desc.equals(GPU))return true;
        if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;
            return x.owner.equals(GPU)||x.owner.equals("org/trillionnium/hepta/hcsn/hia/HiaCheckedHcsnProvider$Bound")&&x.name.equals("step")
                    ||x.owner.equals("org/trillionnium/hepta/local/HcsnQnnDiagnosticSelection")&&x.name.equals("admitted");
        }return false;
    }
    static Set<String> reachableCalls(MethodNode m,boolean npu){Set<String> out=new TreeSet<>();List<AbstractInsnNode> ns=code(m);for(int i:reach(m,npu)){AbstractInsnNode n=ns.get(i);if(n instanceof MethodInsnNode){MethodInsnNode a=(MethodInsnNode)n;out.add(a.owner+"."+a.name+a.desc);}}return out;}
    static void branch(MethodNode m,String required,boolean positiveGpu){
        List<AbstractInsnNode> ns=code(m);Set<Integer> live=reach(m,true);need(live.stream().noneMatch(i->gpu(ns.get(i))),"GPU/diagnostic reachable under explicit NPU: "+m.name);
        need(reachableCalls(m,true).stream().anyMatch(s->s.startsWith(A+"."+required+"(")),"NPU branch target missing "+m.name);
        if(positiveGpu)need(reach(m,false).stream().anyMatch(i->gpu(ns.get(i))),"actual old GPU path control missing "+m.name);
    }
    static void rejected(Runnable action,String name){try{action.run();throw new IllegalStateException("accepted corrupt branch "+name);}catch(AssertionError expected){checks++;}}
    static void noGpu(MethodNode method){need(code(method).stream().noneMatch(VerifyNpuBusinessBytecode::gpu),"forbidden GPU/diagnostic call in "+method.name);}
    static int call(MethodNode m,String suffix){List<AbstractInsnNode> ns=code(m);for(int i=0;i<ns.size();i++)if(ns.get(i) instanceof MethodInsnNode){MethodInsnNode n=(MethodInsnNode)ns.get(i);if((n.owner+"."+n.name).endsWith(suffix))return i;}throw new AssertionError("missing call "+suffix);}
    static int literal(MethodNode m,String value){List<AbstractInsnNode> ns=code(m);for(int i=0;i<ns.size();i++)if(ns.get(i) instanceof LdcInsnNode&&value.equals(((LdcInsnNode)ns.get(i)).cst))return i;throw new AssertionError("missing original proof "+value);}
    public static void main(String[] args)throws Exception{
        need(args.length==2,"parent and actual candidate JAR required");
        try(JarFile old=new JarFile(args[0]);JarFile jar=new JarFile(args[1])){
            byte[] actual=bytes(jar,A);ClassNode before=parse(bytes(old,A)),now=parse(actual);
            MethodNode open=method(now,"openHcsn",null),forward=method(now,"forwardHcsn",null),close=method(now,"endTask","(Ljava/lang/String;)Lorg/trillionnium/hepta/local/LocalInference$TaskCleanup;");
            branch(open,"openNpuBusiness",true);branch(forward,"forwardNpuBusiness",true);branch(close,"endNpuBusiness",true);branch(method(now,"identity",null),"npuIdentity",false);
            for(String name:new String[]{"current","ownerBinding","beginTask","nanoDeadline","numeric","array","loadNativeHia","bindHia","bindNpuTask","configuration","modelSha256","editEpoch"})
                need(normalized(method(before,name,null)).equals(normalized(method(now,name,null))),"original current/GPU/HIA helper changed "+name);
            for(String name:new String[]{"openNpuBusiness","forwardNpuBusiness","endNpuBusiness","npuIdentity","businessIdentity","bindBusinessTask","requireNpuNotes","bindNpuNotesRequest","npuBusinessForwardReference"})noGpu(method(now,name,null));
            int dedicated=0;String[] families={"local/HcsnNpuBusinessSession","local/HcsnQnnRetireDrainBusinessEngine","local/HcsnNpuBusinessConfig","local/HcsnNpuBusinessStateLedger","hcsn/hia/HiaCheckedRetireDrainNpuBusinessProvider"};
            for(String family:families){ClassNode c=parse(bytes(jar,"org/trillionnium/hepta/"+family));for(MethodNode m:c.methods){noGpu(m);dedicated++;}}
            noGpu(method(parse(bytes(jar,"org/trillionnium/hepta/local/LocalModelEngine")),"requireHcsnModel",null));
            ClassNode art=parse(bytes(jar,"org/trillionnium/hepta/local/HcsnQnnAppArtifacts"));noGpu(method(art,"prepareBusiness",null));
            int retained=0;Enumeration<JarEntry> entries=old.entries();while(entries.hasMoreElements()){
                JarEntry entry=entries.nextElement();String n=entry.getName();
                if((n.startsWith("org/trillionnium/hepta/hcsn/")||n.startsWith("org/trillionnium/hepta/local/Hcsn"))
                        &&!n.startsWith(A)&&!n.startsWith("org/trillionnium/hepta/local/HcsnQnnAppArtifacts")){
                    need(Arrays.equals(old.getInputStream(entry).readAllBytes(),jar.getInputStream(jar.getJarEntry(n)).readAllBytes()),"old GPU/strict/shadow class changed "+n);retained++;
                }
            }need(retained>0,"retained provider inventory absent");
            for(String name:new String[]{GPU,"org/trillionnium/hepta/local/HcsnQnnAppProvider","org/trillionnium/hepta/local/HcsnQnnRetireDrainAppProvider",
                    "org/trillionnium/hepta/local/HcsnQnnAppDiagnostic","org/trillionnium/hepta/local/HcsnQnnRetireDrainAppDiagnostic","org/trillionnium/hepta/local/HcsnQnnDiagnosticSelection"})
                need(Arrays.equals(bytes(old,name),bytes(jar,name)),"exact original GPU/strict/shadow producer absent or changed");
            ClassNode oldArtifacts=parse(bytes(old,"org/trillionnium/hepta/local/HcsnQnnAppArtifacts"));
            for(MethodNode m:oldArtifacts.methods)need(normalized(m).equals(normalized(method(art,m.name,m.desc))),"old diagnostic artifact preparation changed "+m.name);
            String notes="org/trillionnium/hepta/local/GeneralAppHcsnNoteProposal$Request";
            ClassNode rn=parse(bytes(jar,notes)),ro=parse(bytes(old,notes));
            for(String name:new String[]{"requireScope","beforeStep","afterDispatch","features"})need(normalized(method(ro,name,null)).equals(normalized(method(rn,name,null))),"original typed scope/effect guard changed "+name);
            MethodNode effect=method(rn,"afterCapture",null),terminal=method(rn,"onTerminal",null);
            need(literal(effect,"EFFECT_READBACK_NOT_VERIFIED_NO_STATE_ADVANCE")<call(effect,"HcsnNpuBusinessStateLedger.typedEffect"),"effect proof must precede NPU commit helper");
            need(literal(terminal,"ORIGINAL_TERMINAL_AFTER_HCSN_FINISH")<call(terminal,"HcsnNpuBusinessStateLedger.terminalGoal"),"complete workflow gate must precede terminal commit");
            for(MethodNode m:rn.methods)if(m.name.startsWith("lambda$afterCapture$")||m.name.startsWith("lambda$onTerminal$")){
                long assignments=code(m).stream().filter(n->n instanceof FieldInsnNode&&n.getOpcode()==PUTFIELD&&((FieldInsnNode)n).owner.equals(notes)&&((FieldInsnNode)n).name.equals("state")).count();
                need(assignments==1&&code(m).stream().filter(n->n instanceof MethodInsnNode).allMatch(n->((MethodInsnNode)n).name.equals("clone")),"commit lambda contains only original state clone assignment");
            }
            MethodNode inverted=method(parse(actual),"forwardHcsn",null);List<AbstractInsnNode> ins=code(inverted);
            for(int i=1;i<ins.size();i++)if(ins.get(i) instanceof JumpInsnNode&&predicate(ins.get(i-1))){JumpInsnNode j=(JumpInsnNode)ins.get(i);j.setOpcode(j.getOpcode()==IFEQ?IFNE:IFEQ);break;}
            rejected(()->branch(inverted,"forwardNpuBusiness",true),"inverted configuration branch");
            MethodNode fallthrough=method(parse(actual),"openHcsn",null);AbstractInsnNode following=code(fallthrough).get(call(fallthrough,"HcsnLocalInferenceAdapter.openNpuBusiness")+1);
            need(following.getOpcode()==RETURN,"NPU open immediately returns without GPU fallback");fallthrough.instructions.set(following,new InsnNode(NOP));
            rejected(()->branch(fallthrough,"openNpuBusiness",true),"removed NPU early return");
            MethodNode foreign=method(parse(actual),"forwardNpuBusiness",null);foreign.instructions.insert(new TypeInsnNode(NEW,GPU));
            rejected(()->noGpu(foreign),"GPU construction inside business helper");
            MethodNode gate=method(parse(actual),"current",null);gate.instructions.insert(new InsnNode(NOP));
            rejected(()->need(normalized(method(before,"current",null)).equals(normalized(gate)),"current guard changed"),"guard preservation mutation");
            System.out.println("{\"passed\":true,\"checks\":"+checks+",\"dedicated_business_methods_checked\":"+dedicated
                    +",\"retained_gpu_strict_shadow_classes\":"+retained+",\"negative_controls\":4,\"actual_adapter_cfg_with_exception_edges\":true,\"phone_operations\":0,\"native_operations\":0,\"new_hardware_evidence_claimed\":false}");
        }
    }
}
