import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.jar.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Exact three-method overlay; every other actual031 method/entry is retained. */
public final class ApplyReadOnlyErrorOverlay {
 static final String P="org/trillionnium/hepta/local/",SESSION=P+"ExplicitReadOnlySession",RUN=SESSION+"$Run",NEW=P+"ExplicitReadOnlyErrorEvidence";
 static final String ACTUAL="0adea4181c11ad099144d8d89c34f19576ffd38dccacfb2d7f1b690067cf4ab7";
 static void need(boolean ok,String reason){if(!ok)throw new IllegalStateException(reason);}
 static String hash(byte[] bytes)throws Exception{StringBuilder s=new StringBuilder();for(byte b:MessageDigest.getInstance("SHA-256").digest(bytes))s.append(String.format("%02x",b&255));return s.toString();}
 static ClassNode read(byte[] bytes){ClassNode n=new ClassNode(Opcodes.ASM7);new ClassReader(bytes).accept(n,0);return n;}
 static byte[] entry(JarFile j,String name)throws Exception{JarEntry e=j.getJarEntry(name+".class");need(e!=null,"missing class "+name);return j.getInputStream(e).readAllBytes();}
 static MethodNode method(ClassNode c,String name){MethodNode selected=null;for(MethodNode m:c.methods)if(m.name.equals(name)){need(selected==null,"ambiguous method "+name);selected=m;}need(selected!=null,"missing method "+name);return selected;}
 static MethodNode cloneMethod(MethodNode m){MethodNode n=new MethodNode(Opcodes.ASM7,m.access,m.name,m.desc,m.signature,m.exceptions.toArray(new String[0]));m.accept(n);return n;}
 static String semantic(MethodNode m){
  ClassNode holder=new ClassNode(Opcodes.ASM7);holder.version=Opcodes.V1_8;holder.access=Opcodes.ACC_PUBLIC;holder.name="Holder";holder.superName="java/lang/Object";holder.methods.add(cloneMethod(m));
  ClassWriter out=new ClassWriter(0);holder.accept(out);ClassNode c=new ClassNode(Opcodes.ASM7);new ClassReader(out.toByteArray()).accept(c,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);
  Textifier p=new Textifier();c.methods.get(0).accept(new TraceMethodVisitor(p));StringWriter w=new StringWriter();p.print(new PrintWriter(w));return m.access+"\n"+m.desc+"\n"+w;
 }
 static String key(MethodNode m){return m.name+m.desc;}
 static Map<String,String> methods(ClassNode c){Map<String,String> result=new TreeMap<>();for(MethodNode m:c.methods)need(result.put(key(m),semantic(m))==null,"duplicate method");return result;}
 static Map<String,String> fields(ClassNode c){Map<String,String> result=new TreeMap<>();for(FieldNode f:c.fields)need(result.put(f.name,f.access+":"+f.desc+":"+f.signature+":"+f.value)==null,"duplicate field");return result;}
 static String quote(String s){return "\""+s.replace("\\","\\\\").replace("\"","\\\"").replace("\n","\\n")+"\"";}
 public static void main(String[] args)throws Exception{
  need(args.length==5,"actual031, baseline, candidate, fresh output jar, fresh proof required");
  Path output=Path.of(args[3]),proof=Path.of(args[4]);need(!Files.exists(output)&&!Files.exists(proof),"fresh files required");
  need(hash(Files.readAllBytes(Path.of(args[0]))).equals(ACTUAL),"actual031 JAR pin");
  Map<String,byte[]> overlay=new LinkedHashMap<>();int preserved=0,modified=0,added=0,fieldCount=0;List<String> delta=new ArrayList<>();
  try(JarFile actual=new JarFile(args[0]);JarFile baseline=new JarFile(args[1]);JarFile candidate=new JarFile(args[2])){
   need(actual.getJarEntry(NEW+".class")==null,"new diagnostic class absent in actual031");
   for(String name:new String[]{SESSION,RUN}){
    ClassNode a=read(entry(actual,name)),base=read(entry(baseline,name)),fresh=read(entry(candidate,name));
    Map<String,String> before=methods(a),oldFields=fields(a);
    String[] changes=name.equals(SESSION)?new String[]{"lambda$start$1"}:new String[]{"closeAndPublish","lambda$start$0"};Set<String> changedKeys=new HashSet<>();
    for(String change:changes){
     MethodNode original=method(a,change),baseMethod=method(base,change),replacement=method(fresh,change);
     need(semantic(original).equals(semantic(baseMethod)),"affected method differs from actual031 baseline: "+name+"."+change);
     need(original.desc.equals(replacement.desc)&&original.access==replacement.access,"exact changed ABI");
     need(!semantic(original).equals(semantic(replacement)),"expected functional delta missing");
     a.methods.set(a.methods.indexOf(original),cloneMethod(replacement));changedKeys.add(key(original));modified++;delta.add(name+"."+key(original));
    }
    if(name.equals(RUN)){
     Set<String> expected=new HashSet<>(Arrays.asList("firstFailureEvidence","firstFailureMessage","closeFailureEvidence","closeFailureMessage","firstFailureElapsed","closeFailureElapsed"));
     for(FieldNode f:fresh.fields)if(!oldFields.containsKey(f.name)){need(expected.remove(f.name),"unallowlisted field "+f.name);a.fields.add(new FieldNode(Opcodes.ASM7,f.access,f.name,f.desc,f.signature,f.value));fieldCount++;}
     need(expected.isEmpty(),"all six diagnostic fields required");
     for(String add:new String[]{"rememberFirstFailure","diagnosticIdentity","publishFailureEvidence","publishFinalBrokerOutput"}){MethodNode n=method(fresh,add);need(!before.containsKey(key(n)),"new method existed");a.methods.add(cloneMethod(n));added++;}
     for(String unchanged:new String[]{"<init>","start","rpc","save","requireReadActive","window","displayAbsent","appDisplay","record"}){
      need(semantic(method(a,unchanged)).equals(semantic(method(base,unchanged))),"actual baseline drift "+unchanged);
      need(semantic(method(base,unchanged)).equals(semantic(method(fresh,unchanged))),"unexpected donor behavior change "+unchanged);
     }
    }
    ClassWriter writer=new ClassWriter(0);a.accept(writer);byte[] bytes=writer.toByteArray();ClassNode reread=read(bytes);Map<String,String> after=methods(reread),afterFields=fields(reread);
    for(Map.Entry<String,String> e:oldFields.entrySet())need(e.getValue().equals(afterFields.get(e.getKey())),"old field changed");
    for(Map.Entry<String,String> e:before.entrySet())if(!changedKeys.contains(e.getKey())){need(e.getValue().equals(after.get(e.getKey())),"nonallowlisted old method changed "+name+"."+e.getKey());preserved++;}
    for(String change:changes)need(semantic(method(fresh,change)).equals(semantic(method(reread,change))),"merged method differs from donor");
    overlay.put(name+".class",bytes);
   }
   overlay.put(NEW+".class",entry(candidate,NEW));int unchanged=0,total=0;
   try(JarOutputStream out=new JarOutputStream(Files.newOutputStream(output,StandardOpenOption.CREATE_NEW))){
    Enumeration<JarEntry> entries=actual.entries();while(entries.hasMoreElements()){JarEntry e=entries.nextElement();byte[] bytes=overlay.get(e.getName());if(bytes==null){bytes=actual.getInputStream(e).readAllBytes();unchanged++;}JarEntry n=new JarEntry(e.getName());n.setTime(e.getTime());out.putNextEntry(n);out.write(bytes);out.closeEntry();total++;}
    JarEntry n=new JarEntry(NEW+".class");n.setTime(0);out.putNextEntry(n);out.write(overlay.get(NEW+".class"));out.closeEntry();
   }
   try(JarFile result=new JarFile(output.toFile())){Enumeration<JarEntry> entries=actual.entries();while(entries.hasMoreElements()){JarEntry e=entries.nextElement();if(!overlay.containsKey(e.getName()))need(Arrays.equals(actual.getInputStream(e).readAllBytes(),result.getInputStream(result.getJarEntry(e.getName())).readAllBytes()),"unrelated entry changed");}}
   StringBuilder json=new StringBuilder("{\"schema\":\"hepta.readonly032.error-origin-method-overlay.v1\",\"passed\":true,\"phone_qualified\":false,\"phone_operations\":0,\"actual031_sha256\":").append(quote(ACTUAL));
   json.append(",\"modified_methods\":").append(modified).append(",\"added_methods\":").append(added).append(",\"preserved_methods\":").append(preserved).append(",\"additive_fields\":").append(fieldCount).append(",\"original_entries\":").append(total).append(",\"unchanged_entries\":").append(unchanged).append(",\"changed_old_classes\":2,\"new_classes\":1,\"output_jar_sha256\":").append(quote(hash(Files.readAllBytes(output)))).append(",\"entries\":[");
   boolean first=true;for(Map.Entry<String,byte[]> e:overlay.entrySet()){if(!first)json.append(',');first=false;json.append("{\"name\":").append(quote(e.getKey())).append(",\"bytes\":").append(e.getValue().length).append(",\"sha256\":").append(quote(hash(e.getValue()))).append('}');}
   json.append("],\"changed_method_names\":[");first=true;for(String s:delta){if(!first)json.append(',');first=false;json.append(quote(s));}json.append("]}\n");Files.writeString(proof,json.toString(),StandardOpenOption.CREATE_NEW);System.out.print(json);
  }
 }
}
