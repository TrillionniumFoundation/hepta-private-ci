import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Exact two-site transformation of retained original class bytes; not reconstructed source. */
public final class PatchJdHomeSupplement implements Opcodes {
 static final String NODE="org/trillionnium/hepta/local/GeneralAppObservation$Node";
 static final String HOME="org/trillionnium/hepta/local/GeneralAppJdHomeProjection";
 static final String HELPER="org/trillionnium/hepta/local/GeneralAppJdHomeSupplement";
 static final String NODE_SHA="b3768a115a95329b9b4eb80af38ff26db0e0246c8b4f2d85d1d21fd8ab9ef94a";
 static final String HOME_SHA="351316f68a793d834a3c1462c598897a1a8d48204b4e21c6a45e3c48221028e5";
 static final String AMBIG="(L"+NODE+";Ljava/util/Map;)Ljava/lang/String;";
 static final String CHILDREN="(Ljava/util/Map;Lorg/json/JSONObject;I)Z";
 static int checks;
 static void need(boolean b,String s){checks++;if(!b)throw new IllegalStateException(s);}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static ClassNode read(byte[] b){ClassNode c=new ClassNode();new ClassReader(b).accept(c,0);return c;}
 static byte[] write(byte[] old,ClassNode c){ClassWriter w=new ClassWriter(new ClassReader(old),ClassWriter.COMPUTE_MAXS);c.accept(w);return w.toByteArray();}
 static MethodNode method(ClassNode c,String n,String d){for(MethodNode m:c.methods)if(n.equals(m.name)&&d.equals(m.desc))return m;throw new IllegalArgumentException(n+d);}
 static List<AbstractInsnNode> real(MethodNode m){List<AbstractInsnNode> r=new ArrayList<>();for(AbstractInsnNode i:m.instructions)if(i.getOpcode()>=0)r.add(i);return r;}
 static boolean var(AbstractInsnNode i,int op,int slot){return i instanceof VarInsnNode&&i.getOpcode()==op&&((VarInsnNode)i).var==slot;}
 static boolean ldc(AbstractInsnNode i,Object v){return i instanceof LdcInsnNode&&v.equals(((LdcInsnNode)i).cst);}
 static boolean call(AbstractInsnNode i,int op,String owner,String name,String desc){if(!(i instanceof MethodInsnNode))return false;MethodInsnNode x=(MethodInsnNode)i;return x.getOpcode()==op&&owner.equals(x.owner)&&name.equals(x.name)&&desc.equals(x.desc);}
 static boolean call(AbstractInsnNode i,int op,String owner,String name,String desc,boolean itf){return call(i,op,owner,name,desc)&&((MethodInsnNode)i).itf==itf;}
 static void nodePatch(ClassNode c){
  MethodNode m=method(c,"semantic","(Ljava/util/Map;)Ljava/lang/String;");List<AbstractInsnNode> r=real(m);List<AbstractInsnNode> hits=new ArrayList<>();
  for(int i=2;i+1<r.size();i++)if(ldc(r.get(i),"")&&r.get(i+1).getOpcode()==ARETURN
   &&r.get(i-1).getOpcode()==IFNE&&call(r.get(i-2),INVOKEVIRTUAL,"java/lang/String","equals","(Ljava/lang/Object;)Z"))hits.add(r.get(i));
  need(hits.size()==1,"one original ambiguous label return");
  InsnList x=new InsnList();x.add(new VarInsnNode(ALOAD,0));x.add(new VarInsnNode(ALOAD,1));x.add(new MethodInsnNode(INVOKESTATIC,HELPER,"ambiguousLabel",AMBIG,false));
  m.instructions.insertBefore(hits.get(0),x);m.instructions.remove(hits.get(0));
 }
 static void homePatch(ClassNode c){
  MethodNode m=method(c,"inspect","(Ljava/lang/String;Lorg/trillionnium/hepta/background/ProfileInstallation;Lorg/json/JSONArray;ILjava/util/Set;)L"+HOME+";");
  List<AbstractInsnNode> r=real(m);List<Integer> hits=new ArrayList<>();
  for(int i=0;i+4<r.size();i++)if(var(r.get(i),ALOAD,15)&&ldc(r.get(i+1),"children")
   &&call(r.get(i+2),INVOKEVIRTUAL,"org/json/JSONObject","getInt","(Ljava/lang/String;)I")
   &&r.get(i+3).getOpcode()==ICONST_1&&r.get(i+4).getOpcode()==IF_ICMPEQ)hits.add(i);
  need(hits.size()==1,"one original text-region child-count guard");
  int at=hits.get(0);LabelNode target=((JumpInsnNode)r.get(at+4)).label;
  InsnList x=new InsnList();x.add(new VarInsnNode(ALOAD,8));x.add(new VarInsnNode(ALOAD,15));x.add(new VarInsnNode(ILOAD,3));x.add(new MethodInsnNode(INVOKESTATIC,HELPER,"textChildren",CHILDREN,false));x.add(new JumpInsnNode(IFNE,target));
  m.instructions.insertBefore(r.get(at),x);for(int i=0;i<5;i++)m.instructions.remove(r.get(at+i));
 }
 static void inverseNode(ClassNode c){
  MethodNode m=method(c,"semantic","(Ljava/util/Map;)Ljava/lang/String;");List<AbstractInsnNode> r=real(m);int hit=-1;
  for(int i=0;i+3<r.size();i++)if(var(r.get(i),ALOAD,0)&&var(r.get(i+1),ALOAD,1)&&call(r.get(i+2),INVOKESTATIC,HELPER,"ambiguousLabel",AMBIG,false)&&r.get(i+3).getOpcode()==ARETURN){need(hit<0,"no duplicate node hook");hit=i;}
  need(hit>=0,"node hook exact");
  m.instructions.insertBefore(r.get(hit),new LdcInsnNode(""));for(int i=0;i<3;i++)m.instructions.remove(r.get(hit+i));
 }
 static void inverseHome(ClassNode c){
  MethodNode m=method(c,"inspect","(Ljava/lang/String;Lorg/trillionnium/hepta/background/ProfileInstallation;Lorg/json/JSONArray;ILjava/util/Set;)L"+HOME+";");
  List<AbstractInsnNode> r=real(m);int hit=-1;
  for(int i=0;i+4<r.size();i++)if(var(r.get(i),ALOAD,8)&&var(r.get(i+1),ALOAD,15)&&var(r.get(i+2),ILOAD,3)&&call(r.get(i+3),INVOKESTATIC,HELPER,"textChildren",CHILDREN,false)&&r.get(i+4).getOpcode()==IFNE){need(hit<0,"no duplicate home hook");hit=i;}
  need(hit>=0,"home hook exact");LabelNode target=((JumpInsnNode)r.get(hit+4)).label;
  InsnList x=new InsnList();x.add(new VarInsnNode(ALOAD,15));x.add(new LdcInsnNode("children"));x.add(new MethodInsnNode(INVOKEVIRTUAL,"org/json/JSONObject","getInt","(Ljava/lang/String;)I",false));x.add(new InsnNode(ICONST_1));x.add(new JumpInsnNode(IF_ICMPEQ,target));
  m.instructions.insertBefore(r.get(hit),x);for(int i=0;i<5;i++)m.instructions.remove(r.get(hit+i));
 }
 static String norm(MethodNode m){
  Map<LabelNode,Integer> labels=new IdentityHashMap<>();int pc=0;for(AbstractInsnNode i:m.instructions){if(i instanceof LabelNode)labels.put((LabelNode)i,pc);if(i.getOpcode()>=0)pc++;}
  StringBuilder b=new StringBuilder().append(m.access).append('|').append(m.name).append(m.desc).append('|').append(m.signature).append('|').append(m.exceptions).append('\n');
  for(AbstractInsnNode i:m.instructions){
   if(i.getOpcode()<0)continue;b.append(i.getOpcode()).append(':');
   if(i instanceof VarInsnNode)b.append(((VarInsnNode)i).var);
   else if(i instanceof IntInsnNode)b.append(((IntInsnNode)i).operand);
   else if(i instanceof TypeInsnNode)b.append(((TypeInsnNode)i).desc);
   else if(i instanceof FieldInsnNode){FieldInsnNode x=(FieldInsnNode)i;b.append(x.owner).append('.').append(x.name).append(x.desc);}
   else if(i instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)i;b.append(x.owner).append('.').append(x.name).append(x.desc).append(x.itf);}
   else if(i instanceof JumpInsnNode)b.append(labels.get(((JumpInsnNode)i).label));
   else if(i instanceof LdcInsnNode)b.append(((LdcInsnNode)i).cst);
   else if(i instanceof IincInsnNode){IincInsnNode x=(IincInsnNode)i;b.append(x.var).append(',').append(x.incr);}
   else if(i instanceof TableSwitchInsnNode){TableSwitchInsnNode x=(TableSwitchInsnNode)i;b.append(x.min).append(',').append(x.max).append(',').append(labels.get(x.dflt));for(LabelNode l:x.labels)b.append(',').append(labels.get(l));}
   else if(i instanceof LookupSwitchInsnNode){LookupSwitchInsnNode x=(LookupSwitchInsnNode)i;b.append(x.keys).append(',').append(labels.get(x.dflt));for(LabelNode l:x.labels)b.append(',').append(labels.get(l));}
   else if(i instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode x=(InvokeDynamicInsnNode)i;b.append(x.name).append(x.desc).append(x.bsm).append(Arrays.toString(x.bsmArgs));}
   else if(i instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode x=(MultiANewArrayInsnNode)i;b.append(x.desc).append(',').append(x.dims);}
   b.append('\n');
  }
  for(TryCatchBlockNode t:m.tryCatchBlocks)b.append("try:").append(labels.get(t.start)).append(',').append(labels.get(t.end)).append(',').append(labels.get(t.handler)).append(',').append(t.type).append('\n');
  return b.toString();
 }
 static void same(ClassNode a,ClassNode b){
  need(a.name.equals(b.name)&&a.version==b.version&&a.access==b.access&&Objects.equals(a.superName,b.superName)&&a.interfaces.equals(b.interfaces),"class identity unchanged");
  need(a.fields.size()==b.fields.size()&&a.methods.size()==b.methods.size(),"complete ABI counts unchanged");
  for(int i=0;i<a.fields.size();i++){FieldNode x=a.fields.get(i),y=b.fields.get(i);need(x.access==y.access&&x.name.equals(y.name)&&x.desc.equals(y.desc)&&Objects.equals(x.signature,y.signature)&&Objects.equals(x.value,y.value),"field unchanged "+x.name);}
  for(MethodNode x:a.methods){MethodNode y=method(b,x.name,x.desc);need(norm(x).equals(norm(y)),"inverse instructions/exception ranges unchanged "+x.name+x.desc);}
 }
 static void verify(byte[] nodeOld,byte[] homeOld,byte[] nodeNew,byte[] homeNew){
  ClassNode n=read(nodeNew),h=read(homeNew);inverseNode(n);inverseHome(h);same(read(nodeOld),n);same(read(homeOld),h);
 }
 static void mutationControls(byte[] n0,byte[] h0,byte[] n1,byte[] h1){
  for(int mode=0;mode<6;mode++){
   ClassNode n=read(n1),h=read(h1);MethodNode nm=method(n,"semantic","(Ljava/util/Map;)Ljava/lang/String;");
   if(mode==0){for(AbstractInsnNode i:new ArrayList<>(real(nm)))if(i instanceof MethodInsnNode&&((MethodInsnNode)i).owner.equals(HELPER)){nm.instructions.remove(i);break;}}
   if(mode==1){for(AbstractInsnNode i:real(nm))if(i instanceof MethodInsnNode&&((MethodInsnNode)i).owner.equals(HELPER)){((MethodInsnNode)i).name="wrong";break;}}
   if(mode==2){n.fields.get(0).access^=ACC_FINAL;}
   if(mode==3){MethodNode m=method(h,"evidence","()Lorg/json/JSONObject;");m.instructions.insert(new InsnNode(NOP));}
   if(mode==4){MethodNode m=method(h,"inspect","(Ljava/lang/String;Lorg/trillionnium/hepta/background/ProfileInstallation;Lorg/json/JSONArray;ILjava/util/Set;)L"+HOME+";");m.tryCatchBlocks.remove(0);}
   if(mode==5){for(AbstractInsnNode i:real(nm))if(i instanceof MethodInsnNode&&((MethodInsnNode)i).owner.equals(HELPER)){((MethodInsnNode)i).desc="(Ljava/util/Map;)Ljava/lang/String;";break;}}
   boolean rejected=false;try{inverseNode(n);inverseHome(h);same(read(n0),n);same(read(h0),h);}catch(RuntimeException expected){rejected=true;}
   need(rejected,"corrupt class variant rejected "+mode);
  }
 }
 public static void main(String[] args)throws Exception{
  Path input=Paths.get(args[0]),out=Paths.get(args[1]);Files.createDirectory(out);
  byte[] n0,h0;try(ZipFile z=new ZipFile(input.toFile())){n0=z.getInputStream(z.getEntry(NODE+".class")).readAllBytes();h0=z.getInputStream(z.getEntry(HOME+".class")).readAllBytes();}
  need(sha(n0).equals(NODE_SHA),"actual original Node preimage");need(sha(h0).equals(HOME_SHA),"actual original HomeProjection preimage");
  ClassNode n=read(n0),h=read(h0);nodePatch(n);homePatch(h);byte[] n1=write(n0,n),h1=write(h0,h);verify(n0,h0,n1,h1);mutationControls(n0,h0,n1,h1);
  for(String name:Arrays.asList(NODE,HOME)){Path p=out.resolve(name+".class");Files.createDirectories(p.getParent());Files.write(p,name.equals(NODE)?n1:h1,StandardOpenOption.CREATE_NEW);}
  System.out.println("{\"pass\":true,\"check_count\":"+checks+",\"changed_classes\":2,\"new_helper_calls\":2,\"old_members_preserved\":true,\"inverse_all_original_instructions_and_exception_tables\":true,\"mutation_controls\":6,\"node_sha256\":\""+sha(n1)+"\",\"projection_sha256\":\""+sha(h1)+"\",\"phone_calls\":0}");
 }
}
