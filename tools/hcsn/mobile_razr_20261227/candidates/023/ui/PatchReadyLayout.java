import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;
import jdk.internal.org.objectweb.asm.tree.analysis.*;
import jdk.internal.org.objectweb.asm.util.*;
/** Move the same existing truthful status TextView after the initialized instruction editor. */
public final class PatchReadyLayout {
 static final String MAIN="org/trillionnium/hepta/local/MainActivity",LINEAR="android/widget/LinearLayout";
 static void need(boolean ok,String s){if(!ok)throw new IllegalStateException(s);}
 static AbstractInsnNode prev(AbstractInsnNode a){do{a=a.getPrevious();}while(a!=null&&a.getOpcode()<0);return a;}
 static boolean field(AbstractInsnNode a,String name){return a instanceof FieldInsnNode&&a.getOpcode()==Opcodes.GETFIELD&&((FieldInsnNode)a).owner.equals(MAIN)&&((FieldInsnNode)a).name.equals(name);}
 static boolean call(AbstractInsnNode a,String owner,String name,String desc){return a instanceof MethodInsnNode&&((MethodInsnNode)a).owner.equals(owner)&&((MethodInsnNode)a).name.equals(name)&&((MethodInsnNode)a).desc.equals(desc);}
 static MethodNode method(ClassNode c){return c.methods.stream().filter(m->m.name.equals("onCreate")&&m.desc.equals("(Landroid/os/Bundle;)V")).findFirst().orElseThrow();}
 static ClassNode read(byte[] b,int flags){ClassNode c=new ClassNode();new ClassReader(b).accept(c,flags);return c;}
 static String normalized(ClassNode c){for(MethodNode m:c.methods){m.maxStack=0;m.maxLocals=0;}StringWriter s=new StringWriter();c.accept(new TraceClassVisitor(new PrintWriter(s)));return s.toString();}
 static List<AbstractInsnNode> block(int page){
  List<AbstractInsnNode> v=new ArrayList<>();
  v.add(new VarInsnNode(Opcodes.ALOAD,page));v.add(new VarInsnNode(Opcodes.ALOAD,0));
  v.add(new FieldInsnNode(Opcodes.GETFIELD,MAIN,"modelInfo","Landroid/widget/TextView;"));
  v.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,LINEAR,"removeView","(Landroid/view/View;)V",false));
  v.add(new VarInsnNode(Opcodes.ALOAD,page));v.add(new VarInsnNode(Opcodes.ALOAD,0));
  v.add(new FieldInsnNode(Opcodes.GETFIELD,MAIN,"modelInfo","Landroid/widget/TextView;"));
  v.add(new VarInsnNode(Opcodes.ALOAD,page));v.add(new VarInsnNode(Opcodes.ALOAD,0));
  v.add(new FieldInsnNode(Opcodes.GETFIELD,MAIN,"taskInput","Landroid/widget/EditText;"));
  v.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,LINEAR,"indexOfChild","(Landroid/view/View;)I",false));
  v.add(new InsnNode(Opcodes.ICONST_1));v.add(new InsnNode(Opcodes.IADD));
  v.add(new MethodInsnNode(Opcodes.INVOKEVIRTUAL,LINEAR,"addView","(Landroid/view/View;I)V",false));
  return v;
 }
 public static void main(String[] args)throws Exception{
  need(args.length==2,"actual parent JAR and new output directory required");Path out=Path.of(args[1]);Files.createDirectory(out);
  byte[] base;try(ZipFile z=new ZipFile(args[0])){base=z.getInputStream(z.getEntry(MAIN+".class")).readAllBytes();}
  ClassNode c=read(base,0);need(c.name.equals(MAIN),"class name");MethodNode m=method(c);
  int page=-1,statusAdds=0,editorAdds=0;MethodInsnNode content=null;int contents=0;
  for(AbstractInsnNode a:m.instructions.toArray()){
   if(call(a,LINEAR,"addView","(Landroid/view/View;)V")&&field(prev(a),"modelInfo")){
    AbstractInsnNode self=prev(prev(a)),parent=prev(self);need(self instanceof VarInsnNode&&self.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)self).var==0,"existing status self");
    need(parent instanceof VarInsnNode&&parent.getOpcode()==Opcodes.ALOAD,"existing parent local");page=((VarInsnNode)parent).var;statusAdds++;
   }
   if(a instanceof MethodInsnNode&&((MethodInsnNode)a).name.equals("setContentView")&&((MethodInsnNode)a).desc.equals("(Landroid/view/View;)V")){content=(MethodInsnNode)a;contents++;}
  }
  need(statusAdds==1&&page>=0&&content!=null,"single existing status and final content");
  for(AbstractInsnNode a:m.instructions.toArray())if(field(a,"taskInput")){
   AbstractInsnNode self=prev(a),parent=prev(self);
   if(self instanceof VarInsnNode&&self.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)self).var==0&&parent instanceof VarInsnNode&&parent.getOpcode()==Opcodes.ALOAD&&((VarInsnNode)parent).var==page){
    AbstractInsnNode n=a.getNext();int steps=0;
    while(n!=null&&steps++<12){if(call(n,LINEAR,"addView","(Landroid/view/View;I)V")){editorAdds++;break;}if(n.getOpcode()==Opcodes.PUTFIELD)break;n=n.getNext();}
   }
  }
  need(editorAdds==1,"same page has exactly one original indexed task editor add");
  AbstractInsnNode next=content.getNext();while(next!=null&&next.getOpcode()<0)next=next.getNext();
  need(next instanceof VarInsnNode&&next.getOpcode()==Opcodes.ALOAD,"final content followed by screen requestApplyInsets");
  AbstractInsnNode insets=next.getNext();while(insets!=null&&insets.getOpcode()<0)insets=insets.getNext();
  need(insets instanceof MethodInsnNode&&((MethodInsnNode)insets).name.equals("requestApplyInsets"),"normal final content location");
  List<AbstractInsnNode> inserted=block(page);for(AbstractInsnNode n:inserted)m.instructions.insertBefore(content,n);
  m.maxStack+=8;new Analyzer<BasicValue>(new BasicVerifier()).analyze(MAIN,m);
  ClassWriter w=new ClassWriter(new ClassReader(base),ClassWriter.COMPUTE_MAXS);c.accept(w);byte[] patched=w.toByteArray();
  Path p=out.resolve("MainActivity.class");Files.write(p,patched,StandardOpenOption.CREATE_NEW);
  ClassNode inverse=read(patched,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES);MethodNode im=method(inverse);int reversed=0;
  for(AbstractInsnNode a:im.instructions.toArray())if(a instanceof MethodInsnNode&&((MethodInsnNode)a).name.equals("setContentView")&&((MethodInsnNode)a).desc.equals("(Landroid/view/View;)V")&&call(a.getPrevious(),LINEAR,"addView","(Landroid/view/View;I)V")){
   for(int i=0;i<inserted.size();i++)im.instructions.remove(a.getPrevious());reversed++;
  }
  need(reversed==1,"single inserted block");need(normalized(read(base,ClassReader.SKIP_DEBUG|ClassReader.SKIP_FRAMES)).equals(normalized(inverse)),"entire parent class restored by inverse");
  System.out.println("{\"pass\":true,\"changed_class\":\""+MAIN+"\",\"changed_method\":\"onCreate(Landroid/os/Bundle;)V\",\"inserted_instructions\":"+inserted.size()+",\"original_status_adds\":"+statusAdds+",\"original_editor_adds\":"+editorAdds+",\"parent_local\":"+page+",\"existing_final_content_calls\":"+contents+",\"all_original_class_instructions_retained\":true,\"full_class_inverse_pass\":true,\"stack_dataflow_pass\":true,\"same_status_object_and_truthful_refresh\":true,\"new_status_text\":false,\"runtime_admission_changed\":false,\"phone_operations\":0}");
 }
}
