import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import java.io.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;
public final class VerifyPrivateLambdaClosure {
 static final String OWNER="org/trillionnium/hepta/background/ProfileTaskPlatform";
 static void need(boolean b,String m){if(!b)throw new IllegalStateException(m);}
 static Map<String,ClassNode> jar(String path)throws Exception{
  Map<String,ClassNode> out=new TreeMap<>();try(JarFile j=new JarFile(path)){for(Enumeration<JarEntry> es=j.entries();es.hasMoreElements();){JarEntry e=es.nextElement();if(!e.getName().endsWith(".class"))continue;ClassNode n=new ClassNode(Opcodes.ASM8);new ClassReader(j.getInputStream(e)).accept(n,ClassReader.SKIP_DEBUG);out.put(n.name,n);}}return out;
 }
 static String text(MethodNode n){Textifier t=new Textifier();n.accept(new TraceMethodVisitor(t));StringWriter s=new StringWriter();t.print(new PrintWriter(s));return s.toString();}
 static String key(String o,String n,String d){return o+"."+n+d;}
 static void constant(Object v,Set<String> out){if(v instanceof Handle){Handle h=(Handle)v;out.add(key(h.getOwner(),h.getName(),h.getDesc()));}else if(v instanceof ConstantDynamic){ConstantDynamic c=(ConstantDynamic)v;constant(c.getBootstrapMethod(),out);for(int i=0;i<c.getBootstrapMethodArgumentCount();i++)constant(c.getBootstrapMethodArgument(i),out);}}
 static Set<String> refs(ClassNode c){Set<String>s=new TreeSet<>();for(MethodNode m:c.methods)for(AbstractInsnNode n:m.instructions.toArray()){
  if(n instanceof MethodInsnNode){MethodInsnNode x=(MethodInsnNode)n;s.add(key(x.owner,x.name,x.desc));}
  if(n instanceof InvokeDynamicInsnNode){InvokeDynamicInsnNode x=(InvokeDynamicInsnNode)n;constant(x.bsm,s);for(Object v:x.bsmArgs)constant(v,s);}
  if(n instanceof LdcInsnNode)constant(((LdcInsnNode)n).cst,s);
 }return s;}
 public static void main(String[] args)throws Exception{
  Map<String,ClassNode>a=jar(args[0]),b=jar(args[1]);ClassNode x=a.get(OWNER),y=b.get(OWNER);Set<String> present=new HashSet<>();for(MethodNode m:y.methods)present.add(m.name+m.desc);
  List<String> mappings=new ArrayList<>();Set<String> removed=new TreeSet<>();
  for(MethodNode m:x.methods)if(!present.contains(m.name+m.desc)){
   need(m.access==4106&&m.name.startsWith("lambda$"),"ordinary/private non-lambda method removed");String prefix=m.name.substring(0,m.name.lastIndexOf('$')+1);List<MethodNode> matches=new ArrayList<>();
   for(MethodNode n:y.methods)if(n.access==m.access&&n.name.startsWith(prefix)&&n.desc.equals(m.desc)&&text(m).equals(text(n)))matches.add(n);
   need(matches.size()==1,"same-semantics lambda mapping "+m.name);String k=key(OWNER,m.name,m.desc);removed.add(k);mappings.add("\""+m.name+" -> "+matches.get(0).name+"\"");
  }
  need(removed.size()==4,"exact four private lambda renumberings");int parentReferences=0;
  for(ClassNode c:a.values())for(String ref:refs(c))if(removed.contains(ref)){need(c.name.equals(OWNER),"retained external original caller "+c.name);parentReferences++;}
  for(ClassNode c:b.values())for(String ref:refs(c))need(!removed.contains(ref),"dangling private lambda reference "+c.name);
  need(parentReferences==4,"original bootstrap handles");
  System.out.println("{\"pass\":true,\"private_synthetic_lambda_renumberings\":4,\"ordinary_private_methods_removed\":0,\"same_semantics_unique_mappings\":["+String.join(",",mappings)+"],\"old_references_only_in_recompiled_owner\":true,\"new_dangling_method_or_bootstrap_handles\":0}");
 }
}
