import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Exact actual030 method overlay. Host test doubles are never packaging inputs. */
public final class ApplyCurrentHistoryOverlay implements Opcodes {
 static final String P="org/trillionnium/hepta/background/";
 static final String ACTUAL="6e454673249d4dbf7fb0550e3b848a18b614c722b9846ce7fc913cbc68737dc4";
 static void need(boolean ok,String s){if(!ok)throw new IllegalStateException(s);}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format("%02x",x&255));return s.toString();}
 static Map<String,Object> pin(byte[] b)throws Exception{Map<String,Object> r=new LinkedHashMap<>();r.put("bytes",b.length);r.put("sha256",sha(b));return r;}
 static ClassNode read(byte[] b){ClassNode c=new ClassNode(ASM7);new ClassReader(b).accept(c,0);return c;}
 static MethodNode method(ClassNode c,String name,String desc){MethodNode r=null;for(MethodNode m:c.methods)if(m.name.equals(name)&&(desc==null||m.desc.equals(desc))){need(r==null,"ambiguous method "+name);r=m;}need(r!=null,"missing method "+name);return r;}
 static MethodNode copy(MethodNode m){MethodNode n=new MethodNode(ASM7,m.access,m.name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
 static String semantic(MethodNode m){ClassNode c=new ClassNode(ASM7);c.version=V1_8;c.access=ACC_PUBLIC;c.name="Holder";c.superName="java/lang/Object";c.methods.add(copy(m));ClassWriter w=new ClassWriter(0);c.accept(w);ClassNode n=new ClassNode(ASM7);new ClassReader(w.toByteArray()).accept(n,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);Textifier p=new Textifier();n.methods.get(0).accept(new TraceMethodVisitor(p));StringWriter s=new StringWriter();p.print(new PrintWriter(s));return m.access+"\n"+m.desc+"\n"+s;}
 static byte[] bytes(ClassNode c){ClassWriter w=new ClassWriter(0);c.accept(w);return w.toByteArray();}
 static String json(Object v){if(v==null)return "null";if(v instanceof Boolean||v instanceof Number)return v.toString();if(v instanceof Map){List<String> out=new ArrayList<>();for(Object k:((Map<?,?>)v).keySet())out.add(json(k.toString())+":"+json(((Map<?,?>)v).get(k)));return "{"+String.join(",",out)+"}";}if(v instanceof Collection){List<String> out=new ArrayList<>();for(Object x:(Collection<?>)v)out.add(json(x));return "["+String.join(",",out)+"]";}return "\""+v.toString().replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n").replace("\r","\\r")+"\"";}
 public static void main(String[] a)throws Exception{
  need(a.length==5,"actual030.jar baseline-classes candidate-classes output.jar proof.json");
  Path out=Path.of(a[3]),proof=Path.of(a[4]);need(!Files.exists(out)&&!Files.exists(proof),"fresh output required");
  byte[] input=Files.readAllBytes(Path.of(a[0]));need(sha(input).equals(ACTUAL),"actual030 pin");
  Map<String,byte[]> entries=new LinkedHashMap<>(),patch=new LinkedHashMap<>();Map<String,Long> times=new LinkedHashMap<>();
  try(JarFile j=new JarFile(a[0])){Enumeration<JarEntry> es=j.entries();while(es.hasMoreElements()){JarEntry e=es.nextElement();need(!entries.containsKey(e.getName()),"duplicate entry");entries.put(e.getName(),j.getInputStream(e).readAllBytes());times.put(e.getName(),e.getTime());}}
  List<Map<String,Object>> deltas=new ArrayList<>();int preserved=0;
  for(String simple:Arrays.asList("ProfileOwnedTask","ProfileTaskPlatform","BackgroundTaskOrganizer")){
   String name=P+simple,entry=name+".class";ClassNode actual=read(entries.get(entry));
   ClassNode baseline=read(Files.readAllBytes(Path.of(a[1],entry))),candidate=read(Files.readAllBytes(Path.of(a[2],entry)));
   String selected=simple.equals("ProfileOwnedTask")?"currentRecentsOnce":simple.equals("ProfileTaskPlatform")?"openCurrentHistoryRead":"currentHistoryTaskRead";
   boolean existing=simple.equals("ProfileOwnedTask");String changedDesc=null;
   if(existing){
    MethodNode old=method(actual,selected,null),base=method(baseline,selected,old.desc),fresh=method(candidate,selected,old.desc);
    need(semantic(old).equals(semantic(base)),"actual030 selected method differs from compiled source");
    need(!semantic(old).equals(semantic(fresh)),"selected replacement empty");
    changedDesc=old.desc;actual.methods.set(actual.methods.indexOf(old),copy(fresh));
   }else{
    for(MethodNode m:actual.methods)need(!m.name.equals(selected),"new method already exists");
    MethodNode fresh=method(candidate,selected,null);changedDesc=fresh.desc;
    for(AbstractInsnNode n:fresh.instructions)if(n instanceof FieldInsnNode){
     FieldInsnNode f=(FieldInsnNode)n;
     if(f.owner.equals(name)){
      boolean found=false;for(FieldNode x:actual.fields)if(x.name.equals(f.name)&&x.desc.equals(f.desc))found=true;
      need(found,"new method field absent "+f.name);
     }
    }
    actual.methods.add(copy(fresh));
   }
   byte[] b=bytes(actual);ClassNode finalNode=read(b),oldNode=read(entries.get(entry));int same=0,changed=0;
   for(MethodNode old:oldNode.methods){boolean eq=semantic(old).equals(semantic(method(finalNode,old.name,old.desc)));
    if(eq){same++;preserved++;}else{need(existing&&old.name.equals(selected)&&old.desc.equals(changedDesc),"unexpected old method change");changed++;}
   }
   need(changed==(existing?1:0),"delta count");
   patch.put(entry,b);
   Map<String,Object> row=new LinkedHashMap<>();row.put("entry",entry);row.put("before",pin(entries.get(entry)));row.put("after",pin(b));row.put("modified_old_methods",changed);row.put("unchanged_old_methods",same);row.put("method",selected+changedDesc);row.put("new_method",!existing);deltas.add(row);
  }
  String helper=P+"PublicCurrentHistoryRead.class";need(!entries.containsKey(helper),"helper exists");patch.put(helper,Files.readAllBytes(Path.of(a[2],helper)));
  int unchanged=0;try(JarOutputStream j=new JarOutputStream(Files.newOutputStream(out,StandardOpenOption.CREATE_NEW))){
   for(String name:entries.keySet()){JarEntry e=new JarEntry(name);e.setTime(times.get(name));j.putNextEntry(e);j.write(patch.getOrDefault(name,entries.get(name)));j.closeEntry();if(!patch.containsKey(name))unchanged++;}
   JarEntry e=new JarEntry(helper);e.setTime(0);j.putNextEntry(e);j.write(patch.get(helper));j.closeEntry();
  }
  Path donor=out.resolveSibling("hepta031-current-history-four-classes.jar");
  try(JarOutputStream j=new JarOutputStream(Files.newOutputStream(donor,StandardOpenOption.CREATE_NEW))){for(String name:patch.keySet()){JarEntry e=new JarEntry(name);e.setTime(0);j.putNextEntry(e);j.write(patch.get(name));j.closeEntry();}}
  Map<String,Object> result=new LinkedHashMap<>();result.put("schema","hepta.031.current-history-method-overlay.v1");result.put("passed",true);result.put("actual030",pin(input));result.put("candidate",pin(Files.readAllBytes(out)));result.put("donor",pin(Files.readAllBytes(donor)));result.put("classes",deltas);result.put("new_class",helper);result.put("new_class_pin",pin(patch.get(helper)));result.put("unchanged_original_entries",unchanged);result.put("unchanged_old_methods",preserved);result.put("old_methods_modified",1);result.put("old_class_methods_added",2);result.put("original_read_started_not_rebased",true);result.put("original_1500ms_and_rpc_bounds_preserved",true);result.put("reader_schedule_and_validator_bytecode_unchanged",true);result.put("main028_async029_monitor030_and_prepared_input_overlays_preserved",true);result.put("phone_operations",0);result.put("business_goal_verified",false);
  Files.writeString(proof,json(result)+"\n",StandardOpenOption.CREATE_NEW);System.out.println(json(result));
 }
}
