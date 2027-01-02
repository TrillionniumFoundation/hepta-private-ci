import java.nio.file.*;
import java.io.*;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Independent inverse-check: removing exactly four hooks restores every method. */
public final class VerifyCookiePreservation {
 static void need(boolean b,String s){if(!b)throw new IllegalStateException(s);}
 static ClassNode read(String p)throws Exception{ClassNode n=new ClassNode(Opcodes.ASM8);new ClassReader(Files.readAllBytes(Paths.get(p))).accept(n,0);return n;}
 static String text(MethodNode m){Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter s=new StringWriter();t.print(new PrintWriter(s));return s.toString();}
 static String field(FieldNode f){return f.access+":"+f.name+":"+f.desc+":"+f.signature+":"+f.value;}
 static InsnList expected(String name){
  if(name.equals("capture"))return PatchEarlyLaunchCookie.capture();
  InsnList n=PatchEarlyLaunchCookie.proofArguments();
  String desc=name.equals("firstClaim")?"(Z"+PatchEarlyLaunchCookie.F+PatchEarlyLaunchCookie.T+PatchEarlyLaunchCookie.T+"Ljava/lang/Object;)Z":"(Ljava/util/Map;"+PatchEarlyLaunchCookie.F+PatchEarlyLaunchCookie.T+PatchEarlyLaunchCookie.T+"Ljava/lang/Object;)Ljava/util/Map;";
  n.add(new MethodInsnNode(Opcodes.INVOKESTATIC,PatchEarlyLaunchCookie.B,name,desc,false));return n;
 }
 static String instruction(AbstractInsnNode n){
  if(n instanceof VarInsnNode)return n.getOpcode()+":"+((VarInsnNode)n).var;
  if(n instanceof FieldInsnNode){FieldInsnNode f=(FieldInsnNode)n;return f.getOpcode()+":"+f.owner+":"+f.name+":"+f.desc;}
  if(n instanceof MethodInsnNode){MethodInsnNode m=(MethodInsnNode)n;return m.getOpcode()+":"+m.owner+":"+m.name+":"+m.desc+":"+m.itf;}
  throw new IllegalStateException("unexpected inserted node");
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"original final");ClassNode a=read(args[0]),b=read(args[1]);need(a.name.equals(b.name)&&a.access==b.access&&a.version==b.version&&a.superName.equals(b.superName)&&a.interfaces.equals(b.interfaces),"header");
  need(a.fields.size()==b.fields.size()&&a.methods.size()==b.methods.size(),"members");for(int i=0;i<a.fields.size();i++)need(field(a.fields.get(i)).equals(field(b.fields.get(i))),"field changed");
  int hooks=0,removed=0,originalOps=0,changed=0;Map<String,Integer> seen=new TreeMap<>();
  for(int i=0;i<a.methods.size();i++){
   MethodNode x=a.methods.get(i),y=b.methods.get(i);need(x.name.equals(y.name)&&x.desc.equals(y.desc)&&x.access==y.access&&Objects.equals(x.signature,y.signature)&&x.exceptions.equals(y.exceptions),"method ABI");int edits=0;
   for(AbstractInsnNode n:y.instructions.toArray())if(n instanceof MethodInsnNode&&((MethodInsnNode)n).owner.equals(PatchEarlyLaunchCookie.B)){
    MethodInsnNode m=(MethodInsnNode)n;need(m.name.equals("capture")||m.name.equals("firstClaim")||m.name.equals("annotate"),"unknown hook");
    String site=x.name+":"+m.name;seen.put(site,seen.getOrDefault(site,0)+1);AbstractInsnNode[] want=expected(m.name).toArray(),got=new AbstractInsnNode[want.length];got[want.length-1]=n;
    for(int k=want.length-2;k>=0;k--)got[k]=got[k+1].getPrevious();for(int k=0;k<want.length;k++)need(instruction(want[k]).equals(instruction(got[k])),"hook sequence "+site+" "+k);
    for(AbstractInsnNode z:got)y.instructions.remove(z);removed+=want.length;hooks++;edits++;
   }
   if(edits>0){need(y.maxStack>=x.maxStack&&y.maxLocals==x.maxLocals,"stack/locals");y.maxStack=x.maxStack;changed++;}
   need(text(x).equals(text(y)),"original instruction/frame/handler/debug altered "+x.name+x.desc);
   for(AbstractInsnNode n:x.instructions.toArray())if(n.getOpcode()>=0)originalOps++;
  }
  Map<String,Integer> needSites=new TreeMap<>();needSites.put("accepted:capture",1);needSites.put("observeTreeSample:capture",1);needSites.put("requireLeaf:firstClaim",1);needSites.put("requireLeaf:annotate",1);need(seen.equals(needSites)&&hooks==4&&changed==3&&removed==34,"exact hook sites");
  System.out.println("{\"pass\":true,\"changed_methods\":3,\"inserted_instructions\":34,\"hooks\":4,\"original_instruction_count\":"+originalOps+",\"original_method_count\":"+a.methods.size()+",\"original_field_count\":"+a.fields.size()+",\"all_original_instructions_frames_handlers_preserved\":true,\"original_member_exemptions\":0}");
 }
}
