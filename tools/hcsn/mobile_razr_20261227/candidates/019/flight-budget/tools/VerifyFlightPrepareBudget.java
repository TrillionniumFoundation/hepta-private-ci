import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Reverses only declared operand hooks and proves the entire Resource was retained. */
public final class VerifyFlightPrepareBudget {
    static int checks;
    static void need(boolean b,String s){if(!b)throw new AssertionError(s);checks++;}
    static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
    static String instruction(AbstractInsnNode x){
        if(x instanceof VarInsnNode)return x.getOpcode()+"/"+((VarInsnNode)x).var;
        if(x instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)x;return x.getOpcode()+"/"+f.owner+"/"+f.name+"/"+f.desc;}
        if(x instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)x;return x.getOpcode()+"/"+m.owner+"/"+m.name+"/"+m.desc+"/"+m.itf;}
        throw new AssertionError("unexpected hook node");
    }
    static void unhook(MethodNode m,int which,long oldValue){
        InsnList expected=PatchFlightPrepareBudget.hook(which);
        String last=instruction(expected.getLast());MethodInsnNode site=null;
        for(AbstractInsnNode x:m.instructions)if(x instanceof MethodInsnNode&&instruction(x).equals(last)){need(site==null,"one hook "+which);site=(MethodInsnNode)x;}
        need(site!=null,"required hook "+which);
        List<AbstractInsnNode> actual=new ArrayList<>();AbstractInsnNode q=site;
        for(int i=0;i<expected.size();i++){need(q!=null,"complete hook "+which);actual.add(q);q=q.getPrevious();}
        Collections.reverse(actual);int i=0;
        for(AbstractInsnNode e:expected)need(instruction(e).equals(instruction(actual.get(i++))),"exact owned target/clock/binding operand "+which);
        m.instructions.insertBefore(actual.get(0),new LdcInsnNode(oldValue));
        for(AbstractInsnNode x:actual)m.instructions.remove(x);
    }
    static ClassNode normalized(ClassNode parent,byte[] candidate){
        ClassNode c=PatchFlightPrepareBudget.parse(candidate);
        unhook(PatchFlightPrepareBudget.method(c,"start",PatchFlightPrepareBudget.START),0,9500L);
        MethodNode rpc=PatchFlightPrepareBudget.method(c,"permissionRpc",PatchFlightPrepareBudget.RPC);
        unhook(rpc,1,9500L);unhook(rpc,2,10000L);
        need(c.methods.size()==parent.methods.size()&&c.fields.size()==parent.fields.size(),"no Resource ABI member addition/deletion");
        for(MethodNode m:parent.methods){MethodNode n=PatchFlightPrepareBudget.method(c,m.name,m.desc);n.maxStack=m.maxStack;}
        need(Arrays.equals(bytes(parent),bytes(c)),"entire original Resource bytecode/fields/ABI/try-finally retained after three operand reversals");
        return c;
    }
    static void negativeControls(ClassNode parent,byte[] candidate){
        for(int mode=0;mode<5;mode++){
            ClassNode c=PatchFlightPrepareBudget.parse(candidate);
            MethodNode rpc=PatchFlightPrepareBudget.method(c,"permissionRpc",PatchFlightPrepareBudget.RPC);
            boolean changed=false;
            if(mode==0||mode==1||mode==2){
                String target=mode==0?"prepareCapMillis":mode==1?"isCancelled":"requireWindowReadReturn";
                for(AbstractInsnNode x:rpc.instructions)if(x instanceof MethodInsnNode&&((MethodInsnNode)x).name.equals(target)){rpc.instructions.remove(x);changed=true;break;}
            }else if(mode==3){PatchFlightPrepareBudget.constant(rpc,7000L).cst=Long.valueOf(12000L);changed=true;}
            else{for(AbstractInsnNode x:rpc.instructions)if(x instanceof FieldInsnNode&&((FieldInsnNode)x).name.equals("expires")){((FieldInsnNode)x).name="notTheLease";changed=true;break;}}
            need(changed,"mutation inserted "+mode);
            int before=checks;boolean refused=false;try{normalized(parent,bytes(c));}catch(AssertionError|IllegalStateException expected){refused=true;}finally{checks=before;}
            need(refused,"missing cap/cancel/return deadline or changed follow-up/lease rejected "+mode);
        }
    }
    public static void main(String[] a)throws Exception{
        byte[] p,n;try(ZipFile x=new ZipFile(a[0]);ZipFile y=new ZipFile(a[1])){
            p=x.getInputStream(x.getEntry(PatchFlightPrepareBudget.R+".class")).readAllBytes();
            n=y.getInputStream(y.getEntry(PatchFlightPrepareBudget.R+".class")).readAllBytes();
        }
        ClassNode parent=PatchFlightPrepareBudget.parse(p);normalized(parent,n);negativeControls(parent,n);
        int nonprivate=0,synthetic=0;for(MethodNode m:parent.methods){if((m.access&Opcodes.ACC_PRIVATE)==0)nonprivate++;if((m.access&Opcodes.ACC_SYNTHETIC)!=0)synthetic++;}
        System.out.println("{\"pass\":true,\"check_count\":"+checks+",\"resource_methods_preserved\":"+parent.methods.size()+",\"resource_fields_preserved\":"+parent.fields.size()+",\"nonprivate_methods_preserved\":"+nonprivate+",\"synthetic_methods_preserved\":"+synthetic+",\"mutation_controls\":5,\"changed_budget_operands\":3,\"phone_calls\":0}");
    }
}
