package org.trillionnium.hepta.background;
import java.util.function.LongSupplier;
/** HOST fixed read-only Binder result fixture. Native dump plumbing is outside this test. */
final class BoundedFrameworkDump {
 static int reads;static String raw;
 static final class Result {final byte[] bytes;final Throwable failure;final boolean timedOut;final long deadline;
 Result(byte[] b,long d){bytes=b;deadline=d;failure=null;timedOut=false;}}
 static Result read(android.os.IBinder binder,String command,long original,LongSupplier source,int maxBytes,Throwable failure,String name)throws Exception{
  if(binder==null||!"recents".equals(command)||raw==null)throw new AssertionError("unexpected HOST Binder request");
  reads++;return new Result(raw.getBytes(java.nio.charset.StandardCharsets.UTF_8),Math.min(original,source.getAsLong()));
 }
}