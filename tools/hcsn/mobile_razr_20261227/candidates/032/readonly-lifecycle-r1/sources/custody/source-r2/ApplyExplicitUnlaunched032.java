import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.jar.*;
import java.util.stream.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;
import jdk.internal.org.objectweb.asm.commons.*;

/** 032 merges only declared methods/fields into the pinned actual031 product.
 * No cold-build class, HOST fake, JSON runtime, or unrelated synthetic helper
 * replaces a production entry. All previous product overlays remain exact. */
public final class ApplyExplicitUnlaunched032 implements Opcodes {
 static final String P="org/trillionnium/hepta/background/",L="org/trillionnium/hepta/local/";
 static final String B=P+"BackgroundDisplayBroker",A=P+"RetainedProfileCleanupAttempt",C=P+"ProfileDisplayCustody";
 static final String N=P+"ExplicitReadOnlyUnlaunchedDisplayCleanup";
 static final String ACTUAL="0adea4181c11ad099144d8d89c34f19576ffd38dccacfb2d7f1b690067cf4ab7";
 static void need(boolean x,String s){if(!x)throw new IllegalStateException(s);}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static Map<String,Object> pin(byte[] b)throws Exception{Map<String,Object> r=new LinkedHashMap<>();r.put("bytes",b.length);r.put("sha256",sha(b));return r;}
 static ClassNode read(byte[] b){ClassNode c=new ClassNode(ASM7);new ClassReader(b).accept(c,0);return c;}
 static MethodNode method(ClassNode c,String name,String desc){MethodNode r=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(r==null,"ambiguous method "+name);r=m;}need(r!=null,"missing method "+name);return r;}
 static MethodNode copy(MethodNode m){MethodNode n=new MethodNode(ASM7,m.access,m.name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
 static String semantic(MethodNode m){ClassNode c=new ClassNode(ASM7);c.version=V1_8;c.access=ACC_PUBLIC;c.name="Holder";c.superName="java/lang/Object";c.methods.add(copy(m));ClassWriter w=new ClassWriter(0);c.accept(w);ClassNode n=new ClassNode(ASM7);new ClassReader(w.toByteArray()).accept(n,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);Textifier p=new Textifier();n.methods.get(0).accept(new TraceMethodVisitor(p));StringWriter s=new StringWriter();p.print(new PrintWriter(s));return m.access+"\n"+m.desc+"\n"+s;}
 static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(ClassWriter.COMPUTE_MAXS);c.accept(w);return w.toByteArray();}
 static String json(Object v){if(v==null)return "null";if(v instanceof Boolean||v instanceof Number)return v.toString();if(v instanceof Map){List<String> out=new ArrayList<>();for(Object k:((Map<?,?>)v).keySet())out.add(json(k.toString())+":"+json(((Map<?,?>)v).get(k)));return "{"+String.join(",",out)+"}";}if(v instanceof Collection){List<String> out=new ArrayList<>();for(Object x:(Collection<?>)v)out.add(json(x));return "["+String.join(",",out)+"]";}return "\""+v.toString().replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n").replace("\r","\\r")+"\"";}
 static AbstractInsnNode prior(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
 static MethodNode remethod(MethodNode source,Remapper r){
  MethodNode n=new MethodNode(ASM7,source.access,r.mapMethodName(B,source.name,source.desc),r.mapMethodDesc(source.desc),r.mapSignature(source.signature,false),source.exceptions.toArray(new String[0]));
  source.accept(new MethodRemapper(n,r));return n;
 }
 static ClassNode reclass(ClassNode source,Remapper r){ClassNode n=new ClassNode(ASM7);source.accept(new ClassRemapper(n,r));return n;}
 static void addField(ClassNode target,FieldNode f){
  for(FieldNode old:target.fields)need(!old.name.equals(f.name),"new field exists "+f.name);
  target.fields.add(new FieldNode(ASM7,f.access,f.name,f.desc,f.signature,f.value));
 }
 static void addMethod(ClassNode target,MethodNode m){
  for(MethodNode old:target.methods)need(!(old.name.equals(m.name)&&old.desc.equals(m.desc)),"new method exists "+m.name);
  target.methods.add(m);
 }
 static void replaceExact(ClassNode actual,ClassNode base,ClassNode candidate,String name){
  MethodNode old=method(actual,name,null),before=method(base,name,old.desc),after=method(candidate,name,old.desc);
  need(semantic(old).equals(semantic(before)),"actual031 selected baseline mismatch: "+actual.name+"."+name);
  need(!semantic(old).equals(semantic(after)),"empty selected change");
  actual.methods.set(actual.methods.indexOf(old),copy(after));
 }
 static InsnList invoke(String name){InsnList x=new InsnList();x.add(new VarInsnNode(ALOAD,0));x.add(new MethodInsnNode(INVOKESPECIAL,B,name,"()V",false));return x;}
 static MethodNode stripHooks(MethodNode m){
  MethodNode out=copy(m);
  for(AbstractInsnNode n:out.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode x=(MethodInsnNode)n;if(!x.owner.equals(B))continue;
   if(Arrays.asList("initializeExplicitUnlaunched032","markExplicitLaunch032","completeExplicitUnlaunched032").contains(x.name)){
    AbstractInsnNode p=prior(x);need(p instanceof VarInsnNode&&p.getOpcode()==ALOAD&&((VarInsnNode)p).var==0,"hook receiver");out.instructions.remove(p);out.instructions.remove(x);
   }else if(x.name.equals("runRetainedProfileOrExplicit032")){
    AbstractInsnNode p=prior(x);need(p instanceof VarInsnNode&&p.getOpcode()==ALOAD&&((VarInsnNode)p).var==0,"dispatch hook receiver");out.instructions.remove(p);
    out.instructions.set(x,new MethodInsnNode(INVOKEVIRTUAL,A,"run","(L"+A+"$Work;)V",false));
   }
  }return out;
 }
 public static void main(String[] a)throws Exception{
  need(a.length==5,"actual031 baseline-classes candidate-classes output.jar proof.json");
  Path baseline=Path.of(a[1]),compiled=Path.of(a[2]),out=Path.of(a[3]),proof=Path.of(a[4]);
  need(!Files.exists(out)&&!Files.exists(proof),"fresh output");
  byte[] parent=Files.readAllBytes(Path.of(a[0]));need(sha(parent).equals(ACTUAL),"actual031 SHA");
  Map<String,byte[]> entries=new LinkedHashMap<>(),patch=new LinkedHashMap<>();Map<String,Long> times=new LinkedHashMap<>();
  try(JarFile j=new JarFile(a[0])){Enumeration<JarEntry> es=j.entries();while(es.hasMoreElements()){JarEntry e=es.nextElement();need(!entries.containsKey(e.getName()),"duplicate JAR entry");entries.put(e.getName(),j.getInputStream(e).readAllBytes());times.put(e.getName(),e.getTime());}}
  Map<String,ClassNode> candidates=new LinkedHashMap<>(),bases=new LinkedHashMap<>(),actuals=new LinkedHashMap<>();
  for(String name:Arrays.asList(B,A,C,L+"ExplicitReadOnlyRecoveryClient")){
   candidates.put(name,read(Files.readAllBytes(compiled.resolve(name+".class"))));
   bases.put(name,read(Files.readAllBytes(baseline.resolve(name+".class"))));actuals.put(name,read(entries.get(name+".class")));
  }
  Map<String,String> classNames=new LinkedHashMap<>(),accessNames=new LinkedHashMap<>();List<String> newBrokerChildren=new ArrayList<>();
  try(Stream<Path> walk=Files.walk(compiled)){for(Path p:walk.filter(Files::isRegularFile).sorted().collect(Collectors.toList())){
   String rel=compiled.relativize(p).toString().replace(File.separatorChar,'/');
   if(rel.startsWith(B+"$")&&rel.endsWith(".class")&&!Files.exists(baseline.resolve(rel)))newBrokerChildren.add(rel.substring(0,rel.length()-6));
  }}
  need(newBrokerChildren.size()==1,"one original-handle probe adapter expected "+newBrokerChildren);
  classNames.put(newBrokerChildren.get(0),B+"$ExplicitUnlaunchedProbe032");
  need(!entries.containsKey(B+"$ExplicitUnlaunchedProbe032.class"),"new adapter collision");
  for(MethodNode m:candidates.get(B).methods)if(m.name.startsWith("access$"))accessNames.put(m.name,"access$explicit032$"+m.name.substring(7));
  Remapper mapper=new Remapper(){
   @Override public String map(String name){return classNames.getOrDefault(name,name);}
   @Override public String mapMethodName(String owner,String name,String desc){return owner.equals(B)?accessNames.getOrDefault(name,name):name;}
  };
  ClassNode broker=actuals.get(B);List<MethodNode> add=new ArrayList<>();Set<String> usedAccessors=new LinkedHashSet<>();
  for(FieldNode f:candidates.get(B).fields)if(f.name.endsWith("032"))addField(broker,f);
  for(MethodNode m:candidates.get(B).methods)if(m.name.endsWith("032"))add.add(m);
  need(add.size()==6,"exact six broker methods");
  ClassNode adapter=read(Files.readAllBytes(compiled.resolve(newBrokerChildren.get(0)+".class")));
  List<MethodNode> scan=new ArrayList<>(add);scan.addAll(adapter.methods);
  for(int i=0;i<scan.size();i++)for(AbstractInsnNode n:scan.get(i).instructions)if(n instanceof MethodInsnNode){
   MethodInsnNode c=(MethodInsnNode)n;
   if(c.owner.equals(B)&&c.name.startsWith("access$")&&usedAccessors.add(c.name)){MethodNode accessor=method(candidates.get(B),c.name,c.desc);scan.add(accessor);add.add(accessor);}
  }
  for(MethodNode m:add)addMethod(broker,remethod(m,mapper));
  ClassNode mappedAdapter=reclass(adapter,mapper);patch.put(mappedAdapter.name+".class",bytes(mappedAdapter));
  for(InnerClassNode n:candidates.get(B).innerClasses)if(classNames.containsKey(n.name))broker.innerClasses.add(new InnerClassNode(mapper.map(n.name),mapper.map(n.outerName),n.innerName,n.access));
  // Constructor and launch hooks are exact non-branching additions to actual031.
  MethodNode ctor=method(broker,"<init>","(L"+P+"BrokerProtocol$Config;)V");int returns=0;
  for(AbstractInsnNode n:ctor.instructions.toArray())if(n.getOpcode()==RETURN){ctor.instructions.insertBefore(n,invoke("initializeExplicitUnlaunched032"));returns++;}
  need(returns==1,"constructor return count");
  MethodNode launch=method(broker,"launchProfile","(L"+P+"BrokerProtocol$Request;Z)Z");
  launch.instructions.insert(invoke("markExplicitLaunch032"));
  MethodNode dispatch=null;int routed=0,completed=0;
  for(MethodNode m:broker.methods)if(m.name.startsWith("lambda$startRetainedCleanupServer$"))for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode x=(MethodInsnNode)n;
   if(x.owner.equals(A)&&x.name.equals("run")&&x.desc.equals("(L"+A+"$Work;)V")){
    AbstractInsnNode p=prior(x);if(!(p instanceof InvokeDynamicInsnNode))continue;
    boolean original=false;for(Object arg:((InvokeDynamicInsnNode)p).bsmArgs)if(arg instanceof Handle){Handle h=(Handle)arg;original|=h.getOwner().equals(B)&&h.getName().equals("cleanupRetainedProfile");}
    if(original){need(dispatch==null||dispatch==m,"multiple retained dispatch lambdas");dispatch=m;
     m.instructions.insertBefore(x,new VarInsnNode(ALOAD,0));
     m.instructions.set(x,new MethodInsnNode(INVOKESTATIC,B,"runRetainedProfileOrExplicit032","(L"+A+";L"+A+"$Work;L"+B+";)V",false));routed++;}
   }
  }
  need(dispatch!=null&&routed==1,"exact old fallback call");
  for(AbstractInsnNode n:dispatch.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode x=(MethodInsnNode)n;
   if(x.owner.equals(A)&&x.name.equals("completedProof")){
    // This original point follows peer.close and replyDone.set(true).
    AbstractInsnNode q=prior(x),r=prior(q),s=prior(r);boolean seen=false;int budget=18;
    for(AbstractInsnNode k=q;k!=null&&budget-->0;k=prior(k))if(k instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)k;if(v.owner.equals("java/util/concurrent/atomic/AtomicBoolean")&&v.name.equals("set"))seen=true;}
    need(seen,"completion point lacks original replyDone barrier");
    dispatch.instructions.insertBefore(x,invoke("completeExplicitUnlaunched032"));completed++;
   }
  }
  need(completed==2,"exact normal and exceptional finally completion hooks");
  Set<String> brokerChanged=new LinkedHashSet<>(Arrays.asList(ctor.name+ctor.desc,launch.name+launch.desc,dispatch.name+dispatch.desc));
  for(MethodNode m:Arrays.asList(ctor,launch,dispatch)){
   MethodNode original=method(read(entries.get(B+".class")),m.name,m.desc);
   need(semantic(original).equals(semantic(stripHooks(m))),"old broker method was changed outside exact hooks "+m.name);
  }
  for(String name:Arrays.asList(A,C)){
   ClassNode c=actuals.get(name),fresh=candidates.get(name);
   for(FieldNode f:fresh.fields)if(f.name.endsWith("032"))addField(c,f);
   for(MethodNode m:fresh.methods)if(m.name.endsWith("032"))addMethod(c,copy(m));
   if(name.equals(A)){replaceExact(c,bases.get(name),fresh,"originalEvidence");replaceExact(c,bases.get(name),fresh,"requireFailedRequest");}
   else{replaceExact(c,bases.get(name),fresh,"retain");replaceExact(c,bases.get(name),fresh,"unknownRetained");}
   for(InnerClassNode n:fresh.innerClasses)if(n.name.contains("ExplicitUnlaunchedWork032"))c.innerClasses.add(new InnerClassNode(n.name,n.outerName,n.innerName,n.access));
  }
  String client=L+"ExplicitReadOnlyRecoveryClient";replaceExact(actuals.get(client),bases.get(client),candidates.get(client),"cleanupOnce");
  List<Map<String,Object>> deltas=new ArrayList<>();int oldUnchanged=0,oldChanged=0,addedMethods=0;
  for(String name:actuals.keySet()){
   ClassNode c=actuals.get(name),before=read(entries.get(name+".class"));byte[] b=bytes(c);ClassNode after=read(b);int same=0,changed=0;
   List<String> changes=new ArrayList<>(),newMethods=new ArrayList<>();
   for(MethodNode m:before.methods){
    MethodNode n=method(after,m.name,m.desc);boolean equal=semantic(m).equals(semantic(n));
    if(equal){same++;oldUnchanged++;}else{
     boolean allowed=name.equals(B)?brokerChanged.contains(m.name+m.desc):name.equals(A)?Arrays.asList("originalEvidence","requireFailedRequest").contains(m.name):name.equals(C)?Arrays.asList("retain","unknownRetained").contains(m.name):m.name.equals("cleanupOnce");
     need(allowed,"undeclared old method changed "+name+"."+m.name);changed++;oldChanged++;changes.add(m.name+m.desc);
    }
   }
   for(MethodNode m:after.methods){boolean found=false;for(MethodNode n:before.methods)found|=m.name.equals(n.name)&&m.desc.equals(n.desc);if(!found){newMethods.add(m.name+m.desc);addedMethods++;}}
   for(FieldNode f:before.fields){FieldNode found=null;for(FieldNode n:after.fields)if(n.name.equals(f.name)&&n.desc.equals(f.desc))found=n;need(found!=null&&found.access==f.access&&Objects.equals(found.signature,f.signature)&&Objects.equals(found.value,f.value),"old field changed");}
   patch.put(name+".class",b);
   Map<String,Object> row=new LinkedHashMap<>();row.put("entry",name+".class");row.put("before",pin(entries.get(name+".class")));row.put("after",pin(b));row.put("changed_old_methods",changes);row.put("unchanged_old_methods",same);row.put("new_methods",newMethods);deltas.add(row);
  }
  need(oldChanged==8,"exact eight old methods changed");
  try(Stream<Path> walk=Files.walk(compiled)){for(Path p:walk.filter(Files::isRegularFile).sorted().collect(Collectors.toList())){
   String rel=compiled.relativize(p).toString().replace(File.separatorChar,'/');
   if(rel.equals(N+".class")||rel.startsWith(N+"$")&&rel.endsWith(".class")||rel.equals(A+"$ExplicitUnlaunchedWork032.class")){
    need(!entries.containsKey(rel),"new class collision "+rel);patch.put(rel,Files.readAllBytes(p));
   }
  }}
  int unchanged=0;try(JarOutputStream j=new JarOutputStream(Files.newOutputStream(out,StandardOpenOption.CREATE_NEW))){
   for(String name:entries.keySet()){JarEntry e=new JarEntry(name);e.setTime(times.get(name));j.putNextEntry(e);j.write(patch.getOrDefault(name,entries.get(name)));j.closeEntry();if(!patch.containsKey(name))unchanged++;}
   for(String name:patch.keySet())if(!entries.containsKey(name)){JarEntry e=new JarEntry(name);e.setTime(0);j.putNextEntry(e);j.write(patch.get(name));j.closeEntry();}
  }
  Path donor=out.resolveSibling("hepta032-explicit-unlaunched-donor.jar");
  List<Map<String,Object>> donorEntries=new ArrayList<>();
  try(JarOutputStream j=new JarOutputStream(Files.newOutputStream(donor,StandardOpenOption.CREATE_NEW))){for(String name:patch.keySet()){JarEntry e=new JarEntry(name);e.setTime(0);j.putNextEntry(e);j.write(patch.get(name));j.closeEntry();Map<String,Object> p=new LinkedHashMap<>();p.put("entry",name);p.putAll(pin(patch.get(name)));donorEntries.add(p);}}
  Map<String,Object> r=new LinkedHashMap<>();r.put("schema","hepta.032.explicit-unlaunched-overlay.v1");r.put("passed",true);r.put("actual031",pin(parent));r.put("candidate",pin(Files.readAllBytes(out)));r.put("donor",pin(Files.readAllBytes(donor)));r.put("entries",donorEntries);r.put("classes",deltas);r.put("unchanged_original_entries",unchanged);r.put("unchanged_old_methods",oldUnchanged);r.put("old_methods_modified",oldChanged);r.put("old_class_methods_added",addedMethods);r.put("new_probe_class",mappedAdapter.name);r.put("private_accessor_aliases",usedAccessors);r.put("original_broker_method_bodies_preserved_after_hook_removal",true);r.put("general_policy_classes_unchanged",true);r.put("previous_product_overlays_unchanged",true);r.put("phone_operations",0);r.put("old_phone_owner_resolved",false);
  Files.writeString(proof,json(r)+"\n",StandardOpenOption.CREATE_NEW);System.out.println(json(r));
 }
}
