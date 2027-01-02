import java.io.*;import java.nio.file.*;import java.security.*;import java.util.*;import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;
/** HOST-only fixture adapter. Its output must never be used by any packager. */
public final class HostRetainedFlowPatch032 implements Opcodes{
 static final String P="org/trillionnium/hepta/background/",B=P+"BackgroundDisplayBroker",N=P+"ExplicitReadOnlyUnlaunchedDisplayCleanup",F=P+"RetainedFinallyFixture032";
 static void need(boolean x,String s){if(!x)throw new IllegalStateException(s);}
 static ClassNode read(byte[] b){ClassNode c=new ClassNode(ASM7);new ClassReader(b).accept(c,0);return c;}
 static MethodNode method(ClassNode c,String n){MethodNode out=null;for(MethodNode m:c.methods)if(m.name.equals(n)){need(out==null,"ambiguous "+n);out=m;}need(out!=null,"missing "+n);return out;}
 public static void main(String[] args)throws Exception{
  need(args.length==2&&!Files.exists(Path.of(args[1])),"new HOST-only output required");
  Map<String,byte[]> all=new LinkedHashMap<>();Map<String,Long> times=new LinkedHashMap<>();
  try(JarFile j=new JarFile(args[0])){Enumeration<JarEntry> es=j.entries();while(es.hasMoreElements()){JarEntry e=es.nextElement();all.put(e.getName(),j.getInputStream(e).readAllBytes());times.put(e.getName(),e.getTime());}}
  ClassNode broker=read(all.get(B+".class"));
  for(String name:Arrays.asList("generalUnlaunchedCleanupSample","generalUnlaunchedCleanupDisplayCensus")){
   MethodNode m=method(broker,name);
   for(AbstractInsnNode n:m.instructions){
    if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;need(!f.name.equals("generalAppLease"),"shared reader requires General domain");}
    if(n instanceof TypeInsnNode){TypeInsnNode t=(TypeInsnNode)n;need(!t.desc.equals(P+"GeneralAppTarget"),"shared reader casts to General-only target");}
   }
  }
  MethodNode physical=method(read(all.get(P+"PublicOwnGroupPhysicalReader.class")),"readGeneralAppRecoveryObservation");boolean explicit=false,ordinary=false;
  for(AbstractInsnNode n:physical.instructions)if(n instanceof TypeInsnNode&&n.getOpcode()==INSTANCEOF){String type=((TypeInsnNode)n).desc;explicit|=type.equals(P+"ExplicitProfileTarget");ordinary|=type.equals(P+"ProfileTarget");}
  need(explicit&&ordinary,"actual physical-reader domain alternatives missing");
  MethodNode cleanup=method(broker,"cleanupExplicitUnlaunchedDisplay032");
  need(cleanup.desc.equals("(L"+P+"BrokerProtocol$RetainedCleanupRequest;)L"+N+"$Proof;"),"cleanup ABI");
  cleanup.instructions.clear();cleanup.tryCatchBlocks.clear();if(cleanup.localVariables!=null)cleanup.localVariables.clear();
  cleanup.instructions.add(new VarInsnNode(ALOAD,0));cleanup.instructions.add(new VarInsnNode(ALOAD,1));
  cleanup.instructions.add(new MethodInsnNode(INVOKESTATIC,F,"cleanup","(L"+B+";L"+P+"BrokerProtocol$RetainedCleanupRequest;)L"+N+"$Proof;",false));
  cleanup.instructions.add(new InsnNode(ARETURN));cleanup.maxStack=2;cleanup.maxLocals=2;
  MethodNode complete=method(broker,"completeExplicitUnlaunched032");InsnList check=new InsnList();check.add(new VarInsnNode(ALOAD,0));check.add(new MethodInsnNode(INVOKESTATIC,F,"beforeComplete","(L"+B+";)V",false));complete.instructions.insert(check);
  ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);broker.accept(w);all.put(B+".class",w.toByteArray());
  try(JarOutputStream out=new JarOutputStream(Files.newOutputStream(Path.of(args[1]),StandardOpenOption.CREATE_NEW))){for(String name:all.keySet()){JarEntry e=new JarEntry(name);e.setTime(times.get(name));out.putNextEntry(e);out.write(all.get(name));out.closeEntry();}}
  System.out.println("{\"passed\":true,\"scope\":\"HOST_ONLY_FRAMEWORK_ADAPTER_AND_COMPLETION_COUNTER\",\"production_retained_lambda_unchanged\":true,\"shared_readers_no_General_only_domain\":true,\"physical_reader_explicit_and_ordinary_targets\":true,\"packaging_allowed\":false}");
 }
}
