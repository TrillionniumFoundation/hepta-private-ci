import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Host-only, exact-029 method overlay. No compiled outer stub is packaged. */
public final class ApplyMonitorCompletionOverlay implements Opcodes {
  static final String P="org/trillionnium/hepta/background/";
  static final String BROKER=P+"BackgroundDisplayBroker",MONITOR=P+"ProfileTaskPolicy$MonitorRead";
  static final String AUDIT=BROKER+"$PublicPolicyFailureAudit",TICKET=P+"GeneralMonitorRequestCompletion";
  static final String FIELD="generalMonitorRequestCompletion";
  static Path diagnosticDirectory;
  static final List<Map<String,Object>> frameMetadata=new ArrayList<>();
  static final String ACTUAL="92da1ebad495f51325fa10a629474bb04abfd85e753b7ebf16d75eca12885183";
  static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
  static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
  static ClassNode read(byte[] b){ClassNode n=new ClassNode(ASM7);new ClassReader(b).accept(n,0);return n;}
  static MethodNode method(ClassNode c,String name,String desc){MethodNode found=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(found==null,"ambiguous "+name);found=m;}need(found!=null,"missing "+c.name+"."+name);return found;}
  static MethodNode copy(MethodNode m){MethodNode n=new MethodNode(ASM7,m.access,m.name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
  static String semantic(MethodNode m){ClassNode n=new ClassNode(ASM7);n.version=V1_8;n.access=ACC_PUBLIC;n.name="Holder";n.superName="java/lang/Object";n.methods.add(copy(m));ClassWriter w=new ClassWriter(0);n.accept(w);ClassNode stripped=new ClassNode(ASM7);new ClassReader(w.toByteArray()).accept(stripped,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);Textifier p=new Textifier();stripped.methods.get(0).accept(new TraceMethodVisitor(p));StringWriter s=new StringWriter();p.print(new PrintWriter(s));return m.access+"\n"+m.desc+"\n"+s;}
  static String instructionSemantic(MethodNode m){MethodNode n=copy(m);n.maxStack=0;n.maxLocals=0;return semantic(n);}
  static void same(ClassNode a,ClassNode b,String n,String d){need(semantic(method(a,n,d)).equals(semantic(method(b,n,d))),"actual baseline method differs: "+a.name+"."+n);}
  static void replace(ClassNode a,ClassNode b,String n){MethodNode old=method(a,n,null);a.methods.set(a.methods.indexOf(old),copy(method(b,n,old.desc)));}
  static void addMethod(ClassNode a,MethodNode m){for(MethodNode x:a.methods)need(!x.name.equals(m.name)||!x.desc.equals(m.desc),"existing new method");a.methods.add(copy(m));}
  static void addFields(ClassNode a,ClassNode donor,String... names){for(String name:names){FieldNode f=null;for(FieldNode x:donor.fields)if(x.name.equals(name))f=x;need(f!=null,"missing new field "+name);for(FieldNode x:a.fields)need(!x.name.equals(name),"existing new field "+name);a.fields.add(new FieldNode(f.access,f.name,f.desc,f.signature,f.value));}}
  static AbstractInsnNode prev(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
  static AbstractInsnNode next(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
  static void selfField(InsnList n,String field,String desc){n.add(new VarInsnNode(ALOAD,0));n.add(new FieldInsnNode(GETFIELD,BROKER,field,desc));}
  static void now(InsnList n){n.add(new MethodInsnNode(INVOKESTATIC,"android/os/SystemClock","elapsedRealtime","()J",false));}
  static void retired(InsnList n){selfField(n,"closing","Ljava/util/concurrent/atomic/AtomicBoolean;");n.add(new MethodInsnNode(INVOKEVIRTUAL,"java/util/concurrent/atomic/AtomicBoolean","get","()Z",false));selfField(n,"publicAdmissionRetired","Ljava/util/concurrent/atomic/AtomicBoolean;");n.add(new MethodInsnNode(INVOKEVIRTUAL,"java/util/concurrent/atomic/AtomicBoolean","get","()Z",false));n.add(new InsnNode(IOR));}
  static List<AbstractInsnNode> originalNodes(MethodNode m){return Arrays.asList(m.instructions.toArray());}
  static void originalInstructionsPreserved(MethodNode m,List<AbstractInsnNode> original){Set<AbstractInsnNode> keep=Collections.newSetFromMap(new IdentityHashMap<>());keep.addAll(original);List<AbstractInsnNode> current=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(keep.contains(n))current.add(n);need(current.equals(original),"original instruction order changed");}

  static Map<String,Object> weaveBroker(ClassNode c){
    for(FieldNode f:c.fields)need(!f.name.equals(FIELD),"ticket field already present");
    c.fields.add(new FieldNode(ACC_PRIVATE|ACC_VOLATILE,FIELD,"L"+TICKET+";",null,null));
    MethodNode listen=method(c,"listen","()V");List<AbstractInsnNode> saved=originalNodes(listen);
    int authenticationSites=0,finallySites=0;
    for(AbstractInsnNode n:listen.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode call=(MethodInsnNode)n;
      if(call.owner.equals(P+"BrokerProtocol$Request")&&call.name.equals("authenticate")){
        need(call.desc.equals("(L"+P+"BrokerProtocol$Config;I)V"),"authentication ABI changed");
        AbstractInsnNode uid=prev(call),cfg=prev(uid),owner=prev(cfg),request=prev(owner);
        need(uid instanceof VarInsnNode&&uid.getOpcode()==ILOAD&&((VarInsnNode)uid).var==5,"peer uid local changed");
        need(cfg instanceof FieldInsnNode&&((FieldInsnNode)cfg).owner.equals(BROKER)&&((FieldInsnNode)cfg).name.equals("config"),"config load changed");
        need(owner instanceof VarInsnNode&&owner.getOpcode()==ALOAD&&((VarInsnNode)owner).var==0,"config receiver changed");
        need(request instanceof VarInsnNode&&request.getOpcode()==ALOAD&&((VarInsnNode)request).var==3,"request local changed");
        InsnList add=new InsnList();add.add(new VarInsnNode(ALOAD,0));add.add(new VarInsnNode(ALOAD,0));add.add(new VarInsnNode(ALOAD,1));
        selfField(add,"config","L"+P+"BrokerProtocol$Config;");add.add(new VarInsnNode(ALOAD,3));add.add(new VarInsnNode(ILOAD,5));selfField(add,"expires","J");now(add);
        add.add(new MethodInsnNode(INVOKESTATIC,TICKET,"authenticated","(Ljava/lang/Object;Ljava/lang/Object;L"+P+"BrokerProtocol$Config;L"+P+"BrokerProtocol$Request;IJJ)L"+TICKET+";",false));
        add.add(new FieldInsnNode(PUTFIELD,BROKER,FIELD,"L"+TICKET+";"));listen.instructions.insert(call,add);authenticationSites++;
      }
      if(call.owner.equals(P+"GeneralAppWindowRpcTiming")&&call.name.equals("finishRequest")){
        need(call.desc.equals("(Z)V"),"finishRequest ABI changed");AbstractInsnNode written=prev(call);need(written instanceof VarInsnNode&&written.getOpcode()==ILOAD&&((VarInsnNode)written).var==2,"response-written local changed");
        InsnList add=new InsnList();selfField(add,FIELD,"L"+TICKET+";");add.add(new VarInsnNode(ALOAD,0));add.add(new VarInsnNode(ALOAD,1));add.add(new VarInsnNode(ILOAD,2));selfField(add,"requestDeadline","J");now(add);retired(add);
        add.add(new MethodInsnNode(INVOKESTATIC,TICKET,"finish","(L"+TICKET+";Ljava/lang/Object;Ljava/lang/Object;ZJJZ)V",false));listen.instructions.insert(call,add);finallySites++;
      }
    }
    need(authenticationSites==1&&finallySites==4,"exact original listen sites required");originalInstructionsPreserved(listen,saved);
    MethodNode monitor=method(c,"requireUnlockedRead","(Z)V");List<AbstractInsnNode> monitorSaved=originalNodes(monitor);
    int snapshotLocal=monitor.maxLocals;monitor.maxLocals++;
    InsnList snapshot=new InsnList();selfField(snapshot,FIELD,"L"+TICKET+";");snapshot.add(new VarInsnNode(ASTORE,snapshotLocal));monitor.instructions.insert(snapshot);
    int bindings=0;
    for(AbstractInsnNode n:monitor.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode call=(MethodInsnNode)n;
      if(call.owner.equals(MONITOR)&&call.name.equals("<init>")&&call.desc.equals("(JJJJZ)V")){
        AbstractInsnNode store=next(call);need(store instanceof VarInsnNode&&store.getOpcode()==ASTORE&&((VarInsnNode)store).var==3,"monitor common local changed");
        InsnList add=new InsnList();add.add(new VarInsnNode(ALOAD,3));add.add(new VarInsnNode(ALOAD,0));add.add(new VarInsnNode(ALOAD,snapshotLocal));add.add(new MethodInsnNode(INVOKEVIRTUAL,MONITOR,"bindRequestCompletion","(Ljava/lang/Object;L"+TICKET+";)V",false));monitor.instructions.insert(store,add);bindings++;
      }
    }
    need(bindings==1,"single completed monitor construction required");
    TryCatchBlockNode caught=null;for(TryCatchBlockNode t:monitor.tryCatchBlocks)if("java/lang/Exception".equals(t.type)){need(caught==null,"ambiguous policy catch");caught=t;}need(caught!=null,"policy exception catch missing");
    AbstractInsnNode stored=next(caught.handler);need(stored instanceof VarInsnNode&&stored.getOpcode()==ASTORE&&((VarInsnNode)stored).var==4,"policy exception local changed");
    LabelNode originalFailure=new LabelNode();InsnList discard=new InsnList();
    discard.add(new VarInsnNode(ILOAD,1));discard.add(new JumpInsnNode(IFEQ,originalFailure));
    discard.add(new VarInsnNode(ALOAD,3));discard.add(new JumpInsnNode(IFNULL,originalFailure));
    discard.add(new VarInsnNode(ALOAD,3));discard.add(new VarInsnNode(ALOAD,4));discard.add(new VarInsnNode(ALOAD,0));selfField(discard,FIELD,"L"+TICKET+";");now(discard);selfField(discard,"expires","J");selfField(discard,"requestDeadline","J");retired(discard);
    discard.add(new MethodInsnNode(INVOKEVIRTUAL,MONITOR,"discardCompletedRequestDeadline","(Ljava/lang/Exception;Ljava/lang/Object;L"+TICKET+";JJJZ)Z",false));discard.add(new JumpInsnNode(IFEQ,originalFailure));
    selfField(discard,"publicPolicyFailures","L"+AUDIT+";");discard.add(new VarInsnNode(ALOAD,3));discard.add(new MethodInsnNode(INVOKEVIRTUAL,MONITOR,"evidence","()Ljava/util/Map;",false));discard.add(new MethodInsnNode(INVOKEVIRTUAL,AUDIT,"recordCompletedRequestMonitorDiscard","(Ljava/util/Map;)V",false));discard.add(new InsnNode(RETURN));discard.add(originalFailure);
    monitor.instructions.insert(stored,discard);originalInstructionsPreserved(monitor,monitorSaved);
    Map<String,Object> p=new LinkedHashMap<>();p.put("authentication_sites",authenticationSites);p.put("original_socket_finally_sites",finallySites);p.put("monitor_snapshot_before_request_deadline_read",true);p.put("monitor_bindings",bindings);p.put("original_instructions_preserved_in_order",true);p.put("last_successful_check_write_unchanged",true);p.put("request_and_lease_deadlines_unchanged",true);return p;
  }

  static void frameOnly(ClassNode target,Set<String> selected,ClassLoader loader){
    ClassNode work=new ClassNode(ASM7);work.version=target.version;work.access=target.access;work.name=target.name;work.superName=target.superName;work.interfaces=new ArrayList<>(target.interfaces);work.fields=new ArrayList<>(target.fields);
    for(MethodNode m:target.methods)if(selected.contains(m.name+m.desc))work.methods.add(copy(m));
    ClassWriter writer=new ClassWriter(ClassWriter.COMPUTE_FRAMES|ClassWriter.COMPUTE_MAXS){
      @Override protected String getCommonSuperClass(String a,String b){try{Class<?> x=Class.forName(a.replace('/','.'),false,loader),y=Class.forName(b.replace('/','.'),false,loader);if(x.isAssignableFrom(y))return a;if(y.isAssignableFrom(x))return b;if(x.isInterface()||y.isInterface())return "java/lang/Object";do{x=x.getSuperclass();}while(!x.isAssignableFrom(y));return x.getName().replace('.','/');}catch(Exception e){throw new IllegalStateException("unresolved frame hierarchy "+a+" / "+b,e);}}
    };work.accept(writer);ClassNode framed=read(writer.toByteArray());for(MethodNode m:framed.methods){MethodNode old=method(target,m.name,m.desc);if(!instructionSemantic(old).equals(instructionSemantic(m))){try{Files.writeString(diagnosticDirectory.resolve("FRAME-BEFORE-"+m.name+".txt"),semantic(old));Files.writeString(diagnosticDirectory.resolve("FRAME-AFTER-"+m.name+".txt"),semantic(m));}catch(IOException x){throw new IllegalStateException(x);}throw new IllegalStateException("frame recomputation changed instructions: "+m.name);}Map<String,Object> metadata=new LinkedHashMap<>();metadata.put("method",m.name+m.desc);metadata.put("before_max_stack",old.maxStack);metadata.put("after_max_stack",m.maxStack);metadata.put("before_max_locals",old.maxLocals);metadata.put("after_max_locals",m.maxLocals);metadata.put("instructions_unchanged",true);frameMetadata.add(metadata);target.methods.set(target.methods.indexOf(old),m);}
  }
  static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
  static String json(Object v){if(v==null)return "null";if(v instanceof Boolean||v instanceof Number)return v.toString();if(v instanceof Map){List<String> out=new ArrayList<>();for(Object k:((Map<?,?>)v).keySet())out.add(json(k.toString())+":"+json(((Map<?,?>)v).get(k)));return "{"+String.join(",",out)+"}";}if(v instanceof Collection){List<String> out=new ArrayList<>();for(Object x:(Collection<?>)v)out.add(json(x));return "["+String.join(",",out)+"]";}return "\""+v.toString().replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n").replace("\r","\\r")+"\"";}
  static Map<String,Object> pin(byte[] b)throws Exception{Map<String,Object> p=new LinkedHashMap<>();p.put("bytes",b.length);p.put("sha256",sha(b));return p;}
  public static void main(String[] args)throws Exception{
    need(args.length==8,"actual.jar baseline-dir candidate-dir audit-baseline-dir audit-candidate-dir android.jar output.jar proof.json");
    Path output=Path.of(args[6]),proofPath=Path.of(args[7]);diagnosticDirectory=output.getParent();need(!Files.exists(output)&&!Files.exists(proofPath),"fresh artifacts required");
    byte[] actualBytes=Files.readAllBytes(Path.of(args[0]));need(sha(actualBytes).equals(ACTUAL),"actual029 JAR changed");
    Map<String,byte[]> originals=new LinkedHashMap<>();Map<String,Long> times=new LinkedHashMap<>();try(JarFile jar=new JarFile(args[0])){Enumeration<JarEntry> es=jar.entries();while(es.hasMoreElements()){JarEntry e=es.nextElement();need(!originals.containsKey(e.getName()),"duplicate JAR entry");originals.put(e.getName(),jar.getInputStream(e).readAllBytes());times.put(e.getName(),e.getTime());}}
    Map<String,byte[]> patches=new LinkedHashMap<>();Map<String,Set<String>> allowed=new LinkedHashMap<>();
    ClassNode m=read(originals.get(MONITOR+".class")),mb=read(Files.readAllBytes(Path.of(args[1],MONITOR+".class"))),mc=read(Files.readAllBytes(Path.of(args[2],MONITOR+".class")));
    for(MethodNode old:m.methods)same(m,mb,old.name,old.desc);
    addFields(m,mc,"exactDeadlineFailure","originalCompletion","completionOwner","completedRequestDiscarded");replace(m,mc,"requireFresh");replace(m,mc,"evidence");addMethod(m,method(mc,"bindRequestCompletion",null));addMethod(m,method(mc,"discardCompletedRequestDeadline",null));
    allowed.put(MONITOR,new LinkedHashSet<>(Arrays.asList("requireFresh(JJJZ)V","evidence()Ljava/util/Map;")));patches.put(MONITOR+".class",bytes(m));
    ClassNode a=read(originals.get(AUDIT+".class")),ab=read(Files.readAllBytes(Path.of(args[3],AUDIT+".class"))),ac=read(Files.readAllBytes(Path.of(args[4],AUDIT+".class")));
    same(a,ab,"evidence",null);addFields(a,ac,"completedRequestMonitorDiscards","lastCompletedRequestMonitorDiscard");replace(a,ac,"evidence");addMethod(a,method(ac,"recordCompletedRequestMonitorDiscard",null));allowed.put(AUDIT,new LinkedHashSet<>(Arrays.asList("evidence()Ljava/util/Map;")));patches.put(AUDIT+".class",bytes(a));
    ClassNode broker=read(originals.get(BROKER+".class"));Map<String,Object> weave=weaveBroker(broker);
    URL[] urls={Path.of(args[0]).toUri().toURL(),Path.of(args[5]).toUri().toURL(),Path.of(args[2]).toUri().toURL()};try(URLClassLoader loader=new URLClassLoader(urls,ClassLoader.getPlatformClassLoader())){frameOnly(broker,new LinkedHashSet<>(Arrays.asList("listen()V","requireUnlockedRead(Z)V")),loader);}
    allowed.put(BROKER,new LinkedHashSet<>(Arrays.asList("listen()V","requireUnlockedRead(Z)V")));patches.put(BROKER+".class",bytes(broker));
    need(!originals.containsKey(TICKET+".class"),"ticket already existed");patches.put(TICKET+".class",Files.readAllBytes(Path.of(args[2],TICKET+".class")));
    List<Map<String,Object>> changed=new ArrayList<>();int retainedMethods=0;for(String cls:allowed.keySet()){
      ClassNode old=read(originals.get(cls+".class")),fresh=read(patches.get(cls+".class"));
      for(MethodNode before:old.methods){MethodNode after=method(fresh,before.name,before.desc);boolean equal=semantic(before).equals(semantic(after));String id=before.name+before.desc;if(!equal)need(allowed.get(cls).contains(id),"unexpected method delta "+cls+"."+id);else retainedMethods++;}
      Map<String,Object> item=new LinkedHashMap<>();item.put("entry",cls+".class");item.put("before",pin(originals.get(cls+".class")));item.put("after",pin(patches.get(cls+".class")));item.put("modified_existing_methods",allowed.get(cls));changed.add(item);
    }
    int unchanged=0;try(JarOutputStream out=new JarOutputStream(Files.newOutputStream(output,StandardOpenOption.CREATE_NEW))){for(String name:originals.keySet()){byte[] b=patches.getOrDefault(name,originals.get(name));if(!patches.containsKey(name))unchanged++;JarEntry e=new JarEntry(name);e.setTime(times.get(name));out.putNextEntry(e);out.write(b);out.closeEntry();}JarEntry e=new JarEntry(TICKET+".class");e.setTime(0);out.putNextEntry(e);out.write(patches.get(TICKET+".class"));out.closeEntry();}
    Path donor=output.resolveSibling("hepta030-monitor-completion-four-classes.jar");need(!Files.exists(donor),"fresh donor");try(JarOutputStream out=new JarOutputStream(Files.newOutputStream(donor,StandardOpenOption.CREATE_NEW))){for(String name:patches.keySet()){JarEntry e=new JarEntry(name);e.setTime(0);out.putNextEntry(e);out.write(patches.get(name));out.closeEntry();}}
    Map<String,Object> proof=new LinkedHashMap<>();proof.put("schema","hepta.030.monitor-completion-method-overlay.v1");proof.put("passed",true);proof.put("actual029",pin(actualBytes));proof.put("candidate",pin(Files.readAllBytes(output)));proof.put("donor",pin(Files.readAllBytes(donor)));proof.put("modified_classes",changed);proof.put("new_class",TICKET+".class");proof.put("new_class_pin",pin(patches.get(TICKET+".class")));proof.put("unchanged_original_entries",unchanged);proof.put("unchanged_old_methods_in_changed_classes",retainedMethods);proof.put("weave",weave);proof.put("recomputed_frame_metadata",frameMetadata);proof.put("scope_and_gate_class_bytes_unchanged",true);proof.put("constructor_deadlines_unchanged",true);proof.put("old029_async_fix_and_main028_bytes_preserved",true);proof.put("phone_operations",0);proof.put("business_goal_verified",false);
    Files.writeString(proofPath,json(proof)+"\n",StandardOpenOption.CREATE_NEW);System.out.println(json(proof));
  }
}
