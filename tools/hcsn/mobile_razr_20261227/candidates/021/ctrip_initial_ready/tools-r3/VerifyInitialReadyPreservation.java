import java.io.*;import java.nio.file.*;import java.util.*;import java.util.zip.*;import java.security.*;
import org.json.*;import jdk.internal.org.objectweb.asm.*;import jdk.internal.org.objectweb.asm.tree.*;
/** Independently reverses only the reviewed scheduling instructions and compares
 * every original instruction, branch, exception table, local range and member. */
public final class VerifyInitialReadyPreservation {
 static final String L="org/trillionnium/hepta/local/",G="org/trillionnium/hepta/background/";
 static final String R=L+"GeneralAppResource",P=L+"GeneralAppPermissionPreparation",W=L+"ProfilePermissionUiSession$Work",B=G+"BackgroundDisplayBroker",A=L+"GeneralAppInitialReadyHandoff",C=G+"GeneralAppReadyConfirmation";
 static final List<String> checks=new ArrayList<>();
 static void need(boolean x,String s){if(!x)throw new IllegalStateException(s);}
 static void yes(boolean x,String s){need(x,s);checks.add(s);}
 static byte[] bytes(ZipFile z,String n)throws Exception{ZipEntry e=z.getEntry(n+".class");need(e!=null,"class missing "+n);try(InputStream in=z.getInputStream(e)){return in.readAllBytes();}}
 static ClassNode node(byte[] b){ClassNode c=new ClassNode(Opcodes.ASM8);new ClassReader(b).accept(c,0);return c;}
 static MethodNode method(ClassNode c,String n){MethodNode r=null;for(MethodNode m:c.methods)if(m.name.equals(n)){need(r==null,"ambiguous "+n);r=m;}need(r!=null,"missing "+n);return r;}
 static AbstractInsnNode prev(AbstractInsnNode n){do{n=n.getPrevious();}while(n!=null&&n.getOpcode()<0);return n;}
 static AbstractInsnNode next(AbstractInsnNode n){do{n=n.getNext();}while(n!=null&&n.getOpcode()<0);return n;}
 static List<MethodInsnNode> calls(MethodNode m,String owner,String name){List<MethodInsnNode>a=new ArrayList<>();for(AbstractInsnNode n:m.instructions)if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;if(x.owner.equals(owner)&&x.name.equals(name))a.add(x);}return a;}
 static MethodInsnNode one(MethodNode m,String o,String n){List<MethodInsnNode>a=calls(m,o,n);need(a.size()==1,"unique call "+m.name+"/"+n);return a.get(0);}
 static void removeReal(MethodNode m,AbstractInsnNode start,int n){AbstractInsnNode p=start;for(int i=0;i<n;i++){need(p!=null&&p.getOpcode()>=0,"real removal");AbstractInsnNode q=next(p);m.instructions.remove(p);p=q;}}
 static void requireVar(AbstractInsnNode n,int op,int v){need(n instanceof VarInsnNode&&n.getOpcode()==op&&((VarInsnNode)n).var==v,"variable shape");}
 static void removeMethod(ClassNode c,String n){MethodNode m=method(c,n);c.methods.remove(m);}
 static void removeField(ClassNode c,String n){FieldNode f=null;for(FieldNode x:c.fields)if(x.name.equals(n)){need(f==null,"duplicate field");f=x;}need(f!=null,"missing field "+n);c.fields.remove(f);}
 static void invert(ClassNode c){
  if(c.name.equals(P)){
   MethodNode m=method(c,"writeResult");MethodInsnNode call=one(m,A,"recordQuietly");AbstractInsnNode a=prev(call);requireVar(a,Opcodes.ALOAD,0);removeReal(m,a,2);
   removeField(c,"initialReadyHandoff");removeMethod(c,"requireInitialReadyWorker");return;
  }
  if(c.name.equals(R)){
   MethodNode m=method(c,"permissionRpc");MethodInsnNode before=one(m,A,"beforeRequest");AbstractInsnNode a=prev(prev(before));requireVar(a,Opcodes.ALOAD,1);requireVar(next(a),Opcodes.ALOAD,2);
   need(prev(a) instanceof MethodInsnNode&&((MethodInsnNode)prev(a)).owner.equals(P)&&((MethodInsnNode)prev(a)).name.equals("requireWorker"),"entrance hook follows original worker check");removeReal(m,a,3);
   MethodInsnNode after=one(m,A,"returned");AbstractInsnNode start=after;for(int i=0;i<7;i++)start=prev(start);
   need(start instanceof VarInsnNode&&start.getOpcode()==Opcodes.ASTORE,"return preserves original object");
   int v=((VarInsnNode)start).var;requireVar(next(after),Opcodes.ALOAD,v);need(next(next(after)).getOpcode()==Opcodes.ARETURN,"hook directly before original return");
   removeReal(m,start,9);return;
  }
  if(c.name.equals(W)){
   MethodInsnNode run=one(method(c,"run"),W,"initialReadyOrPermission");run.name="readyOrPermission";run.setOpcode(Opcodes.INVOKEVIRTUAL);
   MethodInsnNode confirm=one(method(c,"confirmReady"),W,"initialConfirmationState");confirm.name="state";
   removeMethod(c,"initialReadyOrPermission");removeMethod(c,"initialConfirmationState");return;
  }
  need(c.name.equals(B),"unexpected class");MethodNode perform=method(c,"perform");
  MethodInsnNode retire=one(perform,B,"retireInitialReadyConfirmation");AbstractInsnNode entry=prev(prev(retire));requireVar(entry,Opcodes.ALOAD,0);requireVar(next(entry),Opcodes.ALOAD,1);removeReal(perform,entry,3);
  MethodNode response=method(c,"response");MethodInsnNode offer=one(response,B,"offerInitialReadyConfirmation");AbstractInsnNode os=offer;for(int i=0;i<4;i++)os=prev(os);
  requireVar(os,Opcodes.ALOAD,0);requireVar(next(os),Opcodes.ALOAD,1);need(next(offer).getOpcode()==Opcodes.ARETURN,"offer follows original full response checks");removeReal(response,os,5);
  MethodInsnNode claim=one(perform,B,"claimInitialReadyConfirmation");AbstractInsnNode start=prev(prev(claim));requireVar(start,Opcodes.ALOAD,0);requireVar(next(start),Opcodes.ALOAD,1);
  AbstractInsnNode ifeq=next(claim);need(ifeq instanceof JumpInsnNode&&ifeq.getOpcode()==Opcodes.IFEQ,"ordinary branch preserved");
  AbstractInsnNode set=next(next(next(ifeq)));need(set instanceof FieldInsnNode&&set.getOpcode()==Opcodes.PUTFIELD&&((FieldInsnNode)set).name.equals("profileConfirmationSample"),"only preliminary APP_READY sample replaced");
  AbstractInsnNode go=next(set);need(go instanceof JumpInsnNode&&go.getOpcode()==Opcodes.GOTO,"known bounded skip end");
  LabelNode after=((JumpInsnNode)go).label;AbstractInsnNode preceding=prev(after);
  need(preceding instanceof MethodInsnNode&&((MethodInsnNode)preceding).owner.equals(B)&&((MethodInsnNode)preceding).name.equals("requirePermissionPhysicalUnchanged"),"skip ends exactly after original preliminary physical audit");
  AbstractInsnNode ordinary=next(((JumpInsnNode)ifeq).label);
  need(ordinary instanceof VarInsnNode&&((VarInsnNode)ordinary).var==0,"fallback begins at original stage receiver");
  removeReal(perform,start,8);
  removeField(c,"initialReadyConfirmation");removeMethod(c,"retireInitialReadyConfirmation");removeMethod(c,"offerInitialReadyConfirmation");removeMethod(c,"claimInitialReadyConfirmation");
 }
 static int offset(MethodNode m,LabelNode target){int p=0;for(AbstractInsnNode n:m.instructions){if(n==target)return p;if(n.getOpcode()>=0)p++;}throw new IllegalStateException("foreign label");}
 static String constant(Object o){if(o instanceof Object[]){return Arrays.deepToString((Object[])o);}return o==null?"null":o.getClass().getName()+":"+o.toString();}
 static String body(MethodNode m){
  StringBuilder b=new StringBuilder();b.append(m.access).append('|').append(m.name).append('|').append(m.desc).append('|').append(m.signature).append('|').append(m.exceptions).append('\n');
  for(AbstractInsnNode n:m.instructions){int op=n.getOpcode();if(op<0)continue;b.append(op).append(':');
   if(n instanceof IntInsnNode)b.append(((IntInsnNode)n).operand);
   else if(n instanceof VarInsnNode)b.append(((VarInsnNode)n).var);
   else if(n instanceof TypeInsnNode)b.append(((TypeInsnNode)n).desc);
   else if(n instanceof FieldInsnNode){FieldInsnNode q=(FieldInsnNode)n;b.append(q.owner).append('.').append(q.name).append(q.desc);}
   else if(n instanceof MethodInsnNode){MethodInsnNode q=(MethodInsnNode)n;b.append(q.owner).append('.').append(q.name).append(q.desc).append(q.itf);}
   else if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode q=(InvokeDynamicInsnNode)n;b.append(q.name).append(q.desc).append(q.bsm).append(Arrays.deepToString(q.bsmArgs));}
   else if(n instanceof JumpInsnNode)b.append(offset(m,((JumpInsnNode)n).label));
   else if(n instanceof LdcInsnNode)b.append(constant(((LdcInsnNode)n).cst));
   else if(n instanceof IincInsnNode){IincInsnNode q=(IincInsnNode)n;b.append(q.var).append(',').append(q.incr);}
   else if(n instanceof TableSwitchInsnNode){TableSwitchInsnNode q=(TableSwitchInsnNode)n;b.append(q.min).append(',').append(q.max).append(',').append(offset(m,q.dflt));for(LabelNode l:q.labels)b.append(',').append(offset(m,l));}
   else if(n instanceof LookupSwitchInsnNode){LookupSwitchInsnNode q=(LookupSwitchInsnNode)n;b.append(q.keys).append(',').append(offset(m,q.dflt));for(LabelNode l:q.labels)b.append(',').append(offset(m,l));}
   else if(n instanceof MultiANewArrayInsnNode){MultiANewArrayInsnNode q=(MultiANewArrayInsnNode)n;b.append(q.desc).append(q.dims);}
   else need(n instanceof InsnNode,"unknown instruction "+n.getClass());b.append('\n');
  }
  for(TryCatchBlockNode t:m.tryCatchBlocks)b.append("catch:").append(offset(m,t.start)).append(',').append(offset(m,t.end)).append(',').append(offset(m,t.handler)).append(',').append(t.type).append('\n');
  if(m.localVariables!=null)for(LocalVariableNode l:m.localVariables)b.append("local:").append(l.name).append(',').append(l.desc).append(',').append(l.signature).append(',').append(l.index).append(',').append(offset(m,l.start)).append(',').append(offset(m,l.end)).append('\n');
  return b.toString();
 }
 static String fields(ClassNode c){StringBuilder b=new StringBuilder();for(FieldNode f:c.fields)b.append(f.access).append('|').append(f.name).append('|').append(f.desc).append('|').append(f.signature).append('|').append(constant(f.value)).append('\n');return b.toString();}
 static Map<String,String> abi(ClassNode c){Map<String,String> a=new TreeMap<>();for(FieldNode f:c.fields)if((f.access&Opcodes.ACC_PRIVATE)==0)a.put("F:"+f.name+f.desc,""+f.access);for(MethodNode m:c.methods)if((m.access&Opcodes.ACC_PRIVATE)==0)a.put("M:"+m.name+m.desc,""+m.access);return a;}
 static void compare(ClassNode before,ClassNode after){
  yes(before.access==after.access&&Objects.equals(before.superName,after.superName)&&before.interfaces.equals(after.interfaces)&&Objects.equals(before.signature,after.signature),"class identity "+before.name);
  Map<String,String>a=abi(before),z=abi(after);for(String key:a.keySet())need(a.get(key).equals(z.get(key)),"old ABI changed "+key);checks.add("strict old nonprivate ABI "+before.name+" / "+a.size());
  invert(after);yes(fields(before).equals(fields(after)),"all old fields exactly preserved "+before.name);
  yes(before.methods.size()==after.methods.size(),"only declared methods added "+before.name);
  Map<String,String> left=new TreeMap<>(),right=new TreeMap<>();for(MethodNode m:before.methods)left.put(m.name+m.desc,body(m));for(MethodNode m:after.methods)right.put(m.name+m.desc,body(m));
  need(left.keySet().equals(right.keySet()),"old method set changed");
  for(String name:left.keySet())need(left.get(name).equals(right.get(name)),"inverse method mismatch "+before.name+"."+name);
  checks.add("all original instructions/branches/exception and local ranges after inverse "+before.name+" / "+left.size());
 }
 public static void main(String[]a)throws Exception{
  need(a.length==2,"parent final");try(ZipFile p=new ZipFile(a[0]);ZipFile c=new ZipFile(a[1])){
   for(String n:new String[]{R,P,W,B})compare(node(bytes(p,n)),node(bytes(c,n)));
   ClassNode broker=node(bytes(c,B));MethodNode perform=method(broker,"perform");
   yes(calls(perform,G+"ProfileOwnedTask","confirmInitializationReady").size()==1,"original fresh full confirmation still called once");
   yes(calls(perform,B,"requirePermissionPhysicalUnchanged").size()==calls(method(node(bytes(p,B)),"perform"),B,"requirePermissionPhysicalUnchanged").size(),"all original physical audit callsites retained");
   yes(calls(method(node(bytes(c,W)),"confirmReady"),P,"confirmPreparation").size()==1,"Work cannot complete without original prepare_done");
   yes(Arrays.equals(bytes(p,G+"ProfileOwnedTask"),bytes(c,G+"ProfileOwnedTask")),"entire root/leaf/Binder/history owner class unchanged");
   yes(Arrays.equals(bytes(p,G+"PublicOwnGroupPhysicalReader"),bytes(c,G+"PublicOwnGroupPhysicalReader")),"entire physical-main/cover reader unchanged");
   yes(Arrays.equals(bytes(p,G+"GeneralAppPermissionRequest"),bytes(c,G+"GeneralAppPermissionRequest")),"original21.5s wire/deadline contract unchanged");
   yes(Arrays.equals(bytes(p,G+"GeneralAppPermissionRequest$Sequence"),bytes(c,G+"GeneralAppPermissionRequest$Sequence")),"original authenticated preparation Sequence unchanged");
  }
  System.out.println(new JSONObject().put("pass",true).put("checks",checks.size()).put("results",checks).put("production_bytecode_inverse",true).put("host_fixture_ports_used",false).put("phone_operations",0));
 }
}
