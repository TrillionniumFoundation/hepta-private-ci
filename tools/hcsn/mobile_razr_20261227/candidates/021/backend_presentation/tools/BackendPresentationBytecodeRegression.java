import java.nio.file.*;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

public final class BackendPresentationBytecodeRegression implements Opcodes {
    static int checks,controls;
    static void need(boolean b,String s){checks++;if(!b)throw new AssertionError(s);}
    static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
    static void rejected(Runnable r,String why){try{r.run();throw new IllegalStateException("accepted corrupted candidate: "+why);}catch(AssertionError expected){controls++;}}
    public static void main(String[] args)throws Exception{
        need(args.length==3,"original MainActivity, actual candidate MainActivity and helper");byte[] old=Files.readAllBytes(Paths.get(args[0])),now=Files.readAllBytes(Paths.get(args[1]));
        PatchHcsnBackendPresentation.verify(old,now);
        ClassNode helper=VerifyNpuBusinessBytecode.parse(Files.readAllBytes(Paths.get(args[2])));
        need(helper.name.equals(PatchHcsnBackendPresentation.HELPER),"exact helper family");
        need(helper.fields.isEmpty(),"presentation retains no configuration state");
        Set<String> permitted=new HashSet<>(Arrays.asList("java/lang/Object.<init>()V",PatchHcsnBackendPresentation.CONFIG+".hcsnNpuBusinessConfiguration()Z",PatchHcsnBackendPresentation.CONFIG+".hcsnConfiguration()Z",PatchHcsnBackendPresentation.ENGINE+".configuration()L"+PatchHcsnBackendPresentation.CONFIG+";"));
        int getters=0;
        for(MethodNode m:helper.methods)for(AbstractInsnNode x:m.instructions){
            need(x.getOpcode()!=PUTFIELD&&x.getOpcode()!=PUTSTATIC,"presentation changes no object or static state");
            if(x instanceof MethodInsnNode){MethodInsnNode i=(MethodInsnNode)x;String key=i.owner+"."+i.name+i.desc;
                need(i.owner.equals(helper.name)||permitted.contains(key),"no model/native/config/file/UI action call: "+key);
                if(i.owner.equals(PatchHcsnBackendPresentation.ENGINE))getters++;
            }
        }
        need(getters==1,"current creation label reads one engine configuration only");
        ClassNode wrong=VerifyNpuBusinessBytecode.parse(now);wrong.fields.get(0).access^=ACC_FINAL;
        rejected(()->PatchHcsnBackendPresentation.verify(old,bytes(wrong)),"field flags");
        ClassNode wrongMethod=VerifyNpuBusinessBytecode.parse(now);MethodNode stop=wrongMethod.methods.stream().filter(m->m.name.equals("controlUiCurrent")).findFirst().orElseThrow();stop.instructions.insert(new InsnNode(NOP));
        rejected(()->PatchHcsnBackendPresentation.verify(old,bytes(wrongMethod)),"unrelated original control gate");
        ClassNode wrongSlot=VerifyNpuBusinessBytecode.parse(now);MethodNode refresh=VerifyNpuBusinessBytecode.method(wrongSlot,"refresh","(Z)V");
        for(AbstractInsnNode x:refresh.instructions)if(PatchHcsnBackendPresentation.call(x,helper.name,"device","(L"+PatchHcsnBackendPresentation.CONFIG+";)Ljava/lang/String;")){((VarInsnNode)PatchHcsnBackendPresentation.prev(x)).var++;break;}
        rejected(()->PatchHcsnBackendPresentation.verify(old,bytes(wrongSlot)),"other configuration local");
        ClassNode wrongLabel=VerifyNpuBusinessBytecode.parse(now);MethodNode refresh2=VerifyNpuBusinessBytecode.method(wrongLabel,"refresh","(Z)V");
        for(AbstractInsnNode x:refresh2.instructions)if(PatchHcsnBackendPresentation.call(x,helper.name,"taskLabel","(L"+PatchHcsnBackendPresentation.CONFIG+";)Ljava/lang/String;")){((MethodInsnNode)x).name="device";break;}
        rejected(()->PatchHcsnBackendPresentation.verify(old,bytes(wrongLabel)),"task label call changed");
        ClassNode wrongLiteral=VerifyNpuBusinessBytecode.parse(old);PatchHcsnBackendPresentation.literal(VerifyNpuBusinessBytecode.method(wrongLiteral,"onCreate","(Landroid/os/Bundle;)V"),PatchHcsnBackendPresentation.GPU_TASK).cst="foreign";
        rejected(()->PatchHcsnBackendPresentation.patch(wrongLiteral),"unreviewed original label");
        ClassNode wrongCatch=VerifyNpuBusinessBytecode.parse(now);MethodNode refresh3=VerifyNpuBusinessBytecode.method(wrongCatch,"refresh","(Z)V");need(!refresh3.tryCatchBlocks.isEmpty(),"original exception handler exists");refresh3.tryCatchBlocks.get(0).type="java/lang/Throwable";
        rejected(()->PatchHcsnBackendPresentation.verify(old,bytes(wrongCatch)),"original error handling changed");
        System.out.println("{\"passed\":true,\"checks\":"+checks+",\"negative_controls\":"+controls+",\"inverse_comparison_checks\":"+PatchHcsnBackendPresentation.checks+",\"phone_operations\":0}");
    }
}
