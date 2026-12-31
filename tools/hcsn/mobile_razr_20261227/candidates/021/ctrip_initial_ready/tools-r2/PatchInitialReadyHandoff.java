import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Exact 020 -> isolated 021 first-ready scheduling transform. */
public final class PatchInitialReadyHandoff {
    static final String BASE="org/trillionnium/hepta/";
    static final String R=BASE+"local/GeneralAppResource", P=BASE+"local/GeneralAppPermissionPreparation";
    static final String W=BASE+"local/ProfilePermissionUiSession$Work", B=BASE+"background/BackgroundDisplayBroker";
    static final String A=BASE+"local/GeneralAppInitialReadyHandoff", C=BASE+"background/GeneralAppReadyConfirmation";
    static final String REQ=BASE+"background/BrokerProtocol$Request", CONF=BASE+"background/BrokerProtocol$Config";
    static final String RPC=BASE+"local/BackgroundSession$RootRpcReply";
    static final String J="org/json/JSONObject";
    static final String PARENT="e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731";
    static void need(boolean c,String s){if(!c)throw new IllegalStateException(s);}
    static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",v&255));return s.toString();}
    static MethodNode method(ClassNode c,String name,String desc){
        MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(found==null,"ambiguous method "+name);found=m;}
        need(found!=null,"missing method "+name);return found;
    }
    static FieldNode field(ClassNode c,String name){for(FieldNode f:c.fields)if(f.name.equals(name))return f;throw new IllegalStateException("missing field "+name);}
    static AbstractInsnNode realPrevious(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
    static AbstractInsnNode realNext(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
    static void addField(ClassNode c,int flags,String name,String desc){
        for(FieldNode f:c.fields)need(!f.name.equals(name),"field already exists "+name);c.fields.add(new FieldNode(flags,name,desc,null,null));
    }
    static void addMethod(ClassNode c,MethodNode m){for(MethodNode old:c.methods)need(!old.name.equals(m.name),"method already exists "+m.name);c.methods.add(m);}
    static void loadField(InsnList q,ClassNode c,String name){FieldNode f=field(c,name);q.add(new VarInsnNode(Opcodes.ALOAD,0));q.add(new FieldInsnNode(Opcodes.GETFIELD,c.name,name,f.desc));}
    static void throwFailure(InsnList q,String message){
        q.add(new TypeInsnNode(Opcodes.NEW,"java/lang/IllegalStateException"));q.add(new InsnNode(Opcodes.DUP));
        q.add(new LdcInsnNode(message));q.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,"java/lang/IllegalStateException","<init>","(Ljava/lang/String;)V",false));q.add(new InsnNode(Opcodes.ATHROW));
    }
    static void preparation(ClassNode c){
        addField(c,Opcodes.ACC_VOLATILE,"initialReadyHandoff","L"+A+";");
        MethodNode m=new MethodNode(0,"requireInitialReadyWorker","(Ljava/lang/Object;)V",null,null);InsnList q=m.instructions;
        q.add(new VarInsnNode(Opcodes.ALOAD,0));q.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,P,"requireWorker","()V",false));
        LabelNode bad=new LabelNode();loadField(q,c,"workerAdmitted");q.add(new JumpInsnNode(Opcodes.IFEQ,bad));
        loadField(q,c,"workerDrained");q.add(new JumpInsnNode(Opcodes.IFNE,bad));
        loadField(q,c,"retired");q.add(new JumpInsnNode(Opcodes.IFNE,bad));
        loadField(q,c,"worker");q.add(new VarInsnNode(Opcodes.ALOAD,1));q.add(new JumpInsnNode(Opcodes.IF_ACMPNE,bad));
        q.add(new VarInsnNode(Opcodes.ALOAD,1));q.add(new JumpInsnNode(Opcodes.IFNULL,bad));
        q.add(new InsnNode(Opcodes.RETURN));q.add(bad);throwFailure(q,"GENERAL_INITIAL_READY_CAPTURED_WORKER_REQUIRED");
        m.maxLocals=2;addMethod(c,m);
        MethodNode result=method(c,"writeResult","(Ljava/lang/String;)V");
        InsnList hook=new InsnList();hook.add(new VarInsnNode(Opcodes.ALOAD,0));
        hook.add(new MethodInsnNode(Opcodes.INVOKESTATIC,A,"recordQuietly","(L"+P+";)V",false));
        result.instructions.insert(hook);
    }
    static void resource(ClassNode c){
        MethodNode m=method(c,"permissionRpc","(L"+P+";Ljava/lang/String;IIL"+BASE+"local/HeptaAccessibilityService$Cancellation;J)L"+J+";");
        MethodInsnNode require=null,accept=null;AbstractInsnNode ret=null;int requires=0,accepts=0,returns=0;
        for(AbstractInsnNode n:m.instructions.toArray()){
            if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;
                if(x.owner.equals(P)&&x.name.equals("requireWorker")&&x.desc.equals("()V")){require=x;requires++;}
                if(x.owner.equals(R)&&x.name.equals("acceptResponse")){accept=x;accepts++;}
            }if(n.getOpcode()==Opcodes.ARETURN){ret=n;returns++;}
        }
        need(requires==1&&accepts==1&&returns==1,"permissionRpc original hooks");
        AbstractInsnNode bool=realPrevious(accept),rq=realPrevious(bool),actual=realPrevious(rq),self=realPrevious(actual);
        need(bool.getOpcode()==Opcodes.ICONST_0&&rq instanceof VarInsnNode&&actual instanceof VarInsnNode
                &&self instanceof VarInsnNode&&((VarInsnNode)self).var==0,"acceptResponse argument shape");
        int reqIndex=((VarInsnNode)rq).var,actualIndex=((VarInsnNode)actual).var;
        InsnList before=new InsnList();before.add(new VarInsnNode(Opcodes.ALOAD,1));before.add(new VarInsnNode(Opcodes.ALOAD,2));
        before.add(new MethodInsnNode(Opcodes.INVOKESTATIC,A,"beforeRequest","(L"+P+";Ljava/lang/String;)V",false));m.instructions.insert(require,before);
        int tmp=m.maxLocals++;InsnList after=new InsnList();after.add(new VarInsnNode(Opcodes.ASTORE,tmp));
        after.add(new VarInsnNode(Opcodes.ALOAD,0));after.add(new VarInsnNode(Opcodes.ALOAD,1));after.add(new VarInsnNode(Opcodes.ALOAD,2));
        after.add(new VarInsnNode(Opcodes.ALOAD,actualIndex));after.add(new VarInsnNode(Opcodes.ALOAD,reqIndex));after.add(new VarInsnNode(Opcodes.ALOAD,tmp));
        after.add(new MethodInsnNode(Opcodes.INVOKESTATIC,A,"returned","(L"+R+";L"+P+";Ljava/lang/String;L"+RPC+";L"+J+";L"+J+";)V",false));
        after.add(new VarInsnNode(Opcodes.ALOAD,tmp));m.instructions.insertBefore(ret,after);
    }
    static MethodNode workReader(ClassNode c,String name,String helper,String fallback){
        MethodNode m=new MethodNode(Opcodes.ACC_PRIVATE,name,"()Ljava/lang/String;",null,new String[]{"java/lang/Exception"});
        InsnList q=m.instructions;loadField(q,c,"general");q.add(new VarInsnNode(Opcodes.ALOAD,0));loadField(q,c,"deadline");
        q.add(new MethodInsnNode(Opcodes.INVOKESTATIC,A,helper,"(L"+P+";Ljava/lang/Object;J)Ljava/lang/String;",false));
        q.add(new InsnNode(Opcodes.DUP));LabelNode present=new LabelNode();q.add(new JumpInsnNode(Opcodes.IFNONNULL,present));q.add(new InsnNode(Opcodes.POP));
        q.add(new VarInsnNode(Opcodes.ALOAD,0));q.add(new MethodInsnNode(fallback.equals("state")?Opcodes.INVOKESPECIAL:Opcodes.INVOKEVIRTUAL,W,fallback,"()Ljava/lang/String;",false));
        q.add(present);q.add(new InsnNode(Opcodes.ARETURN));m.maxLocals=1;return m;
    }
    static void work(ClassNode c){
        MethodNode run=method(c,"run","()V");List<MethodInsnNode> ready=new ArrayList<>();
        for(AbstractInsnNode n:run.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;if(x.owner.equals(W)&&x.name.equals("readyOrPermission"))ready.add(x);}
        need(ready.size()==2,"original Work.run readiness calls");MethodInsnNode first=ready.get(0);
        first.name="initialReadyOrPermission";first.setOpcode(Opcodes.INVOKESPECIAL);
        MethodNode confirm=method(c,"confirmReady","()Ljava/lang/String;");int count=0;
        for(AbstractInsnNode n:confirm.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;if(x.owner.equals(W)&&x.name.equals("state")){x.name="initialConfirmationState";count++;}}
        need(count==1,"original Work.confirmReady state call");
        addMethod(c,workReader(c,"initialReadyOrPermission","initial","readyOrPermission"));
        addMethod(c,workReader(c,"initialConfirmationState","confirmation","state"));
    }
    static void broker(ClassNode c){
        addField(c,Opcodes.ACC_PRIVATE,"initialReadyConfirmation","L"+C+";");
        MethodNode retire=new MethodNode(Opcodes.ACC_PRIVATE,"retireInitialReadyConfirmation","(L"+REQ+";)V",null,null);InsnList q=retire.instructions;LabelNode empty=new LabelNode();
        loadField(q,c,"initialReadyConfirmation");q.add(new JumpInsnNode(Opcodes.IFNULL,empty));loadField(q,c,"initialReadyConfirmation");
        q.add(new VarInsnNode(Opcodes.ALOAD,1));q.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,C,"beforeRequest","(L"+REQ+";)V",false));q.add(empty);q.add(new InsnNode(Opcodes.RETURN));retire.maxLocals=2;addMethod(c,retire);

        MethodNode offer=new MethodNode(Opcodes.ACC_PRIVATE,"offerInitialReadyConfirmation","(L"+REQ+";ZZ)V",null,new String[]{"java/lang/Exception"});q=offer.instructions;LabelNode done=new LabelNode();
        q.add(new VarInsnNode(Opcodes.ALOAD,1));q.add(new JumpInsnNode(Opcodes.IFNULL,done));
        q.add(new LdcInsnNode("prepare"));q.add(new VarInsnNode(Opcodes.ALOAD,1));q.add(new FieldInsnNode(Opcodes.GETFIELD,REQ,"operation","Ljava/lang/String;"));
        q.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,"java/lang/String","equals","(Ljava/lang/Object;)Z",false));q.add(new JumpInsnNode(Opcodes.IFEQ,done));
        q.add(new VarInsnNode(Opcodes.ALOAD,0));q.add(new VarInsnNode(Opcodes.ALOAD,0));
        loadField(q,c,"config");loadField(q,c,"generalPermissionSequence");q.add(new VarInsnNode(Opcodes.ALOAD,1));
        loadField(q,c,"profileOwnedTask");loadField(q,c,"permissionControllerUi");loadField(q,c,"activeRequestPeerPid");loadField(q,c,"displayId");
        loadField(q,c,"profilePreparing");loadField(q,c,"profilePreparationState");loadField(q,c,"profilePermissionWindowRequested");
        loadField(q,c,"profileRequestDispatched");loadField(q,c,"effectInFlight");q.add(new VarInsnNode(Opcodes.ILOAD,2));q.add(new VarInsnNode(Opcodes.ILOAD,3));
        q.add(new MethodInsnNode(Opcodes.INVOKESTATIC,"android/os/SystemClock","elapsedRealtime","()J",false));
        q.add(new MethodInsnNode(Opcodes.INVOKESTATIC,C,"offer","(Ljava/lang/Object;L"+CONF+";Ljava/lang/Object;L"+REQ+";Ljava/lang/Object;Ljava/lang/Object;IIZLjava/lang/String;ZZZZZJ)L"+C+";",false));
        q.add(new FieldInsnNode(Opcodes.PUTFIELD,B,"initialReadyConfirmation","L"+C+";"));q.add(done);q.add(new InsnNode(Opcodes.RETURN));offer.maxLocals=4;addMethod(c,offer);

        MethodNode claim=new MethodNode(Opcodes.ACC_PRIVATE,"claimInitialReadyConfirmation","(L"+REQ+";)Z",null,new String[]{"java/lang/Exception"});q=claim.instructions;LabelNode present=new LabelNode();
        loadField(q,c,"initialReadyConfirmation");q.add(new JumpInsnNode(Opcodes.IFNONNULL,present));q.add(new InsnNode(Opcodes.ICONST_0));q.add(new InsnNode(Opcodes.IRETURN));q.add(present);
        LabelNode right=new LabelNode();q.add(new VarInsnNode(Opcodes.ALOAD,1));loadField(q,c,"activeProfileRequest");q.add(new JumpInsnNode(Opcodes.IF_ACMPEQ,right));throwFailure(q,"GENERAL_READY_CONFIRM_ACTIVE_REQUEST");q.add(right);
        loadField(q,c,"initialReadyConfirmation");q.add(new VarInsnNode(Opcodes.ALOAD,0));loadField(q,c,"config");loadField(q,c,"generalPermissionSequence");q.add(new VarInsnNode(Opcodes.ALOAD,1));
        loadField(q,c,"profileOwnedTask");loadField(q,c,"permissionControllerUi");loadField(q,c,"activeRequestPeerPid");loadField(q,c,"displayId");
        loadField(q,c,"profilePreparing");loadField(q,c,"profilePreparationState");loadField(q,c,"profilePermissionWindowRequested");
        loadField(q,c,"profileRequestDispatched");loadField(q,c,"effectInFlight");loadField(q,c,"profileConfirmationDeferred");
        q.add(new MethodInsnNode(Opcodes.INVOKESTATIC,"android/os/SystemClock","elapsedRealtime","()J",false));
        q.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,C,"claim","(Ljava/lang/Object;L"+CONF+";Ljava/lang/Object;L"+REQ+";Ljava/lang/Object;Ljava/lang/Object;IIZLjava/lang/String;ZZZZJ)Z",false));
        q.add(new InsnNode(Opcodes.IRETURN));claim.maxLocals=2;addMethod(c,claim);

        MethodNode perform=method(c,"perform","(L"+REQ+";)[B");
        InsnList entry=new InsnList();entry.add(new VarInsnNode(Opcodes.ALOAD,0));entry.add(new VarInsnNode(Opcodes.ALOAD,1));
        entry.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,B,"retireInitialReadyConfirmation","(L"+REQ+";)V",false));perform.instructions.insert(entry);
        FieldInsnNode stage=null;int matches=0;
        for(AbstractInsnNode n:perform.instructions.toArray())if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;if(f.getOpcode()==Opcodes.GETSTATIC&&f.name.equals("PREPARE_DONE_SAMPLE")){stage=f;matches++;}}
        need(matches==1,"PREPARE_DONE_SAMPLE marker");
        AbstractInsnNode start=realPrevious(realPrevious(stage));
        need(start instanceof VarInsnNode&&start.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)start).var==0,"stage call receiver");
        AbstractInsnNode last=null;boolean seenPhysical=false;int init=0,physical=0;
        for(AbstractInsnNode n=stage;n!=null;n=n.getNext()){
            if(n instanceof FieldInsnNode&&((FieldInsnNode)n).name.equals("PREPARE_DONE_PHYSICAL_BEFORE"))seenPhysical=true;
            if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;
                if(x.owner.equals(BASE+"background/ProfileOwnedTask")&&x.name.equals("initializationState"))init++;
                if(seenPhysical&&x.owner.equals(B)&&x.name.equals("requirePermissionPhysicalUnchanged")){physical++;last=n;break;}
            }
        }
        need(init==1&&physical==1&&last!=null,"original preliminary init and full physical audit");
        LabelNode after=new LabelNode();perform.instructions.insert(last,after);LabelNode ordinary=new LabelNode();
        InsnList branch=new InsnList();branch.add(new VarInsnNode(Opcodes.ALOAD,0));branch.add(new VarInsnNode(Opcodes.ALOAD,1));
        branch.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,B,"claimInitialReadyConfirmation","(L"+REQ+";)Z",false));branch.add(new JumpInsnNode(Opcodes.IFEQ,ordinary));
        branch.add(new VarInsnNode(Opcodes.ALOAD,0));branch.add(new LdcInsnNode("APP_READY"));branch.add(new FieldInsnNode(Opcodes.PUTFIELD,B,"profileConfirmationSample","Ljava/lang/String;"));
        branch.add(new JumpInsnNode(Opcodes.GOTO,after));branch.add(ordinary);perform.instructions.insertBefore(start,branch);
        MethodNode response=method(c,"response","(L"+REQ+";ZLjava/lang/String;Z)[B");
        int rs=0;for(AbstractInsnNode n:response.instructions.toArray())if(n.getOpcode()==Opcodes.ARETURN){
            InsnList h=new InsnList();h.add(new VarInsnNode(Opcodes.ALOAD,0));h.add(new VarInsnNode(Opcodes.ALOAD,1));h.add(new VarInsnNode(Opcodes.ILOAD,2));h.add(new VarInsnNode(Opcodes.ILOAD,4));
            h.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,B,"offerInitialReadyConfirmation","(L"+REQ+";ZZ)V",false));response.instructions.insertBefore(n,h);rs++;
        }need(rs==1,"original response return");
    }
    static byte[] read(ZipFile z,String name)throws Exception{ZipEntry e=z.getEntry(name+".class");need(e!=null,"missing class "+name);try(InputStream in=z.getInputStream(e)){return in.readAllBytes();}}
    public static void main(String[] args)throws Exception{
        need(args.length==2,"usage parent.jar new-output-directory");Path input=Path.of(args[0]),out=Path.of(args[1]);need(sha(Files.readAllBytes(input)).equals(PARENT),"parent JAR SHA");
        Files.createDirectory(out);
        try(ZipFile z=new ZipFile(input.toFile())){
            for(String name:new String[]{R,P,W,B}){
                byte[] before=read(z,name);ClassNode c=new ClassNode(Opcodes.ASM8);new ClassReader(before).accept(c,0);
                if(name.equals(R))resource(c);else if(name.equals(P))preparation(c);else if(name.equals(W))work(c);else broker(c);
                ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_MAXS|ClassWriter.COMPUTE_FRAMES){
                    @Override protected ClassLoader getClassLoader(){return PatchInitialReadyHandoff.class.getClassLoader();}
                };c.accept(writer);byte[] after=writer.toByteArray();
                Path p=out.resolve(name+".class");Files.createDirectories(p.getParent());Files.write(p,after,StandardOpenOption.CREATE_NEW);
                System.out.println(name+".class "+before.length+" "+sha(before)+" "+after.length+" "+sha(after));
            }
        }
    }
}
