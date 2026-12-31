import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.*;
import java.io.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Exact actual025 method overlay. No Android/device execution. */
public final class ComposeCtripInitialization026R2 {
 static final String P="org/trillionnium/hepta/background/";
 static final String OWN=P+"ProfileOwnedTask",BROKER=P+"BackgroundDisplayBroker";
 static void need(boolean ok,String why){if(!ok)throw new IllegalStateException(why);}
 static byte[] jar(ZipFile z,String n)throws Exception{
  ZipEntry e=z.getEntry(n);need(e!=null,"missing "+n);
  try(InputStream in=z.getInputStream(e)){return in.readAllBytes();}
 }
 static ClassNode parse(byte[] bytes,boolean clean){
  ClassNode c=new ClassNode();new ClassReader(bytes).accept(c,clean?ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES:0);return c;
 }
 static String sha(byte[] b)throws Exception{
  StringBuilder s=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",v&255));return s.toString();
 }
 static String key(MethodNode m){return m.name+m.desc;}
 static String text(MethodNode m){
  Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter out=new StringWriter();t.print(new PrintWriter(out));
  return m.access+"\n"+m.name+"\n"+m.desc+"\n"+m.signature+"\n"+m.exceptions+"\n"+out;
 }
 static Map<String,String> fingerprints(byte[] b)throws Exception{
  Map<String,String> out=new LinkedHashMap<>();for(MethodNode m:parse(b,true).methods)out.put(key(m),sha(text(m).getBytes(StandardCharsets.UTF_8)));return out;
 }
 static MethodNode named(ClassNode c,String name){
  MethodNode result=null;for(MethodNode m:c.methods)if(m.name.equals(name)){need(result==null,"ambiguous "+name);result=m;}need(result!=null,"missing method "+name);return result;
 }
 static byte[] bytes(ClassNode c){
  ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);c.accept(w);return w.toByteArray();
 }
 static void sameSelectedSource(byte[] actual,byte[] source,Set<String> names)throws Exception{
  Map<String,String>a=fingerprints(actual),b=fingerprints(source);
  Set<String>seen=new HashSet<>();
  for(MethodNode m:parse(actual,true).methods)if(names.contains(m.name)){
   String k=key(m);seen.add(m.name);System.out.println("SOURCE_METHOD\t"+k+"\t"+a.get(k)+"\t"+b.get(k));
   need(Objects.equals(a.get(k),b.get(k)),"source/actual025 method differs "+k);
  }
  need(seen.equals(names),"source proof method not found "+names);
 }
 static void requireUnchanged(byte[] before,byte[] after,Set<String> modified,Set<String>added)throws Exception{
  Map<String,String>a=fingerprints(before),b=fingerprints(after);
  int unchanged=0;
  for(Map.Entry<String,String>e:a.entrySet()){
   need(b.containsKey(e.getKey()),"removed method "+e.getKey());
   if(!modified.contains(e.getKey())){need(e.getValue().equals(b.get(e.getKey())),"unexpected method mutation "+e.getKey());unchanged++;}
  }
  Set<String> actualAdded=new TreeSet<>(b.keySet());actualAdded.removeAll(a.keySet());need(actualAdded.equals(added),"unexpected new methods "+actualAdded);
  for(String k:modified)System.out.println("CHANGED_METHOD\t"+k+"\t"+a.get(k)+"\t"+b.get(k));
  for(String k:added)System.out.println("ADDED_METHOD\t"+k+"\t"+b.get(k));
  System.out.println("UNCHANGED_METHODS\t"+unchanged);
 }
 public static void main(String[]args)throws Exception{
  Path a=Paths.get(args[0]),j=Paths.get(args[1]);byte[]originalOwner,originalBroker;
  try(ZipFile z=new ZipFile(j.toFile())){originalOwner=jar(z,OWN+".class");originalBroker=jar(z,BROKER+".class");}
  need(sha(originalOwner).equals("1618334b94af00a6183cebd695e05ff2a84f650157db9e1a24f0cee810ca6767"),"actual025 owner pin");
  byte[] baseline=Files.readAllBytes(a.resolve("baseline-compile-r2/classes/"+OWN+".class"));
  sameSelectedSource(originalOwner,baseline,new HashSet<>(Arrays.asList("initializationState","observeStateSample","evidence",
   "retainGeneralLaunchPermissionExit","permissionForOwnedPair","observeTreeSample","requireRootIdentity",
   "requirePermissionLeafIdentity","requireRoot","requireLeaf","readRecents","requirePinnedLeaf","requirePinnedAttempt")));
  byte[] compiled=Files.readAllBytes(a.resolve("candidate-compile-r3/classes/"+OWN+".class"));
  ClassNode owner=parse(originalOwner,false),fresh=parse(compiled,false);
  Set<String> modified=new TreeSet<>(),added=new TreeSet<>();
  for(String name:Arrays.asList("observeStateSample","evidence")){
   MethodNode old=named(owner,name),replacement=named(fresh,name);need(old.desc.equals(replacement.desc),"replacement ABI");
   modified.add(key(old));owner.methods.set(owner.methods.indexOf(old),replacement);
  }
  for(String name:Arrays.asList("initializationLaunchState","replaceInitializationLaunchPermissionRead","recordInitializationLaunchPermissionRead")){
   MethodNode m=named(fresh,name);for(MethodNode old:owner.methods)need(!key(old).equals(key(m)),"new method already exists");
   owner.methods.add(m);added.add(key(m));
  }
  FieldNode field=null;for(FieldNode f:fresh.fields)if(f.name.equals("initializationLaunchPermissionReadDiagnostics"))field=f;
  need(field!=null&&field.desc.equals("Ljava/util/Map;")&&field.value==null,"new diagnostic field");
  for(FieldNode f:owner.fields)need(!f.name.equals(field.name),"diagnostic field already exists");
  owner.fields.add(field);
  byte[] newOwner=bytes(owner);requireUnchanged(originalOwner,newOwner,modified,added);

  ClassNode broker=parse(originalBroker,false);MethodNode launch=null;
  String launchDesc="(L"+P+"BrokerProtocol$Request;Z)Z";
  for(MethodNode m:broker.methods)if(m.name.equals("launchProfile")&&m.desc.equals(launchDesc))launch=m;
  need(launch!=null,"actual025 launchProfile descriptor");int count=0;
  for(AbstractInsnNode node:launch.instructions.toArray())if(node instanceof MethodInsnNode){
   MethodInsnNode m=(MethodInsnNode)node;
   if(m.owner.equals(OWN)&&m.name.equals("initializationState")&&m.desc.equals("(J)Ljava/lang/String;")){
    need(m.getOpcode()==Opcodes.INVOKEVIRTUAL&&!m.itf,"initialization call opcode");
    InsnList supplied=new InsnList();supplied.add(new VarInsnNode(Opcodes.ALOAD,0));
    supplied.add(new FieldInsnNode(Opcodes.GETFIELD,BROKER,"config","L"+P+"BrokerProtocol$Config;"));
    supplied.add(new VarInsnNode(Opcodes.ALOAD,1));launch.instructions.insertBefore(m,supplied);
    m.name="initializationLaunchState";m.desc=named(fresh,"initializationLaunchState").desc;count++;
   }
  }
  need(count==1,"exactly one original initialization call required");byte[]newBroker=bytes(broker);
  requireUnchanged(originalBroker,newBroker,Collections.singleton("launchProfile"+launchDesc),Collections.emptySet());
  // Reverse precisely the three argument instructions and call signature to
  // prove every other production launch instruction is identical.
  ClassNode reversed=parse(newBroker,false);MethodNode reverse=null;
  for(MethodNode m:reversed.methods)if(m.name.equals("launchProfile")&&m.desc.equals(launchDesc))reverse=m;
  int reverseCount=0;
  for(AbstractInsnNode node:reverse.instructions.toArray())if(node instanceof MethodInsnNode){
   MethodInsnNode m=(MethodInsnNode)node;
   if(m.owner.equals(OWN)&&m.name.equals("initializationLaunchState")){
    AbstractInsnNode r=m.getPrevious(),c=r.getPrevious(),self=c.getPrevious();
    need(r instanceof VarInsnNode&&r.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)r).var==1,"inverse request");
    need(c instanceof FieldInsnNode&&c.getOpcode()==Opcodes.GETFIELD&&((FieldInsnNode)c).name.equals("config"),"inverse config");
    need(self instanceof VarInsnNode&&self.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)self).var==0,"inverse this");
    reverse.instructions.remove(r);reverse.instructions.remove(c);reverse.instructions.remove(self);
    m.name="initializationState";m.desc="(J)Ljava/lang/String;";reverseCount++;
   }
  }
  need(reverseCount==1,"one inverse");byte[]inverse=bytes(reversed);
  // COMPUTE_MAXS recomputes the original maximum after removing added args.
  need(fingerprints(originalBroker).equals(fingerprints(inverse)),"broker inverse method closure");
  Path out=a.resolve("assembled-r2/classes");Files.createDirectories(out.resolve(P));
  Files.write(out.resolve(OWN+".class"),newOwner);Files.write(out.resolve(BROKER+".class"),newBroker);
  System.out.println("CLASS\t"+OWN+"\t"+originalOwner.length+"\t"+sha(originalOwner)+"\t"+newOwner.length+"\t"+sha(newOwner));
  System.out.println("CLASS\t"+BROKER+"\t"+originalBroker.length+"\t"+sha(originalBroker)+"\t"+newBroker.length+"\t"+sha(newBroker));
  System.out.println("BROKER_INVERSE\tPASS");
  System.out.println("METHOD_CLOSURE\tPASS");
 }
}
