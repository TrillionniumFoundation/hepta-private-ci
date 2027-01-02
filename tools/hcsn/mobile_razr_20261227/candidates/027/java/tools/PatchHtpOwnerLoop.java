import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.ClassVisitor;
import jdk.internal.org.objectweb.asm.ClassWriter;
import jdk.internal.org.objectweb.asm.MethodVisitor;
import jdk.internal.org.objectweb.asm.Opcodes;
import jdk.internal.org.objectweb.asm.tree.AbstractInsnNode;
import jdk.internal.org.objectweb.asm.tree.InsnList;
import jdk.internal.org.objectweb.asm.tree.MethodInsnNode;
import jdk.internal.org.objectweb.asm.tree.MethodNode;
import jdk.internal.org.objectweb.asm.tree.TypeInsnNode;
import jdk.internal.org.objectweb.asm.tree.VarInsnNode;

/** HOST build tool. Amend one existing method of an explicitly pinned real
 * classes JAR, preserving every other entry including the actual frozen Run.
 * This is not an Android/phone qualification tool. No input JAR is bundled. */
public final class PatchHtpOwnerLoop {
    private static final String OWNER="org/trillionnium/hepta/local/GeneralAppSession";
    private static final String METHOD="startWorker";
    private static final String DESC="(L"+OWNER+"$Operation;Ljava/lang/String;)V";
    private static final String TARGET=OWNER+".class";
    private static final String HELPER="org/trillionnium/hepta/local/GeneralAppHtpOwnerLoop";
    private static void need(boolean ok,String why){
        if(!ok)throw new IllegalStateException(why);
    }
    private static String sha(byte[] raw)throws Exception{
        byte[] value=MessageDigest.getInstance("SHA-256").digest(raw);StringBuilder out=new StringBuilder();
        for(byte b:value)out.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
        return out.toString();
    }
    private static AbstractInsnNode previous(AbstractInsnNode node){
        AbstractInsnNode value=node.getPrevious();
        while(value!=null&&value.getOpcode()<0)value=value.getPrevious();
        return value;
    }
    private static byte[] patch(byte[] original)throws Exception{
        ClassReader reader=new ClassReader(original);
        need(reader.getClassName().equals(OWNER),"exact original Session class required");
        ClassWriter writer=new ClassWriter(reader,ClassWriter.COMPUTE_MAXS);
        final int[] changed={0};
        reader.accept(new ClassVisitor(Opcodes.ASM8,writer){
            @Override public MethodVisitor visitMethod(int access,String name,String descriptor,
                    String signature,String[] exceptions){
                MethodVisitor destination=super.visitMethod(access,name,descriptor,signature,exceptions);
                if(!name.equals(METHOD)||!descriptor.equals(DESC))return destination;
                need((access&Opcodes.ACC_STATIC)==0&&(access&Opcodes.ACC_PRIVATE)!=0,
                        "original private instance worker method required");
                return new MethodNode(Opcodes.ASM8,access,name,descriptor,signature,exceptions){
                    @Override public void visitEnd(){
                        super.visitEnd();
                        MethodInsnNode constructor=null;int matches=0;
                        for(AbstractInsnNode node=instructions.getFirst();node!=null;node=node.getNext()){
                            if(node instanceof MethodInsnNode){
                                MethodInsnNode call=(MethodInsnNode)node;
                                need(!call.owner.equals(HELPER),"owner loop already amended");
                                if(call.getOpcode()==Opcodes.INVOKESPECIAL&&call.owner.equals("java/lang/Thread")
                                        &&call.name.equals("<init>")
                                        &&call.desc.equals("(Ljava/lang/Runnable;Ljava/lang/String;)V")){
                                    constructor=call;matches++;
                                }
                            }
                        }
                        need(matches==1&&constructor!=null,"one original Thread constructor required");
                        AbstractInsnNode nameArg=previous(constructor),operationArg=previous(nameArg),
                                duplicate=previous(operationArg),allocation=previous(duplicate);
                        need(nameArg instanceof VarInsnNode&&nameArg.getOpcode()==Opcodes.ALOAD
                                &&((VarInsnNode)nameArg).var==2
                                &&operationArg instanceof VarInsnNode&&operationArg.getOpcode()==Opcodes.ALOAD
                                &&((VarInsnNode)operationArg).var==1
                                &&duplicate!=null&&duplicate.getOpcode()==Opcodes.DUP
                                &&allocation instanceof TypeInsnNode&&allocation.getOpcode()==Opcodes.NEW
                                &&((TypeInsnNode)allocation).desc.equals("java/lang/Thread"),
                                "actual original worker allocation operands differ");
                        InsnList insertion=new InsnList();
                        insertion.add(new MethodInsnNode(Opcodes.INVOKESTATIC,HELPER,"wrap",
                                "(Ljava/lang/Runnable;)Ljava/lang/Runnable;",false));
                        instructions.insert(operationArg,insertion);
                        changed[0]++;accept(destination);
                    }
                };
            }
        },0);
        need(changed[0]==1,"exactly one existing worker method must change");
        byte[] result=writer.toByteArray();
        compareClass(original,result);
        return result;
    }
    private static final class ClassParts {
        final byte[] raw;final String[] utf;int p;
        int poolCount,poolEnd,bodyEnd;
        byte[] headerAndFields;
        final Map<String,byte[]> methods=new LinkedHashMap<>(),attributes=new LinkedHashMap<>();
        ClassParts(byte[] raw)throws Exception{
            this.raw=raw;p=8;poolCount=u2();utf=new String[poolCount];
            for(int i=1;i<poolCount;i++){
                int tag=u1();
                switch(tag){
                    case 1:{
                        int begin=p,length=u2();skip(length);
                        utf[i]=new DataInputStream(new ByteArrayInputStream(raw,begin,length+2)).readUTF();break;
                    }
                    case 3:case 4:skip(4);break;
                    case 5:case 6:skip(8);i++;break;
                    case 7:case 8:case 16:case 19:case 20:skip(2);break;
                    case 9:case 10:case 11:case 12:case 17:case 18:skip(4);break;
                    case 15:skip(3);break;
                    default:throw new IllegalStateException("unsupported constant pool tag "+tag);
                }
            }
            poolEnd=p;skip(6);int interfaces=u2();skip(interfaces*2);
            int fields=u2();for(int i=0;i<fields;i++)member(null);
            bodyEnd=p;headerAndFields=Arrays.copyOfRange(raw,poolEnd,bodyEnd);
            int count=u2();for(int i=0;i<count;i++)member(methods);
            int attributesCount=u2();
            for(int i=0;i<attributesCount;i++){
                String name=utf[u2()];int length=u4();int begin=p;skip(length);
                need(name!=null&&!attributes.containsKey(name),"duplicate/unknown class attribute");
                attributes.put(name,Arrays.copyOfRange(raw,begin,p));
            }
            need(p==raw.length,"unparsed class tail");
        }
        int u1(){need(p<raw.length,"truncated class");return raw[p++]&255;}
        int u2(){return (u1()<<8)|u1();}
        int u4(){long n=((long)u2()<<16)|u2();need(n<=Integer.MAX_VALUE,"oversized class attribute");return (int)n;}
        void skip(int n){need(n>=0&&n<=raw.length-p,"class bounds");p+=n;}
        void member(Map<String,byte[]> values){
            int begin=p;skip(2);int name=u2(),descriptor=u2(),count=u2();
            for(int i=0;i<count;i++){skip(2);skip(u4());}
            if(values!=null){
                String key=utf[name]+utf[descriptor];
                need(utf[name]!=null&&utf[descriptor]!=null&&!values.containsKey(key),"duplicate/unknown method");
                values.put(key,Arrays.copyOfRange(raw,begin,p));
            }
        }
    }
    private static void compareClass(byte[] original,byte[] result)throws Exception{
        ClassParts before=new ClassParts(original),after=new ClassParts(result);
        need(Arrays.equals(Arrays.copyOfRange(original,0,8),Arrays.copyOfRange(result,0,8))
                &&after.poolCount>=before.poolCount
                &&Arrays.equals(Arrays.copyOfRange(original,10,before.poolEnd),
                                Arrays.copyOfRange(result,10,10+before.poolEnd-10)),
                "original constant pool prefix/version changed");
        need(Arrays.equals(before.headerAndFields,after.headerAndFields),"original Session fields/header changed");
        need(before.methods.keySet().equals(after.methods.keySet()),"method inventory changed");
        for(String key:before.methods.keySet()){
            if(key.equals(METHOD+DESC))need(!Arrays.equals(before.methods.get(key),after.methods.get(key)),"worker unchanged");
            else need(Arrays.equals(before.methods.get(key),after.methods.get(key)),"non-worker method bytes changed: "+key);
        }
        need(before.attributes.keySet().equals(after.attributes.keySet()),"class attribute inventory changed");
        for(String key:before.attributes.keySet())
            need(Arrays.equals(before.attributes.get(key),after.attributes.get(key)),"class attribute changed: "+key);
    }
    private static Map<String,byte[]> entries(byte[] jar)throws Exception{
        Map<String,byte[]> result=new LinkedHashMap<>();long total=0;
        try(ZipInputStream stream=new ZipInputStream(new ByteArrayInputStream(jar))){
            ZipEntry item;
            while((item=stream.getNextEntry())!=null){
                String name=item.getName();
                need(!name.startsWith("/")&&!name.contains("..")&&!name.contains("\\")
                        &&!result.containsKey(name)&&result.size()<20000,"ordinary unique JAR entries required");
                need(!name.matches("(?i)META-INF/.*\\.(SF|RSA|DSA|EC)"),"signed JAR must not be rewritten");
                byte[] bytes=stream.readNBytes(32*1024*1024+1);total+=bytes.length;
                need(bytes.length<=32*1024*1024&&total<=256L*1024*1024,"bounded classes JAR required");
                result.put(name,bytes);
            }
        }
        return result;
    }
    public static void main(String[] args)throws Exception{
        need(args.length==3,"usage: PatchHtpOwnerLoop actual-classes.jar exact-sha256 new-output.jar");
        Path input=Path.of(args[0]),output=Path.of(args[2]);String expected=args[1];
        need(expected.matches("[0-9a-f]{64}")&&Files.isRegularFile(input)&&Files.size(input)<=128L*1024*1024,
                "frozen actual original JAR input required");
        byte[] raw=Files.readAllBytes(input);need(sha(raw).equals(expected),"original JAR SHA256 differs");
        Map<String,byte[]> original=entries(raw);
        need(original.containsKey(TARGET)&&original.containsKey(OWNER+"$Run.class")
                &&original.containsKey("org/trillionnium/hepta/local/LocalModelEngine.class")
                &&!original.containsKey("classes.dex"),"actual App classes JAR required");
        byte[] changed=patch(original.get(TARGET));
        ByteArrayOutputStream memory=new ByteArrayOutputStream();
        try(ZipOutputStream archive=new ZipOutputStream(memory)){
            for(Map.Entry<String,byte[]> item:original.entrySet()){
                ZipEntry entry=new ZipEntry(item.getKey());entry.setTime(0);
                archive.putNextEntry(entry);archive.write(item.getKey().equals(TARGET)?changed:item.getValue());archive.closeEntry();
            }
        }
        byte[] prepared=memory.toByteArray();Map<String,byte[]> checked=entries(prepared);
        need(checked.keySet().equals(original.keySet()),"JAR inventory changed");
        for(String name:original.keySet())
            need(Arrays.equals(checked.get(name),name.equals(TARGET)?changed:original.get(name)),
                    "unexpected changed JAR entry: "+name);
        Files.write(output,prepared,StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE);
        need(Arrays.equals(Files.readAllBytes(output),prepared),"output JAR readback differs");
        String report="{\n  \"schema\": \"hepta.027-owner-loop-method-amendment.v1\",\n"
                +"  \"input_sha256\": \""+expected+"\",\n"
                +"  \"output_sha256\": \""+sha(prepared)+"\",\n"
                +"  \"original_class_sha256\": \""+sha(original.get(TARGET))+"\",\n"
                +"  \"amended_class_sha256\": \""+sha(changed)+"\",\n"
                +"  \"changed_entries\": 1,\n  \"non_worker_methods_byte_identical\": true,\n"
                +"  \"original_run_nested_classes_byte_identical\": true,\n"
                +"  \"original_fields_and_class_attributes_preserved\": true,\n"
                +"  \"owner_loop_helper_bundled_by_this_tool\": false,\n"
                +"  \"apk_built\": false,\n  \"android_executed\": false,\n"
                +"  \"htp_executed\": false,\n  \"app_integration_qualified\": false\n}\n";
        Files.writeString(Path.of(args[2]+".json"),report,StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE);
        System.out.print(report);
    }
}
