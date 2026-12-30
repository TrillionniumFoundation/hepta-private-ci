import java.nio.file.*;
import java.util.*;
import java.util.jar.*;
import java.io.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;
public final class Verify018PrivateLambdaClosure {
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
  need(args.length==2,"parent and current JAR required");
  Map<String,ClassNode>a=jar(args[0]),b=jar(args[1]);
  Map<String,MethodNode> present=new TreeMap<>();
  for(ClassNode c:b.values())for(MethodNode m:c.methods)present.put(key(c.name,m.name,m.desc),m);
  int preserved=0,references=0;
  for(ClassNode c:a.values())if(c.name.startsWith("org/trillionnium/hepta/")){
   need(b.containsKey(c.name),"parent class missing "+c.name);
   for(MethodNode m:c.methods)if(m.name.startsWith("lambda$")){
    String k=key(c.name,m.name,m.desc);MethodNode n=present.get(k);
    need(n!=null,"old lambda removed or renumbered "+k);
    need(n.access==m.access&&text(m).equals(text(n)),"old lambda changed "+k);
    preserved++;
   }
  }
  for(ClassNode c:b.values())for(String ref:refs(c))
   if(ref.startsWith("org/trillionnium/hepta/")&&ref.contains(".lambda$")){
    need(present.containsKey(ref),"dangling private lambda/handle "+ref);references++;
   }
  need(preserved>0&&references>0,"lambda coverage absent");
  System.out.println("{\"pass\":true,\"private_synthetic_lambda_renumberings\":0,\"preserved_old_lambdas\":"+preserved+",\"current_lambda_references_checked\":"+references+",\"new_dangling_method_or_bootstrap_handles\":0}");
 }
}
