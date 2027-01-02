import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.stream.Collectors;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Exactly two existing MainActivity methods; original idle/current/transaction gates remain. */
public final class PatchNpuBackendPicker implements Opcodes {
    static final String MAIN="org/trillionnium/hepta/local/MainActivity",PROFILE="org/trillionnium/hepta/local/ModelProfile";
    static final String PICKER="org/trillionnium/hepta/local/HcsnNpuBackendPicker";
    static int checks;
    static void need(boolean v,String why){checks++;if(!v)throw new AssertionError(why);}
    static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",v&255));return s.toString();}
    static AbstractInsnNode next(AbstractInsnNode n){n=n.getNext();while(n!=null&&n.getOpcode()<0)n=n.getNext();return n;}
    static String key(MethodNode m){return m.name+m.desc;}
    static MethodNode callback(ClassNode c){List<MethodNode> rows=c.methods.stream().filter(m->m.name.startsWith("lambda$chooseLocalModelFromOwnerButton$")).collect(Collectors.toList());need(rows.size()==1,"one original settings callback");return rows.get(0);}
    static int indexLocal(MethodNode m){Type[] args=Type.getArgumentTypes(m.desc);need(args.length>=2&&args[args.length-1].equals(Type.INT_TYPE)&&args[args.length-2].getDescriptor().equals("Landroid/content/DialogInterface;"),"original callback descriptor");int index=(m.access&ACC_STATIC)==0?1:0;for(int i=0;i<args.length-1;i++)index+=args[i].getSize();return index;}
    static void patch(ClassNode c){
        MethodNode entry=VerifyNpuBusinessBytecode.method(c,"chooseLocalModelFromOwnerButton","()V"),call=callback(c);
        List<MethodInsnNode> buttons=new ArrayList<>();for(AbstractInsnNode n:entry.instructions)if(n instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)n;if(m.owner.equals("android/app/AlertDialog$Builder")&&m.name.equals("setPositiveButton"))buttons.add(m);}
        need(buttons.size()==1&&buttons.get(0).desc.equals("(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;"),"one exact existing positive button");
        entry.instructions.set(buttons.get(0),new MethodInsnNode(INVOKESTATIC,PICKER,"addChoices","(Landroid/app/AlertDialog$Builder;Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;",false));
        List<FieldInsnNode> ids=new ArrayList<>();int profileFields=0;List<LdcInsnNode> compute=new ArrayList<>();int starts=0;
        for(AbstractInsnNode n:call.instructions){
            if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;if(f.getOpcode()==GETSTATIC&&f.owner.equals(PROFILE)&&f.name.equals("HCSN_RAZR_EDIT1")){
                profileFields++;AbstractInsnNode following=next(f);if(following instanceof FieldInsnNode&&following.getOpcode()==GETFIELD&&((FieldInsnNode)following).owner.equals(PROFILE)&&((FieldInsnNode)following).name.equals("id"))ids.add(f);}}
            if(n instanceof LdcInsnNode&&"gpu".equals(((LdcInsnNode)n).cst))compute.add((LdcInsnNode)n);
            if(n instanceof MethodInsnNode&&((MethodInsnNode)n).name.equals("start")&&((MethodInsnNode)n).desc.equals("(Ljava/lang/String;Ljava/lang/String;Z)V"))starts++;
        }
        need(profileFields==2&&ids.size()==1&&compute.size()==1&&starts==1,"exact original file-check and settings transaction shape");int which=indexLocal(call);
        FieldInsnNode id=ids.get(0);call.instructions.insertBefore(id,new VarInsnNode(ILOAD,which));call.instructions.set(id,new MethodInsnNode(INVOKESTATIC,PICKER,"profile","(I)L"+PROFILE+";",false));
        LdcInsnNode value=compute.get(0);call.instructions.insertBefore(value,new VarInsnNode(ILOAD,which));call.instructions.set(value,new MethodInsnNode(INVOKESTATIC,PICKER,"compute","(I)Ljava/lang/String;",false));
    }
    static AbstractInsnNode previous(AbstractInsnNode n){n=n.getPrevious();while(n!=null&&n.getOpcode()<0)n=n.getPrevious();return n;}
    static void restoreForProof(ClassNode c){
        MethodNode entry=VerifyNpuBusinessBytecode.method(c,"chooseLocalModelFromOwnerButton","()V"),call=callback(c);int choices=0,profiles=0,computes=0;
        for(AbstractInsnNode n:entry.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)n;
            if(m.owner.equals(PICKER)&&m.name.equals("addChoices")){need(m.getOpcode()==INVOKESTATIC&&m.desc.equals("(Landroid/app/AlertDialog$Builder;Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;"),"exact UI bridge descriptor");
                entry.instructions.set(m,new MethodInsnNode(INVOKEVIRTUAL,"android/app/AlertDialog$Builder","setPositiveButton","(Ljava/lang/CharSequence;Landroid/content/DialogInterface$OnClickListener;)Landroid/app/AlertDialog$Builder;",false));choices++;}}
        for(AbstractInsnNode n:call.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)n;
            if(m.owner.equals(PICKER)){
                AbstractInsnNode index=previous(m);need(index instanceof VarInsnNode&&index.getOpcode()==ILOAD&&((VarInsnNode)index).var==indexLocal(call),"actual original selection index required");
                call.instructions.remove(index);
                if(m.name.equals("profile")){need(m.desc.equals("(I)L"+PROFILE+";"),"profile descriptor");call.instructions.set(m,new FieldInsnNode(GETSTATIC,PROFILE,"HCSN_RAZR_EDIT1","L"+PROFILE+";"));profiles++;}
                else if(m.name.equals("compute")){need(m.desc.equals("(I)Ljava/lang/String;"),"compute descriptor");call.instructions.set(m,new LdcInsnNode("gpu"));computes++;}
                else throw new AssertionError("unexpected callback bridge");
            }
        }
        need(choices==1&&profiles==1&&computes==1,"exact three invocation replacements");
    }
    static void verify(byte[] original,byte[] result){
        ClassNode before=VerifyNpuBusinessBytecode.parse(original),after=VerifyNpuBusinessBytecode.parse(result),restored=VerifyNpuBusinessBytecode.parse(result);
        need(before.name.equals(MAIN)&&after.name.equals(MAIN)&&before.access==after.access&&Objects.equals(before.superName,after.superName)&&before.interfaces.equals(after.interfaces),"original MainActivity class identity");
        need(before.fields.size()==after.fields.size()&&before.methods.size()==after.methods.size(),"no added or deleted original members");
        for(int i=0;i<before.fields.size();i++){FieldNode a=before.fields.get(i),b=after.fields.get(i);need(a.name.equals(b.name)&&a.desc.equals(b.desc)&&a.access==b.access&&Objects.equals(a.value,b.value),"original field preserved");}
        Set<String> changed=new TreeSet<>();
        for(MethodNode m:before.methods){MethodNode n=VerifyNpuBusinessBytecode.method(after,m.name,m.desc);need(m.access==n.access,"original method access preserved");if(!VerifyNpuBusinessBytecode.normalized(m).equals(VerifyNpuBusinessBytecode.normalized(n)))changed.add(key(m));}
        need(changed.equals(new TreeSet<>(Arrays.asList("chooseLocalModelFromOwnerButton()V",key(callback(before))))),"only picker and its original transaction callback changed");
        restoreForProof(restored);
        for(MethodNode m:before.methods)need(VerifyNpuBusinessBytecode.normalized(m).equals(VerifyNpuBusinessBytecode.normalized(VerifyNpuBusinessBytecode.method(restored,m.name,m.desc))),"all original instructions/try-finally/stack/locals restored except three declared substitutions "+m.name);
    }
    public static void main(String[] args)throws Exception{
        need(args.length==3,"before class, original SHA and new class required");byte[] original=Files.readAllBytes(Paths.get(args[0]));need(sha(original).equals(args[1]),"exact MainActivity preimage required");
        ClassNode c=VerifyNpuBusinessBytecode.parse(original);patch(c);ClassWriter writer=new ClassWriter(new ClassReader(original),0);c.accept(writer);byte[] result=writer.toByteArray();verify(original,result);
        Files.write(Paths.get(args[2]),result,StandardOpenOption.CREATE_NEW);
        System.out.println("{\"passed\":true,\"checks\":"+checks+",\"changed_methods\":2,\"original_methods\":"+c.methods.size()+",\"original_fields\":"+c.fields.size()
                +",\"before_sha256\":\""+sha(original)+"\",\"after_sha256\":\""+sha(result)+"\",\"original_idle_current_and_rollback_paths_preserved\":true,\"phone_operations\":0}");
    }
}
