import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Two original MainActivity methods; only display strings and checkbox text. */
public final class PatchHcsnBackendPresentation implements Opcodes {
    static final String MAIN="org/trillionnium/hepta/local/MainActivity";
    static final String CONFIG="org/trillionnium/hepta/local/LocalRuntimeConfig";
    static final String ENGINE="org/trillionnium/hepta/local/LocalModelEngine";
    static final String HELPER="org/trillionnium/hepta/local/HcsnBackendPresentation";
    static final String GPU_TASK="HCSN · 本机 GPU 操作所选后台应用";
    static final String GPU_DEVICE="Adreno GPU · 离屏 GLES";
    static final String GPU_READY="内置 HCSN 权重已核验 · 任务启动时核验 GPU";
    static final String GPU_SUFFIX="\n内置 HCSN 权重编辑 1 · 仅本机 GPU · 无旧 LLM 回退。";
    static int checks;
    static void need(boolean condition,String message){checks++;if(!condition)throw new AssertionError(message);}
    static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",v&255));return s.toString();}
    static AbstractInsnNode next(AbstractInsnNode n){n=n.getNext();while(n!=null&&n.getOpcode()<0)n=n.getNext();return n;}
    static AbstractInsnNode prev(AbstractInsnNode n){n=n.getPrevious();while(n!=null&&n.getOpcode()<0)n=n.getPrevious();return n;}
    static MethodNode method(ClassNode c,String n,String d){return VerifyNpuBusinessBytecode.method(c,n,d);}
    static LdcInsnNode literal(MethodNode m,String text){List<LdcInsnNode> all=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(n instanceof LdcInsnNode&&text.equals(((LdcInsnNode)n).cst))all.add((LdcInsnNode)n);need(all.size()==1,"one exact original literal: "+text);return all.get(0);}
    static boolean call(AbstractInsnNode n,String owner,String name,String desc){if(!(n instanceof MethodInsnNode))return false;MethodInsnNode x=(MethodInsnNode)n;return x.owner.equals(owner)&&x.name.equals(name)&&x.desc.equals(desc);}
    static int configurationSlot(MethodNode m){
        List<MethodInsnNode> getters=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(call(n,ENGINE,"configuration","()L"+CONFIG+";"))getters.add((MethodInsnNode)n);
        need(getters.size()==1,"one original refresh configuration snapshot");
        AbstractInsnNode local=next(getters.get(0)),load=next(local),retained=next(load);
        need(local instanceof VarInsnNode&&local.getOpcode()==ASTORE,"original configuration local");
        need(load instanceof VarInsnNode&&load.getOpcode()==ALOAD&&((VarInsnNode)load).var==((VarInsnNode)local).var,"original snapshot copy");
        need(retained instanceof VarInsnNode&&retained.getOpcode()==ASTORE,"original readiness snapshot local");
        return ((VarInsnNode)retained).var;
    }
    static MethodInsnNode settingsText(MethodNode m){
        List<FieldInsnNode> fields=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;if(f.getOpcode()==GETFIELD&&f.owner.equals(MAIN)&&f.name.equals("localModelSettingsState")&&f.desc.equals("Landroid/widget/TextView;"))fields.add(f);}
        need(fields.size()==1,"one original settings text receiver");
        int count=0;for(AbstractInsnNode n=fields.get(0);n!=null;n=n.getNext()){
            if(call(n,"android/widget/TextView","setText","(Ljava/lang/CharSequence;)V"))return (MethodInsnNode)n;
            if(n.getOpcode()>=0)need(++count<80,"settings text setter bound");
        }throw new AssertionError("settings text setter absent");
    }
    static void replaceString(MethodNode m,String value,String helper,int slot){
        LdcInsnNode n=literal(m,value);m.instructions.insertBefore(n,new VarInsnNode(ALOAD,slot));m.instructions.set(n,new MethodInsnNode(INVOKESTATIC,HELPER,helper,"(L"+CONFIG+";)Ljava/lang/String;",false));
    }
    static void patch(ClassNode c){
        MethodNode create=method(c,"onCreate","(Landroid/os/Bundle;)V"),refresh=method(c,"refresh","(Z)V");
        LdcInsnNode task=literal(create,GPU_TASK);InsnList getter=new InsnList();getter.add(new VarInsnNode(ALOAD,0));getter.add(new FieldInsnNode(GETFIELD,MAIN,"engine","L"+ENGINE+";"));create.instructions.insertBefore(task,getter);
        create.instructions.set(task,new MethodInsnNode(INVOKESTATIC,HELPER,"currentTaskLabel","(L"+ENGINE+";)Ljava/lang/String;",false));
        int slot=configurationSlot(refresh);MethodInsnNode setter=settingsText(refresh);
        replaceString(refresh,GPU_DEVICE,"device",slot);replaceString(refresh,GPU_READY,"readiness",slot);replaceString(refresh,GPU_SUFFIX,"settingsSuffix",slot);
        InsnList label=new InsnList();label.add(new VarInsnNode(ALOAD,0));label.add(new FieldInsnNode(GETFIELD,MAIN,"generalAppMode","Landroid/widget/CheckBox;"));label.add(new VarInsnNode(ALOAD,slot));label.add(new MethodInsnNode(INVOKESTATIC,HELPER,"taskLabel","(L"+CONFIG+";)Ljava/lang/String;",false));label.add(new MethodInsnNode(INVOKEVIRTUAL,"android/widget/CheckBox","setText","(Ljava/lang/CharSequence;)V",false));refresh.instructions.insert(setter,label);
        create.maxStack++;refresh.maxStack++;
    }
    static void restoreString(MethodNode m,String name,String value,int slot){
        List<MethodInsnNode> calls=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(call(n,HELPER,name,"(L"+CONFIG+";)Ljava/lang/String;"))calls.add((MethodInsnNode)n);
        need(calls.size()==1,"one declared presentation call "+name);MethodInsnNode n=calls.get(0);AbstractInsnNode load=prev(n);
        need(load instanceof VarInsnNode&&load.getOpcode()==ALOAD&&((VarInsnNode)load).var==slot,"same original configuration snapshot for "+name);
        m.instructions.remove(load);m.instructions.set(n,new LdcInsnNode(value));
    }
    static void restore(ClassNode c){
        MethodNode create=method(c,"onCreate","(Landroid/os/Bundle;)V"),refresh=method(c,"refresh","(Z)V");
        List<MethodInsnNode> calls=new ArrayList<>();for(AbstractInsnNode n:create.instructions)if(call(n,HELPER,"currentTaskLabel","(L"+ENGINE+";)Ljava/lang/String;"))calls.add((MethodInsnNode)n);
        need(calls.size()==1,"one original creation label");MethodInsnNode n=calls.get(0);AbstractInsnNode field=prev(n),load=prev(field);
        need(field instanceof FieldInsnNode&&field.getOpcode()==GETFIELD&&((FieldInsnNode)field).owner.equals(MAIN)&&((FieldInsnNode)field).name.equals("engine")&&((FieldInsnNode)field).desc.equals("L"+ENGINE+";"),"same actual engine receiver");
        need(load instanceof VarInsnNode&&load.getOpcode()==ALOAD&&((VarInsnNode)load).var==0,"same MainActivity receiver");create.instructions.remove(load);create.instructions.remove(field);create.instructions.set(n,new LdcInsnNode(GPU_TASK));
        int slot=configurationSlot(refresh);MethodInsnNode setter=settingsText(refresh);AbstractInsnNode[] added=new AbstractInsnNode[5];AbstractInsnNode at=setter;for(int i=0;i<added.length;i++){at=next(at);added[i]=at;}
        need(added[0] instanceof VarInsnNode&&added[0].getOpcode()==ALOAD&&((VarInsnNode)added[0]).var==0,"label exact Main receiver");
        need(added[1] instanceof FieldInsnNode&&added[1].getOpcode()==GETFIELD&&((FieldInsnNode)added[1]).owner.equals(MAIN)&&((FieldInsnNode)added[1]).name.equals("generalAppMode")&&((FieldInsnNode)added[1]).desc.equals("Landroid/widget/CheckBox;"),"label original checkbox");
        need(added[2] instanceof VarInsnNode&&added[2].getOpcode()==ALOAD&&((VarInsnNode)added[2]).var==slot,"label actual selected snapshot");
        need(call(added[3],HELPER,"taskLabel","(L"+CONFIG+";)Ljava/lang/String;")&&added[3].getOpcode()==INVOKESTATIC,"label pure selected-profile presentation");
        need(call(added[4],"android/widget/CheckBox","setText","(Ljava/lang/CharSequence;)V")&&added[4].getOpcode()==INVOKEVIRTUAL,"label only changes text");
        for(AbstractInsnNode x:added)refresh.instructions.remove(x);
        restoreString(refresh,"device",GPU_DEVICE,slot);restoreString(refresh,"readiness",GPU_READY,slot);restoreString(refresh,"settingsSuffix",GPU_SUFFIX,slot);create.maxStack--;refresh.maxStack--;
    }
    static void verify(byte[] original,byte[] changed){
        ClassNode old=VerifyNpuBusinessBytecode.parse(original),now=VerifyNpuBusinessBytecode.parse(changed),back=VerifyNpuBusinessBytecode.parse(changed);
        need(old.name.equals(MAIN)&&old.name.equals(now.name)&&old.access==now.access&&Objects.equals(old.superName,now.superName)&&old.interfaces.equals(now.interfaces),"unchanged MainActivity type");
        need(old.fields.size()==now.fields.size()&&old.methods.size()==now.methods.size(),"no added or deleted MainActivity members");
        for(int i=0;i<old.fields.size();i++){FieldNode a=old.fields.get(i),b=now.fields.get(i);need(a.name.equals(b.name)&&a.desc.equals(b.desc)&&a.access==b.access&&Objects.equals(a.value,b.value),"original field identity");}
        Set<String> modified=new TreeSet<>();for(MethodNode m:old.methods){MethodNode other=method(now,m.name,m.desc);need(m.access==other.access,"original method flags");if(!VerifyNpuBusinessBytecode.normalized(m).equals(VerifyNpuBusinessBytecode.normalized(other)))modified.add(m.name+m.desc);}
        need(modified.equals(new TreeSet<>(Arrays.asList("onCreate(Landroid/os/Bundle;)V","refresh(Z)V"))),"only two display methods changed");
        restore(back);for(MethodNode m:old.methods)need(VerifyNpuBusinessBytecode.normalized(m).equals(VerifyNpuBusinessBytecode.normalized(method(back,m.name,m.desc))),"exact reverse comparison including exceptions/locals/stack: "+m.name);
    }
    public static void main(String[] args)throws Exception{
        need(args.length==3,"parent class, SHA256 and output class required");byte[] parent=Files.readAllBytes(Paths.get(args[0]));need(sha(parent).equals(args[1]),"exact final020 MainActivity required");ClassNode c=VerifyNpuBusinessBytecode.parse(parent);patch(c);ClassWriter w=new ClassWriter(new ClassReader(parent),0);c.accept(w);byte[] result=w.toByteArray();verify(parent,result);Files.write(Paths.get(args[2]),result,StandardOpenOption.CREATE_NEW);
        System.out.println("{\"passed\":true,\"checks\":"+checks+",\"original_methods\":"+c.methods.size()+",\"original_fields\":"+c.fields.size()+",\"changed_methods\":2,\"before_sha256\":\""+sha(parent)+"\",\"after_sha256\":\""+sha(result)+"\",\"phone_operations\":0}");
    }
}
