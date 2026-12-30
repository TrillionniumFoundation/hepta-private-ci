import java.nio.file.*;
import java.security.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Build-only insertion into pinned016; all original admission checks remain. */
public final class PatchEarlyLaunchCookie {
    static final String P="org/trillionnium/hepta/background/";
    static final String O=P+"ProfileOwnedTask",B=P+"EarlyLaunchCookieBridge";
    static final String T="L"+P+"BackgroundOwnedSingleTask$Task;";
    static final String F="L"+O+"$Platform;";
    static final String SNAP="L"+P+"ProfileTaskPolicy$Snapshot;";
    static final String PROOF="L"+P+"ProfilePermissionTransient$Proof;";
    static final String REQUIRED="("+T+SNAP+T+PROOF+")V";
    static final String SAMPLE="(ZL"+P+"ProfilePermissionTransient$ReadChanged;)"+T;
    static final String ORIGINAL="7d093fe3ae277df4b984b19977c1ac9ba9b071482ef417d58aed906934913202";
    static void need(boolean value,String message){if(!value)throw new IllegalStateException(message);}
    static String sha(byte[] bytes)throws Exception{
        StringBuilder b=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(bytes))b.append(String.format("%02x",v&255));return b.toString();
    }
    static void field(InsnList x,String name,String desc){
        x.add(new VarInsnNode(Opcodes.ALOAD,0));x.add(new FieldInsnNode(Opcodes.GETFIELD,O,name,desc));
    }
    static InsnList capture(){
        InsnList x=new InsnList();field(x,"platform",F);field(x,"dispatchMarked","Z");
        field(x,"startAccepted","Z");field(x,"retiring","Z");
        x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,"capture","("+F+"ZZZ)V",false));return x;
    }
    static InsnList proofArguments(){
        InsnList x=new InsnList();field(x,"platform",F);x.add(new VarInsnNode(Opcodes.ALOAD,1));
        field(x,"root",T);field(x,"launchCookie","Ljava/lang/Object;");return x;
    }
    static AbstractInsnNode previousOpcode(AbstractInsnNode n){
        n=n.getPrevious();while(n!=null&&n.getOpcode()<0)n=n.getPrevious();return n;
    }
    public static void main(String[] args)throws Exception{
        need(args.length==2,"input output");byte[] input=Files.readAllBytes(Paths.get(args[0]));
        need(ORIGINAL.equals(sha(input)),"original class SHA");
        ClassReader reader=new ClassReader(input);ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        final int[] edits={0,0,0,0};
        reader.accept(new ClassVisitor(Opcodes.ASM8,writer){
            @Override public MethodVisitor visitMethod(int access,String name,String desc,String signature,String[] exceptions){
                MethodVisitor target=super.visitMethod(access,name,desc,signature,exceptions);
                boolean accepted=name.equals("accepted")&&desc.equals("(I)V");
                boolean sample=name.equals("observeTreeSample")&&desc.equals(SAMPLE);
                boolean leaf=name.equals("requireLeaf")&&desc.equals(REQUIRED);
                if(!accepted&&!sample&&!leaf)return target;
                return new MethodNode(Opcodes.ASM8,access,name,desc,signature,exceptions){
                    @Override public void visitEnd(){
                        super.visitEnd();
                        for(AbstractInsnNode n:instructions.toArray())
                            if(n instanceof MethodInsnNode)need(!((MethodInsnNode)n).owner.equals(B),"already patched");
                        if(accepted){
                            need((access&Opcodes.ACC_SYNCHRONIZED)!=0,"accepted must retain owner monitor");
                            int returns=0;for(AbstractInsnNode n:instructions.toArray())if(n.getOpcode()==Opcodes.RETURN){
                                instructions.insertBefore(n,capture());returns++;edits[0]++;
                            }need(returns==1,"one accepted return");
                        }
                        if(sample){
                            need((access&Opcodes.ACC_PRIVATE)!=0,"sample private");
                            instructions.insert(capture());edits[1]++;
                        }
                        if(leaf){
                            int marker=0,annotation=0;
                            for(AbstractInsnNode n:instructions.toArray()){
                                if(n instanceof LdcInsnNode&&"first_claim_launch_cookie".equals(((LdcInsnNode)n).cst)){
                                    marker++;AbstractInsnNode q=n.getNext();
                                    while(q!=null&&!(q instanceof MethodInsnNode))q=q.getNext();
                                    need(q instanceof MethodInsnNode,"cookie boxing");
                                    MethodInsnNode call=(MethodInsnNode)q;
                                    need(call.owner.equals("java/lang/Boolean")&&call.name.equals("valueOf")
                                            &&call.desc.equals("(Z)Ljava/lang/Boolean;"),"original boolean predicate");
                                    InsnList x=proofArguments();x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,
                                            "firstClaim","(Z"+F+T+T+"Ljava/lang/Object;)Z",false));
                                    instructions.insertBefore(q,x);edits[2]++;
                                }
                                if(n instanceof FieldInsnNode&&n.getOpcode()==Opcodes.PUTFIELD
                                        &&((FieldInsnNode)n).owner.equals(O)&&((FieldInsnNode)n).name.equals("lastLeafValidation")){
                                    AbstractInsnNode q=previousOpcode(n);
                                    need(q instanceof MethodInsnNode,"diagnostic wrap");
                                    MethodInsnNode call=(MethodInsnNode)q;
                                    need(call.owner.equals("java/util/Collections")&&call.name.equals("unmodifiableMap"),
                                            "original immutable diagnostic");
                                    InsnList x=proofArguments();x.add(new MethodInsnNode(Opcodes.INVOKESTATIC,B,"annotate",
                                            "(Ljava/util/Map;"+F+T+T+"Ljava/lang/Object;)Ljava/util/Map;",false));
                                    instructions.insertBefore(q,x);annotation++;edits[3]++;
                                }
                            }
                            need(marker==1&&annotation==1,"exact cookie predicate and diagnostic");
                        }
                        accept(target);
                    }
                };
            }
        },0);
        for(int count:edits)need(count==1,"exact four hook sites");
        byte[] output=writer.toByteArray();Files.write(Paths.get(args[1]),output,StandardOpenOption.CREATE_NEW);
        System.out.println("{\"passed\":true,\"hooks\":4,\"input_sha256\":\""+sha(input)+"\",\"output_sha256\":\""+sha(output)+"\"}");
    }
}
