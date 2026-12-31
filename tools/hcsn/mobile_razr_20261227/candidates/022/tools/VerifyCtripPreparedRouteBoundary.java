import java.util.*;
import java.util.jar.*;
import java.nio.file.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
public final class VerifyCtripPreparedRouteBoundary implements Opcodes {
 static final String O=PatchCtripPreparedRoute.O,H=PatchCtripPreparedRoute.H,OLD=PatchCtripPreparedRoute.OLD;
 static final String Q="org/trillionnium/hepta/local/GeneralAppHcsnSearchProposal$Request";
 static final String RUN="org/trillionnium/hepta/local/GeneralAppSession$Run";
 static final List<String> checks=new ArrayList<>();
 static void need(boolean b,String why){if(!b)throw new IllegalStateException(why);}
 static void check(boolean b,String why){need(b,why);checks.add(why);}
 static ClassNode read(byte[] b){ClassNode c=new ClassNode();new ClassReader(b).accept(c,0);return c;}
 static Map<String,byte[]> classes(String p)throws Exception{
  Map<String,byte[]> out=new TreeMap<>();try(JarFile j=new JarFile(p)){Enumeration<JarEntry> e=j.entries();while(e.hasMoreElements()){
   JarEntry n=e.nextElement();if(n.getName().endsWith(".class")){need(!out.containsKey(n.getName()),"duplicate");out.put(n.getName(),j.getInputStream(n).readAllBytes());}
  }}return out;
 }
 static Map<String,MethodNode> methods(ClassNode c){Map<String,MethodNode> x=new TreeMap<>();for(MethodNode m:c.methods)x.put(m.name+m.desc,m);return x;}
 static MethodNode named(ClassNode c,String name){MethodNode got=null;for(MethodNode m:c.methods)if(m.name.equals(name)){need(got==null,"overload "+name);got=m;}need(got!=null,"missing "+name);return got;}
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
 static void aload(AbstractInsnNode n,int v){need(n instanceof VarInsnNode&&n.getOpcode()==ALOAD&&((VarInsnNode)n).var==v,"ALOAD "+v);}
 static void remove(MethodNode m,AbstractInsnNode start,AbstractInsnNode end){
  for(AbstractInsnNode n=start;n!=end;){need(n!=null,"missing end");AbstractInsnNode next=n.getNext();m.instructions.remove(n);n=next;}
 }
 static void fields(ClassNode old,ClassNode now,Set<String> added){
  Map<String,FieldNode> fs=new TreeMap<>();for(FieldNode f:now.fields)fs.put(f.name+f.desc,f);
  Set<String> seen=new HashSet<>();
  for(FieldNode f:old.fields){FieldNode n=fs.get(f.name+f.desc);need(n!=null&&n.access==f.access&&Objects.equals(n.signature,f.signature)&&Objects.equals(n.value,f.value),"field "+f.name);seen.add(f.name+f.desc);}
  for(FieldNode f:now.fields)need(seen.contains(f.name+f.desc)||added.contains(f.name),"unlisted new field "+f.name);
 }
 static void sameOld(ClassNode old,ClassNode now,Set<String> changed,Set<String> added){
  need(old.name.equals(now.name)&&old.access==now.access&&Objects.equals(old.superName,now.superName)&&old.interfaces.equals(now.interfaces),"header retained");
  Map<String,MethodNode> ns=methods(now),os=methods(old);
  for(MethodNode m:old.methods){MethodNode n=ns.get(m.name+m.desc);need(n!=null,"removed "+m.name);
   if(!changed.contains(m.name)){need(normalized(m).equals(normalized(n))&&m.maxStack==n.maxStack&&m.maxLocals==n.maxLocals,"method changed "+old.name+"."+m.name);checks.add("retained method "+old.name+"."+m.name+m.desc);}
  }
  for(MethodNode n:now.methods)need(os.containsKey(n.name+n.desc)||added.contains(n.name),"unexpected method "+n.name);
 }
 static int calls(MethodNode m,String owner,String name){int k=0;for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;if((owner==null||v.owner.equals(owner))&&v.name.equals(name))k++;}return k;}
 static int at(MethodNode m,String owner,String name){int k=0;for(AbstractInsnNode n:m.instructions.toArray()){if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;if(v.owner.equals(owner)&&v.name.equals(name))return k;}if(n.getOpcode()>=0)k++;}return -1;}
 static Set<String> guards(MethodNode m){Set<String> x=new TreeSet<>();for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof LdcInsnNode&&((LdcInsnNode)n).cst instanceof String)x.add((String)((LdcInsnNode)n).cst);return x;}
 static void inverseChoose(MethodNode m){
  FieldInsnNode first=null;for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;if(f.owner.equals(Q)&&f.name.equals("routedPreparation")){first=f;break;}}
  need(first!=null,"prepare clamp missing");AbstractInsnNode start=prevOp(first);aload(start,0);
  AbstractInsnNode branch=nextOp(first);need(branch instanceof JumpInsnNode&&branch.getOpcode()==IFNULL,"nullable prepared branch");LabelNode end=((JumpInsnNode)branch).label;
  boolean gate=false,minimum=false,prepared=false,live=false;
  for(AbstractInsnNode n=start;n!=end;n=n.getNext()){
   need(n!=null,"clamp end");
   if(n instanceof LdcInsnNode&&"PREPARED_ROUTE_MODEL_SOURCE_REQUIRED".equals(((LdcInsnNode)n).cst))gate=true;
   if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;
    if(v.owner.equals("java/lang/Math")&&v.name.equals("min")&&v.desc.equals("(JJ)J"))minimum=true;
    if(v.owner.equals(H+"$Lease")&&v.name.equals("prepared"))prepared=true;
    if(v.owner.equals(H)&&v.name.equals("live"))live=true;
   }
  }
  need(gate&&minimum&&prepared&&live,"current live original-deadline clamp");remove(m,start,end);
 }
 static void inverseDispatch(MethodNode m){
  FieldInsnNode first=null,last=null;
  for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof FieldInsnNode){
   FieldInsnNode f=(FieldInsnNode)n;if(first==null&&f.owner.equals(Q)&&f.name.equals("routedPreparation"))first=f;
   if(first!=null&&f.owner.equals(RUN)&&f.name.equals("modelRounds")&&f.getOpcode()==GETFIELD){last=f;break;}
  }
  need(first!=null&&last!=null,"one added selection binding");AbstractInsnNode start=prevOp(first);aload(start,0);
  AbstractInsnNode dup=prevOp(last);need(dup.getOpcode()==DUP,"original counter duplication");
  AbstractInsnNode run=prevOp(dup);need(run instanceof FieldInsnNode&&((FieldInsnNode)run).owner.equals(Q)&&((FieldInsnNode)run).name.equals("run"),"original run");
  AbstractInsnNode end=prevOp(run);aload(end,0);
  int selected=0;boolean guard=false;
  for(AbstractInsnNode n=start;n!=end;n=n.getNext()){
   need(n!=null,"selection end");if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;if(v.owner.equals(H)&&v.name.equals("select"))selected++;}
   if(n instanceof LdcInsnNode&&"PREPARED_ROUTE_BEFORE_DISPATCH_REQUIRED".equals(((LdcInsnNode)n).cst))guard=true;
  }
  need(selected==1&&guard,"single typed live binding");remove(m,start,end);
 }
 static void observation(byte[] oldb,byte[] nowb)throws Exception{
  need(Arrays.equals(PatchCtripPreparedRoute.patch(oldb),nowb),"exact two-owner Observation transformer");
  ClassNode old=read(oldb),now=read(nowb);fields(old,now,Collections.emptySet());
  MethodNode d=named(now,"dispatch");int a=0,b=0;
  for(AbstractInsnNode n:d.instructions.toArray())if(n instanceof MethodInsnNode){
   MethodInsnNode v=(MethodInsnNode)n;
   if(v.owner.equals(H)&&v.name.equals("capture")){need(v.desc.equals(PatchCtripPreparedRoute.CAP),"same capture descriptor");v.owner=OLD;a++;}
   else if(v.owner.equals(H)&&v.name.equals("preparationDeadline")){need(v.desc.equals(PatchCtripPreparedRoute.LIMIT),"same deadline descriptor");v.owner=OLD;b++;}
  }
  need(a==1&&b==1,"two inversions");sameOld(old,now,Collections.emptySet(),Collections.emptySet());
 }
 static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
 static void corruptObservation(byte[] old,byte[] now,String target)throws Exception{
  ClassNode c=read(now);boolean changed=false;
  if(target.equals("handler")){MethodNode m=named(c,"dispatch");need(!m.tryCatchBlocks.isEmpty(),"handlers");m.tryCatchBlocks.remove(0);changed=true;}
  else if(target.equals("deadline")){for(AbstractInsnNode n:named(c,"actionPreparationDeadline").instructions.toArray())if(n instanceof LdcInsnNode&&Long.valueOf(16000).equals(((LdcInsnNode)n).cst)){((LdcInsnNode)n).cst=17000L;changed=true;break;}}
  else for(AbstractInsnNode n:named(c,"dispatch").instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;if(v.name.equals(target)){v.name="CORRUPTED_"+target;changed=true;break;}}
  need(changed,"negative exercised "+target);boolean denied=false;try{observation(old,bytes(c));}catch(Exception e){denied=true;}
  check(denied,"reject mutated original "+target);
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"parent021 / actual final JAR");Map<String,byte[]> old=classes(args[0]),now=classes(args[1]);
  observation(old.get(O+".class"),now.get(O+".class"));
  for(String n:old.keySet())if(n.startsWith(O+"$")||n.startsWith(OLD)||n.startsWith("org/trillionnium/hepta/local/GeneralAppHcsnJdQuery"))
   check(Arrays.equals(old.get(n),now.get(n)),"original JD/nested Observation bytes "+n);
  ClassNode before=read(old.get(Q+".class")),after=read(now.get(Q+".class"));
  fields(before,after,new HashSet<>(Arrays.asList("routedPreparation")));
  Set<String> changed=new HashSet<>(Arrays.asList("prepareFlightForm","choose","dispatchRoute","recoverUnclaimedHomeRead"));
  Set<String> added=new HashSet<>(Arrays.asList("prepareRoutedInput","retireRoutedPreparation","preparedRoutedProgressCurrent","requirePreparedRoutedSelection"));
  sameOld(before,after,changed,added);
  ClassNode inverse=read(now.get(Q+".class"));inverseChoose(named(inverse,"choose"));inverseDispatch(named(inverse,"dispatchRoute"));
  for(String n:new String[]{"choose","dispatchRoute"}){
   check(normalized(named(before,n)).equals(normalized(named(inverse,n))),"all original "+n+" instructions and handlers invert exactly");
  }
  for(String n:old.keySet())if(n.startsWith("org/trillionnium/hepta/local/GeneralAppHcsnSearchProposal")&&!n.equals(Q+".class")){
   ClassNode a=read(old.get(n)),b=read(now.get(n));fields(a,b,Collections.emptySet());sameOld(a,b,Collections.emptySet(),Collections.emptySet());
  }
  for(String n:new String[]{"prepareFlightForm","recoverUnclaimedHomeRead"}){
   check(guards(named(after,n)).containsAll(guards(named(before,n))),"all original finite route/recovery guards retained "+n);
  }
  MethodNode prep=named(after,"prepareRoutedInput"),flow=named(after,"prepareFlightForm"),dispatch=named(after,"dispatchRoute"),guard=named(after,"requirePreparedRoutedSelection");
  check(at(flow,Q,"prepareRoutedInput")>=0&&at(flow,Q,"prepareRoutedInput")<at(flow,Q,"dispatchRoute"),"full prepare wrapper before original dispatch");
  check(calls(flow,Q,"dispatchRoute")==1&&calls(flow,Q,"recoverUnclaimedHomeRead")==1&&calls(flow,Q,"awaitRouteEffect")==1,"one dispatch and unchanged one recovery/effect path");
  check(calls(flow,Q,"retireRoutedPreparation")>=2,"normal and exceptional preparation retirement");
  check(at(prep,H,"prepare")>=0&&at(prep,H,"prepare")<at(prep,Q,"routePlan"),"full original ACTION read before current finite plan");
  check(calls(prep,Q,"choose")==0&&calls(prep,O,"dispatch")==0,"read-only preparation cannot select or dispatch");
  check(at(dispatch,Q,"choose")<at(dispatch,H,"select")&&at(dispatch,H,"select")<at(dispatch,O,"dispatch"),"new selection then opaque bind then original dispatch");
  check(at(guard,Q,"requireRoutedOrigin")>=0&&at(guard,Q,"requireRoutedOrigin")<at(guard,Q,"preparedRoutedProgressCurrent"),"original private origin guard precedes prepared progress");
  ClassNode h=read(now.get(H+".class"));MethodNode capture=named(h,"capture"),limit=named(h,"preparationDeadline");
  check(calls(limit,OLD,"preparationDeadline")==1,"JD/product preparation path retained");
  check(calls(capture,OLD,"capture")==1,"unrelated capture path delegates existing JD helper");
  check(calls(capture,O+"$Graph","read")==1&&calls(capture,O,"constructJd021")==1,"exactly one new complete AX graph with existing live proof constructor");
  check(calls(capture,Q,"requirePreparedRoutedSelection")==1&&calls(capture,H+"$Lease","readCurrent")==1,"late output rechecks original selection and same live lease");
  for(MethodNode m:h.methods)for(AbstractInsnNode n:m.instructions.toArray())if(n instanceof MethodInsnNode){MethodInsnNode v=(MethodInsnNode)n;
   need(!v.name.equals("performAction")&&!v.name.equals("claimAction")&&!v.name.equals("invoke")&&!v.name.equals("dispatch"),"helper cannot perform or claim input");
  }
  check(true,"new helper contains no platform input or claim calls");
  for(String n:new String[]{"currentAxTarget","finalInputRead","requireDispatch","handler","deadline"})corruptObservation(old.get(O+".class"),now.get(O+".class"),n);
  StringBuilder s=new StringBuilder("{\"pass\":true,\"phone_calls\":0,\"check_count\":"+checks.size()+",\"checks\":[");
  for(int i=0;i<checks.size();i++){if(i>0)s.append(',');s.append('"').append(checks.get(i).replace("\\","\\\\").replace("\"","\\\"")).append('"');}
  System.out.println(s.append("]}"));
 }
}
