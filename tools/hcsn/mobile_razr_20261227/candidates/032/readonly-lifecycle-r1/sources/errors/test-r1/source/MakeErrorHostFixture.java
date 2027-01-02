import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** HOST-only Android/IO/RPC boundary substitution, identical for old and fixed.
 * The three changed production methods are never replaced by this fixture. */
public final class MakeErrorHostFixture {
 static final String P="org/trillionnium/hepta/local/",F=P+"ErrorHostFixture",R=P+"ExplicitReadOnlySession$Run";
 static int changed;
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
 static MethodNode select(ClassNode c,String name,String desc){MethodNode result=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&m.desc.equals(desc)){need(result==null,"duplicate");result=m;}need(result!=null,"missing "+c.name+"."+name+desc);return result;}
 static MethodNode empty(ClassNode c,String name,String desc){MethodNode old=select(c,name,desc);MethodNode n=new MethodNode(Opcodes.ASM7,old.access,old.name,old.desc,old.signature,old.exceptions.toArray(new String[0]));c.methods.set(c.methods.indexOf(old),n);changed++;return n;}
 static void call(MethodNode m,String name,String desc){m.instructions.add(new MethodInsnNode(Opcodes.INVOKESTATIC,F,name,desc,false));}
 static void ret(MethodNode m){m.instructions.add(new InsnNode(Opcodes.RETURN));}
 public static void main(String[] args)throws Exception{
  need(args.length==2&&!Files.exists(Path.of(args[1])),"input and new HOST fixture jar required");
  try(JarFile input=new JarFile(args[0]);JarOutputStream output=new JarOutputStream(Files.newOutputStream(Path.of(args[1]),StandardOpenOption.CREATE_NEW))){
   Enumeration<JarEntry> it=input.entries();
   while(it.hasMoreElements()){
    JarEntry e=it.nextElement();byte[] data=input.getInputStream(e).readAllBytes();String name=e.getName();
    if(Arrays.asList(R+".class",P+"ExplicitReadOnlySession.class",P+"ExplicitProfilePreferences.class",P+"ExplicitProfileCatalogueClient.class",P+"MobiMindPrivateFiles.class",P+"LocalModelEngine$ExternalRunLease.class","org/trillionnium/hepta/background/PublicOwnGroupPolicy$LiveLease.class").contains(name)){
     ClassNode c=new ClassNode(Opcodes.ASM7);new ClassReader(data).accept(c,0);MethodNode m;
     if(name.equals(R+".class")){
      m=empty(c,"<init>","(L"+P+"ExplicitReadOnlySession;L"+P+"ExplicitProfilePreferences$Selection;Ljava/lang/String;L"+P+"LocalModelEngine$ExternalRunLease;)V");
      m.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));m.instructions.add(new MethodInsnNode(Opcodes.INVOKESPECIAL,"java/lang/Object","<init>","()V",false));
      for(int i=0;i<=4;i++)m.instructions.add(new VarInsnNode(Opcodes.ALOAD,i));call(m,"initRun","(Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/Object;Ljava/lang/String;Ljava/lang/Object;)V");ret(m);
      m=empty(c,"start","()V");call(m,"startRun","()V");ret(m);
      m=empty(c,"save","(Z)V");m.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));call(m,"saveRun","(Ljava/lang/Object;)V");ret(m);
      m=empty(c,"rpc","(Ljava/lang/String;IIJZ)Lorg/json/JSONObject;");m.instructions.add(new VarInsnNode(Opcodes.ALOAD,1));call(m,"rpc","(Ljava/lang/String;)Lorg/json/JSONObject;");m.instructions.add(new InsnNode(Opcodes.ARETURN));
     }else if(name.equals(P+"ExplicitReadOnlySession.class")){
      m=empty(c,"hasPending","(Landroid/content/Context;)Z");m.instructions.add(new InsnNode(Opcodes.ICONST_1));m.instructions.add(new InsnNode(Opcodes.IRETURN));
      m=empty(c,"changed","()V");ret(m);
     }else if(name.equals(P+"ExplicitProfilePreferences.class")){
      m=empty(c,"requireSaved","(Landroid/content/Context;L"+P+"ExplicitProfilePreferences$Selection;)V");ret(m);
     }else if(name.equals(P+"ExplicitProfileCatalogueClient.class")){
      m=empty(c,"requireCurrent","(Landroid/content/Context;Lorg/trillionnium/hepta/background/ExplicitProfileChoice;Lorg/trillionnium/hepta/background/ExplicitProfileTarget;)V");ret(m);
     }else if(name.equals(P+"MobiMindPrivateFiles.class")){
      m=empty(c,"writeNew","(Ljava/io/File;[B)V");m.instructions.add(new VarInsnNode(Opcodes.ALOAD,0));m.instructions.add(new VarInsnNode(Opcodes.ALOAD,1));call(m,"writeNew","(Ljava/io/File;[B)V");ret(m);
     }else if(name.equals(P+"LocalModelEngine$ExternalRunLease.class")){
      m=empty(c,"isCancellationRequested","()Z");m.instructions.add(new InsnNode(Opcodes.ICONST_0));m.instructions.add(new InsnNode(Opcodes.IRETURN));
      m=empty(c,"releaseAfterTerminalPublication","(Z)V");m.instructions.add(new VarInsnNode(Opcodes.ILOAD,1));call(m,"releaseSlot","(Z)V");ret(m);
     }else{
      m=empty(c,"retire","(Ljava/lang/Object;)V");call(m,"retireLease","()V");ret(m);
     }
     ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);c.accept(w);data=w.toByteArray();
    }
    JarEntry n=new JarEntry(name);n.setTime(e.getTime());output.putNextEntry(n);output.write(data);output.closeEntry();
   }
  }
  need(changed==12,"exact twelve HOST boundaries required; no changed production method substituted");
  System.out.println("HOST_ONLY_BOUNDARIES="+changed+"; changed production methods retained");
 }
}
