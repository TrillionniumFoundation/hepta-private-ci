import java.nio.file.*;
import java.util.jar.*;
/** Prove the HOST fixture executes the unmodified production error methods. */
public final class VerifyErrorFixtureIdentity {
 public static void main(String[] args)throws Exception{
  ApplyReadOnlyErrorOverlay.need(args.length==4,"old production, old fixture, new production, new fixture");int checks=0;
  for(int pair=0;pair<4;pair+=2)try(JarFile production=new JarFile(args[pair]);JarFile fixture=new JarFile(args[pair+1])){
   for(String name:new String[]{ApplyReadOnlyErrorOverlay.SESSION,ApplyReadOnlyErrorOverlay.RUN}){
    var actual=ApplyReadOnlyErrorOverlay.read(ApplyReadOnlyErrorOverlay.entry(production,name));
    var observed=ApplyReadOnlyErrorOverlay.read(ApplyReadOnlyErrorOverlay.entry(fixture,name));
    String[] methods=name.equals(ApplyReadOnlyErrorOverlay.SESSION)?new String[]{"lambda$start$1"}:new String[]{"closeAndPublish","lambda$start$0"};
    for(String method:methods){ApplyReadOnlyErrorOverlay.need(ApplyReadOnlyErrorOverlay.semantic(ApplyReadOnlyErrorOverlay.method(actual,method)).equals(ApplyReadOnlyErrorOverlay.semantic(ApplyReadOnlyErrorOverlay.method(observed,method))),"HOST fixture changed tested production method "+name+"."+method);checks++;}
   }
   if(pair==2){byte[] actual=ApplyReadOnlyErrorOverlay.entry(production,ApplyReadOnlyErrorOverlay.NEW),observed=ApplyReadOnlyErrorOverlay.entry(fixture,ApplyReadOnlyErrorOverlay.NEW);ApplyReadOnlyErrorOverlay.need(java.util.Arrays.equals(actual,observed),"new diagnostic helper was substituted in fixture");checks++;}
  }
  System.out.println("{\"schema\":\"hepta.readonly032.tested-production-method-identity.v1\",\"passed\":true,\"checks\":"+checks+",\"phone_operations\":0}");
 }
}
