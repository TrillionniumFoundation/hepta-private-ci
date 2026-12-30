import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** HOST-only ports around the actual JAR's perform/launchProfile bodies; never a production overlay. */
public final class BuildPrepareBoundaryFixture {
    static final String P="org/trillionnium/hepta/background/", B=P+"BackgroundDisplayBroker", H=P+"PrepareBoundaryRegression";
    static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
    static void clear(MethodNode m){m.instructions.clear();m.tryCatchBlocks.clear();if(m.localVariables!=null)m.localVariables.clear();m.visibleLocalVariableAnnotations=null;m.invisibleLocalVariableAnnotations=null;}
    static void port(MethodNode m,String name,boolean receiver){
        clear(m);int slot=(m.access&Opcodes.ACC_STATIC)!=0?0:1;
        Type[] types=Type.getArgumentTypes(m.desc);StringBuilder d=new StringBuilder("(");
        if(receiver){m.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));d.append("Ljava/lang/Object;");}
        for(Type t:types){m.instructions.add(new VarInsnNode(t.getOpcode(Opcodes.ILOAD),slot));slot+=t.getSize();d.append(t.getDescriptor());}
        d.append(')').append(Type.getReturnType(m.desc).getDescriptor());
        m.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,H,name,d.toString(),false));
        m.instructions.add(new InsnNode(Type.getReturnType(m.desc).getOpcode(Opcodes.IRETURN)));
    }
    static void empty(MethodNode m){clear(m);Type t=Type.getReturnType(m.desc);int k=t.getSort();
        if(k==Type.VOID)m.instructions.add(new InsnNode(Opcodes.RETURN));
        else if(k==Type.LONG){m.instructions.add(new InsnNode(Opcodes.LCONST_0));m.instructions.add(new InsnNode(Opcodes.LRETURN));}
        else if(k==Type.OBJECT||k==Type.ARRAY){m.instructions.add(new InsnNode(Opcodes.ACONST_NULL));m.instructions.add(new InsnNode(Opcodes.ARETURN));}
        else {m.instructions.add(new InsnNode(Opcodes.ICONST_0));m.instructions.add(new InsnNode(Opcodes.IRETURN));}}
    static void constructor(MethodNode m,String name){clear(m);m.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));m.instructions.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,"java/lang/Object","<init>","()V",false));
        if(name!=null){int slot=1;for(Type t:Type.getArgumentTypes(m.desc)){if(t.getDescriptor().equals("L"+P+"BackgroundTaskOrganizer$Check;")){m.instructions.add(new VarInsnNode(Opcodes.ALOAD,slot));m.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,H,"activeCheck","(L"+P+"BackgroundTaskOrganizer$Check;)V",false));break;}slot+=t.getSize();}}
        m.instructions.add(new InsnNode(Opcodes.RETURN));}
    static byte[] convert(byte[] bytes,String name){ClassNode c=new ClassNode(Opcodes.ASM8);new ClassReader(bytes).accept(c,0);int calls=0;
        for(MethodNode m:c.methods){
            if(m.name.equals("<clinit>")&&name.equals(B)){empty(m);continue;}
            if(name.equals(B)){
                if(m.name.equals("guard")){port(m,"guard",true);continue;}
                if(m.name.equals("enterPublicProfileReadGate")){empty(m);continue;}
                if(m.name.equals("requireUnlaunchedProfileEmpty")){port(m,"emptyRead",true);continue;}
                if(m.name.equals("permissionPhysicalFence")){port(m,"physical",true);continue;}
                if(m.name.equals("requirePermissionPhysicalUnchanged")){port(m,"physicalCheck",true);continue;}
                if(m.name.equals("refreshProfileTaskEvidence")){port(m,"refresh",true);continue;}
                if(m.name.equals("beginCleanup")||m.name.equals("awaitCleanup")){empty(m);continue;}
                if(m.name.equals("response")){empty(m);continue;}
                if(m.name.equals("launchProfile")&&m.desc.endsWith(";Z)Z")){
                    for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;
                        if(x.owner.equals(P+"ProfileTaskPolicy$Activity")&&x.name.equals("requireEligible")){x.setOpcode(Opcodes.INVOKESTATIC);x.owner=H;x.name="eligible";x.desc="(L"+P+"ProfileTaskPolicy$Activity;L"+P+"ProfileInstallation;)V";x.itf=false;calls++;}
                        else if(x.owner.equals(P+"ProfileTaskPolicy$Activity")&&x.name.equals("same")){x.setOpcode(Opcodes.INVOKESTATIC);x.owner=H;x.name="activitySame";x.desc="(L"+P+"ProfileTaskPolicy$Activity;L"+P+"ProfileTaskPolicy$Activity;)Z";x.itf=false;calls++;}
                        else if(x.owner.equals(P+"ProfilePackages")&&x.name.equals("launchIntent")){x.owner=H;x.name="intent";calls++;}
                        else if(x.owner.equals("android/app/ActivityOptions")&&x.name.equals("makeBasic")){x.owner=H;x.name="options";calls++;}
                        else if(x.owner.equals("android/app/ActivityOptions")&&x.name.equals("setLaunchDisplayId")){x.setOpcode(Opcodes.INVOKESTATIC);x.owner=H;x.name="setDisplay";x.desc="(Landroid/app/ActivityOptions;I)Landroid/app/ActivityOptions;";x.itf=false;calls++;}
                        else if(x.owner.equals("android/app/ActivityOptions")&&x.name.equals("toBundle")){x.setOpcode(Opcodes.INVOKESTATIC);x.owner=H;x.name="bundle";x.desc="(Landroid/app/ActivityOptions;)Landroid/os/Bundle;";x.itf=false;calls++;}
                        else if(x.owner.equals("java/lang/reflect/Method")&&x.name.equals("invoke")){x.setOpcode(Opcodes.INVOKESTATIC);x.owner=H;x.name="launch";x.desc="(Ljava/lang/reflect/Method;Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;";x.itf=false;calls++;}
                    }
                }
            } else if(name.equals(P+"ProfileTaskPlatform")){
                if(m.name.equals("<init>"))constructor(m,"active");
                else if(m.name.equals("bindDetachedPhysicalAudit"))empty(m);
            } else if(name.equals(P+"ProfileOwnedTask")){
                if(m.name.equals("<init>"))constructor(m,null);
                else if(m.name.equals("prepare"))port(m,"prepared",true);
                else if(m.name.equals("beforeDispatch"))port(m,"beforeDispatch",true);
                else if(m.name.equals("accepted"))port(m,"accepted",true);
                else if(m.name.equals("initializationState")&&m.desc.equals("(J)Ljava/lang/String;"))port(m,"initializationState",true);
            } else if(name.equals(P+"GeneralAppWindowRpcTiming")){
                if(m.name.equals("beginStage")||m.name.equals("endStage"))empty(m);
            }
        }
        if(name.equals(B))need(calls>=8,"actual launch callsites not found");
        ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);c.accept(w);return w.toByteArray();
    }
    public static void main(String[] a)throws Exception{
        need(a.length==2,"actual JAR fixture directory");Path dir=Paths.get(a[1]);Files.createDirectories(dir);
        try(JarFile j=new JarFile(a[0])){for(String n:Arrays.asList(B,P+"ProfileTaskPlatform",P+"ProfileOwnedTask",P+"GeneralAppWindowRpcTiming")){
            byte[] raw=j.getInputStream(j.getJarEntry(n+".class")).readAllBytes();byte[] out=convert(raw,n);Path p=dir.resolve(n+".class");Files.createDirectories(p.getParent());Files.write(p,out);
        }}System.out.println("{\"pass\":true,\"host_fixture_classes\":4,\"business_effects\":0,\"production_jar_modified\":false}");
    }
}
