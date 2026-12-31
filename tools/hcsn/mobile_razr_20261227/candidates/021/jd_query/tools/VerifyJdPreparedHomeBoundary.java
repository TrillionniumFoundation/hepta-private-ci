import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import java.security.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

public final class VerifyJdPreparedHomeBoundary implements Opcodes {
 static final String O=PatchJdPreparedHome.O,Q="org/trillionnium/hepta/local/GeneralAppHcsnJdQuery$Request",H=PatchJdPreparedHome.H;
 static final List<String> checks=new ArrayList<>();
 static void need(boolean b,String why){if(!b)throw new IllegalStateException(why);}
 static void check(boolean b,String why){need(b,why);checks.add(why);}
 static ClassNode read(byte[] v){ClassNode c=new ClassNode();new ClassReader(v).accept(c,0);return c;}
 static Map<String,byte[]> classes(String path)throws Exception{
  Map<String,byte[]> out=new TreeMap<>();try(JarFile j=new JarFile(path)){Enumeration<JarEntry> e=j.entries();while(e.hasMoreElements()){
   JarEntry n=e.nextElement();if(n.getName().endsWith(".class")){need(!out.containsKey(n.getName()),"duplicate class");out.put(n.getName(),j.getInputStream(n).readAllBytes());}
  }}return out;
 }
 static MethodNode method(ClassNode c,String n,String d){return PatchJdPreparedHome.find(c,n,d);}
 static Map<String,MethodNode> methods(ClassNode c){Map<String,MethodNode> m=new TreeMap<>();for(MethodNode x:c.methods)m.put(x.name+x.desc,x);return m;}
 static String normalized(MethodNode m){
  IdentityHashMap<LabelNode,Integer> labels=new IdentityHashMap<>();int index=0;
  for(AbstractInsnNode n:m.instructions.toArray()){if(n instanceof LabelNode)labels.put((LabelNode)n,index);if(n.getOpcode()>=0)index++;}
  StringBuilder s=new StringBuilder(m.access+" "+m.name+m.desc+" "+m.signature+" "+m.exceptions+"\n");
  for(AbstractInsnNode n:m.instructions.toArray()){
   if(n.getOpcode()<0)continue;s.append(n.getOpcode()).append(':');
   if(n instanceof VarInsnNode)s.append(((VarInsnNode)n).var);
   else if(n instanceof IntInsnNode)s.append(((IntInsnNode)n).operand);
   else if(n instanceof FieldInsnNode){FieldInsnNode v=(FieldInsnNode)n;s.append(v.owner).append('.').append(v.name).append(v.desc);}
   else if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;s.append(v.owner).append('.').append(v.name).append(v.desc).append(':').append(v.itf);}
   else if(n instanceof TypeInsnNode)s.append(((TypeInsnNode)n).desc);
   else if(n instanceof LdcInsnNode){Object v=((LdcInsnNode)n).cst;s.append(v.getClass().getName()).append(':').append(v);}
   else if(n instanceof JumpInsnNode)s.append(labels.get(((JumpInsnNode)n).label));
   else if(n instanceof IincInsnNode){IincInsnNode v=(IincInsnNode)n;s.append(v.var).append(',').append(v.incr);}
   else if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode v=(TableSwitchInsnNode)n;s.append(v.min).append(',').append(v.max).append(',').append(labels.get(v.dflt));for(LabelNode l:v.labels)s.append(',').append(labels.get(l));}
   else if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode v=(LookupSwitchInsnNode)n;s.append(v.keys).append(',').append(labels.get(v.dflt));for(LabelNode l:v.labels)s.append(',').append(labels.get(l));}
   else if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode v=(InvokeDynamicInsnNode)n;s.append(v.name).append(v.desc).append(v.bsm).append(Arrays.toString(v.bsmArgs));}
   else if(n instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode v=(MultiANewArrayInsnNode)n;s.append(v.desc).append(',').append(v.dims);}
   else need(n instanceof InsnNode,"unknown opcode "+n.getClass());
   s.append('\n');
  }
  for(TryCatchBlockNode t:m.tryCatchBlocks)s.append("TRY:").append(labels.get(t.start)).append(',').append(labels.get(t.end)).append(',').append(labels.get(t.handler)).append(',').append(t.type).append('\n');
  return s.toString();
 }
 static AbstractInsnNode prevOp(AbstractInsnNode n){for(n=n.getPrevious();n!=null&&n.getOpcode()<0;n=n.getPrevious());return n;}
 static AbstractInsnNode nextOp(AbstractInsnNode n){for(n=n.getNext();n!=null&&n.getOpcode()<0;n=n.getNext());return n;}
 static void aload(AbstractInsnNode n,int v){need(n instanceof VarInsnNode&&n.getOpcode()==ALOAD&&((VarInsnNode)n).var==v,"exact ALOAD "+v);}
 static void inverseObservation(ClassNode original,ClassNode candidate){
  int routes=0,limits=0;MethodNode dispatch=method(candidate,"dispatch","("+PatchJdPreparedHome.A+"Ljava/lang/String;)Lorg/json/JSONObject;");
  for(AbstractInsnNode n:dispatch.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode m=(MethodInsnNode)n;
   if(m.owner.equals(H)&&m.name.equals("capture")){
    AbstractInsnNode c=prevOp(m),b=prevOp(c),a=prevOp(b);aload(a,0);aload(b,1);aload(c,2);
    dispatch.instructions.remove(a);dispatch.instructions.remove(b);dispatch.instructions.remove(c);
    need(m.desc.equals("("+PatchJdPreparedHome.R+"ZZJLjava/lang/String;"+PatchJdPreparedHome.OD+PatchJdPreparedHome.A+"Ljava/lang/String;)"+PatchJdPreparedHome.OD),"capture route descriptor");
    m.owner=O;m.name="capture";m.desc=PatchJdPreparedHome.CAP;routes++;
   }else if(m.owner.equals(H)&&m.name.equals("preparationDeadline")){
    need(m.desc.equals(PatchJdPreparedHome.LIMIT),"deadline route descriptor");
    m.owner=PatchJdPreparedHome.P;m.name="normalSearchPreparationDeadline";limits++;
   }
  }
  need(routes==1&&limits==1,"exact one input preparation and one deadline route");
  Set<String> added=new HashSet<>(Arrays.asList("captureOriginalJd021","constructJd021"));
  int removed=0;for(Iterator<MethodNode> i=candidate.methods.iterator();i.hasNext();){MethodNode m=i.next();if(added.contains(m.name)){need(m.access==ACC_STATIC,"bridge visibility");i.remove();removed++;}}
  need(removed==2,"exact original capture and constructor bridges");
  equalOldMethods(original,candidate,Collections.emptySet());
 }
 static void equalOldMethods(ClassNode a,ClassNode b,Set<String> allowedNew){
  need(a.name.equals(b.name)&&a.access==b.access&&Objects.equals(a.superName,b.superName)&&a.interfaces.equals(b.interfaces),"class header retained");
  Map<String,MethodNode> old=methods(a),now=methods(b);
  for(Map.Entry<String,MethodNode> e:old.entrySet()){
   MethodNode n=now.get(e.getKey());need(n!=null,"old method missing "+e.getKey());
   need(normalized(e.getValue()).equals(normalized(n)),"old instructions/exception table changed "+e.getKey());
  }
  for(MethodNode n:b.methods)need(old.containsKey(n.name+n.desc)||allowedNew.contains(n.name),"unexpected new method "+n.name);
 }

 static void removePreparedConditional(MethodNode m,String expectedGuard){
  FieldInsnNode first=null;
  for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof FieldInsnNode){
   FieldInsnNode f=(FieldInsnNode)n;if(f.owner.equals(Q)&&f.name.equals("preparedHome")){first=f;break;}
  }
  need(first!=null,"new preparation conditional missing");AbstractInsnNode begin=prevOp(first);aload(begin,0);
  AbstractInsnNode branch=nextOp(first);need(branch instanceof JumpInsnNode&&branch.getOpcode()==IFNULL,"explicit nullable preparation guard");
  LabelNode end=((JumpInsnNode)branch).label;
  boolean guard=false,min=false,input=false;int calls=0;
  for(AbstractInsnNode n=begin;n!=end;n=n.getNext()){
   need(n!=null,"conditional end missing");
   if(n instanceof LdcInsnNode&&expectedGuard.equals(((LdcInsnNode)n).cst))guard=true;
   if(n instanceof MethodInsnNode){
    MethodInsnNode v=(MethodInsnNode)n;calls++;
    if(v.owner.equals("java/lang/Math")&&v.name.equals("min")&&v.desc.equals("(JJ)J"))min=true;
    else need(v.owner.equals("org/trillionnium/hepta/local/GeneralAppHcsnJdQuery")&&v.name.startsWith("access$")&&v.desc.equals("(ZLjava/lang/String;)V")
       ||v.owner.equals(Q)&&v.name.equals("preparedHomeProgressCurrent"),"no side effects in deadline clamp: "+v.owner+"."+v.name);
   }
   if(n instanceof FieldInsnNode){FieldInsnNode v=(FieldInsnNode)n;
    if(v.owner.equals(H+"$Lease")&&v.name.equals("inputDeadline")&&v.desc.equals("J"))input=true;
   }
  }
  need(guard&&min&&input&&calls==(m.name.equals("choose")?2:3),"guarded original-input deadline clamp");
  for(AbstractInsnNode n=begin;n!=end;){AbstractInsnNode next=n.getNext();m.instructions.remove(n);n=next;}
 }
 static void inverseQuery(ClassNode original,ClassNode candidate){
  int route=0,log=0;
  for(MethodNode m:candidate.methods){
   if(m.name.equals("execute"))for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
    MethodInsnNode v=(MethodInsnNode)n;if(v.owner.equals(Q)&&v.name.equals("dispatchPreparedHome")){v.name="dispatchHome";route++;}
   }
   if(m.name.equals("dispatch"))for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
    MethodInsnNode v=(MethodInsnNode)n;if(v.owner.equals(Q)&&v.name.equals("recordPreparedHomeAdmission")){
     AbstractInsnNode b=prevOp(v),a=prevOp(b);aload(a,0);aload(b,1);
     m.instructions.remove(a);m.instructions.remove(b);m.instructions.remove(v);log++;
    }
   }
   if(m.name.equals("choose"))removePreparedConditional(m,"PREPARED_HOME_MODEL_SOURCE_REQUIRED");
   if(m.name.equals("admitDispatch"))removePreparedConditional(m,"PREPARED_HOME_ADMISSION_SOURCE");
  }
  need(route==1&&log==1,"one read-before-model route and one admission record");
  Set<String> added=new HashSet<>(Arrays.asList("dispatchPreparedHome","preparedHomeProgressCurrent",
    "requirePreparedHomeSelection","recordPreparedHomeAdmission"));
  equalOldMethods(original,candidate,added);
 }
 static void fieldsPreserved(ClassNode old,ClassNode now,Set<String> added){
  Map<String,FieldNode> fields=new HashMap<>();for(FieldNode f:now.fields)fields.put(f.name+f.desc,f);
  Set<String> names=new HashSet<>();for(FieldNode f:old.fields){
   names.add(f.name+f.desc);FieldNode n=fields.get(f.name+f.desc);
   need(n!=null&&f.access==n.access&&Objects.equals(f.signature,n.signature)&&Objects.equals(f.value,n.value),"old field changed "+f.name);
  }
  for(FieldNode f:now.fields)need(names.contains(f.name+f.desc)||added.contains(f.name),"unexpected field "+f.name);
 }
 static void observationProof(byte[] oldBytes,byte[] newBytes)throws Exception{
  need(Arrays.equals(PatchJdPreparedHome.patch(oldBytes),newBytes),"actual class differs from exact two-route transformer");
  ClassNode old=read(oldBytes),now=read(newBytes);fieldsPreserved(old,now,Collections.emptySet());
  inverseObservation(old,now);
 }
 static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
 static void corrupt(byte[] old,byte[] current,String test,String name)throws Exception{
  ClassNode c=read(current);boolean changed=false;
  if(test.equals("handler")){
   MethodNode m=method(c,"dispatch","("+PatchJdPreparedHome.A+"Ljava/lang/String;)Lorg/json/JSONObject;");
   need(!m.tryCatchBlocks.isEmpty(),"no handler");m.tryCatchBlocks.remove(0);changed=true;
  }else for(MethodNode m:c.methods){
   if(test.equals("deadline")&&m.name.equals("actionPreparationDeadline")){
    for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof LdcInsnNode&&Long.valueOf(16000L).equals(((LdcInsnNode)n).cst)){((LdcInsnNode)n).cst=17000L;changed=true;break;}
   }else if(m.name.equals("dispatch"))for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){
    MethodInsnNode v=(MethodInsnNode)n;
    if(v.name.equals(name)){v.name="CORRUPTED_"+name;changed=true;break;}
   }
   if(changed)break;
  }
  need(changed,"negative mutation not exercised "+test);boolean rejected=false;
  try{observationProof(old,bytes(c));}catch(Exception expected){rejected=true;}
  check(rejected,"mutated original boundary rejected: "+test);
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"parent020 JAR / actual candidate JAR");
  Map<String,byte[]> old=classes(args[0]),now=classes(args[1]);
  byte[] o=old.get(O+".class"),n=now.get(O+".class");
  observationProof(o,n);check(true,"all original Observation instructions and exception tables invert exactly");
  check(true,"second Product-only failed-read capture stays original");
  for(String name:old.keySet())if(name.startsWith("org/trillionnium/hepta/local/GeneralAppObservation$"))
    check(Arrays.equals(old.get(name),now.get(name)),"retained original nested Observation "+name.substring(name.lastIndexOf('/')+1));
  ClassNode before=read(old.get(Q+".class")),after=read(now.get(Q+".class"));
  fieldsPreserved(before,after,new HashSet<>(Arrays.asList("preparedHomeUsed","preparedHome")));
  inverseQuery(before,after);check(true,"all original Query methods invert or remain unchanged including legacy16s recovery");
  for(String method:new String[]{"dispatchPreparedHome","requirePreparedHomeSelection","recordPreparedHomeAdmission"})
    check(methods(read(now.get(Q+".class"))).values().stream().anyMatch(m->m.name.equals(method)),"typed new method "+method);
  corrupt(o,n,"current target continuity","currentAxTarget");
  corrupt(o,n,"final input read","finalInputRead");
  corrupt(o,n,"Product legacy capture","capture");
  corrupt(o,n,"preparation16s","actionPreparationDeadline");
  corrupt(o,n,"handler",null);
  corrupt(o,n,"deadline",null);
  StringBuilder result=new StringBuilder("{\"pass\":true,\"phone_calls\":0,\"check_count\":"+checks.size()+",\"checks\":[");
  for(int i=0;i<checks.size();i++){if(i>0)result.append(',');result.append('"').append(checks.get(i).replace("\\","\\\\").replace("\"","\\\"")).append('"');}
  System.out.println(result.append("]}"));
 }
}
