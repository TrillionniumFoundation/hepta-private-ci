import java.nio.file.*;
import java.util.*;
import java.io.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.util.*;

/** Exact actual034 method overlay. Other current methods remain the original
 * ClassNode objects, including ProfileRecoveryIdentityConflict diagnostics. */
public final class NullableFence035Overlay {
    private static ClassNode read(byte[] b,int flags){ClassNode n=new ClassNode();new ClassReader(b).accept(n,flags);return n;}
    private static String text(MethodNode m){Textifier t=new Textifier();m.accept(new TraceMethodVisitor(t));StringWriter s=new StringWriter();t.print(new PrintWriter(s));return m.access+" "+m.name+m.desc+" "+m.signature+" "+m.exceptions+"\n"+s;}
    private static Map<String,String> methods(byte[] b){
        Map<String,String> out=new TreeMap<>();
        for(MethodNode m:read(b,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES).methods)out.put(m.name+m.desc,text(m));return out;
    }
    public static void main(String[] args)throws Exception{
        byte[] oldBytes=Files.readAllBytes(Paths.get(args[0])),donorBytes=Files.readAllBytes(Paths.get(args[1]));
        ClassReader reader=new ClassReader(oldBytes);ClassNode old=read(oldBytes,0),donor=read(donorBytes,0);
        if(!old.name.equals(donor.name)||!old.name.equals("org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence"))throw new AssertionError("wrong class");
        Set<String> approved=new HashSet<>(Arrays.asList("requireOmittedProfileActivityProcesses"));
        List<String> touched=new ArrayList<>();
        for(String name:approved){
            List<MethodNode> found=new ArrayList<>();for(MethodNode m:donor.methods)if(m.name.equals(name))found.add(m);
            if(found.size()!=1)throw new AssertionError("missing/ambiguous donor method "+name);
            MethodNode replacement=found.get(0);int position=-1,count=0;
            for(int i=0;i<old.methods.size();i++)if(old.methods.get(i).name.equals(name)){position=i;count++;}
            if(name.equals("neverOriginal")){if(count!=0)throw new AssertionError("unexpected preexisting resolver");old.methods.add(replacement);}
            else{if(count!=1)throw new AssertionError("old method ambiguous "+name);old.methods.set(position,replacement);}
            touched.add(replacement.name+replacement.desc);
        }
        ClassWriter writer=new ClassWriter(reader,0);old.accept(writer);byte[] patched=writer.toByteArray();
        Map<String,String> before=methods(oldBytes),after=methods(patched);int retained=0;
        for(Map.Entry<String,String> e:before.entrySet()){
            String key=e.getKey(),name=key.substring(0,key.indexOf('('));
            if(!approved.contains(name)){
                if(!Objects.equals(e.getValue(),after.get(key)))throw new AssertionError("unapproved method changed: "+key);
                retained++;
            }
        }
        for(String key:after.keySet())if(!before.containsKey(key)&&!approved.contains(key.substring(0,key.indexOf('('))))
            throw new AssertionError("unexpected added method "+key);
        Files.write(Paths.get(args[2]),patched);
        System.out.println("fence_retained_methods="+retained);
        for(String t:touched)System.out.println("fence_approved_method="+t);
        System.out.println("fence_fields_access_interfaces_retained=true");
    }
}
