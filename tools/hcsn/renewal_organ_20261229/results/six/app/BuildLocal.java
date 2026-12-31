import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
class BuildLocal {
  public static void main(String[] args)throws Exception{
    JavaCompiler compiler=ToolProvider.getSystemJavaCompiler();
    if(compiler==null||compiler.run(null,null,null,args)!=0)throw new IllegalStateException("javac");
  }
}
