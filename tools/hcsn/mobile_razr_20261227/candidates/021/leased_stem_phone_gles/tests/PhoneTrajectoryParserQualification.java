package org.trillionnium.hepta.hcsn.renewal;
import java.nio.*;import java.nio.file.*;import java.util.*;import java.security.*;import org.json.*;
import android.opengl.*;
/** Actual probe parser only; HOST mocks prove no GPU allocation by parsing. */
public final class PhoneTrajectoryParserQualification {
 static int checks,rejections;
 interface Mutate{byte[] run(byte[] b)throws Exception;}
 static void ok(boolean v,String m){if(!v)throw new AssertionError(m);checks++;}
 static String sha(byte[] b)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
 static ByteBuffer view(byte[] b){return ByteBuffer.wrap(b).order(ByteOrder.BIG_ENDIAN);}
 static void bad(byte[] raw,String name,String reason,Mutate mutate)throws Exception{
  byte[] x=mutate.run(raw.clone());Throwable got=null;
  try{LeasedStemPhoneTrajectoryProbe.readFixture(x);}catch(java.io.IOException|IllegalStateException e){got=e;}
  ok(got!=null&&(reason==null||String.valueOf(got.getMessage()).contains(reason)),"reject "+name);rejections++;
 }
 public static void main(String[] args)throws Exception{
  byte[] raw=Files.readAllBytes(Paths.get(args[0]));ok(sha(raw).equals(args[1]),"exact pinned trajectory");
  byte[] ob=Files.readAllBytes(Paths.get(args[2]));ok(sha(ob).equals(args[3]),"exact pinned mutation offsets");
  JSONObject offsets=new JSONObject(new String(ob,java.nio.charset.StandardCharsets.UTF_8));
  ok(LeasedStemPhoneTrajectoryProbe.class.getProtectionDomain().getCodeSource().getLocation().toString().equals("file:"+args[4]),"actual probe JAR");
  LeasedStemPhoneTrajectoryProbe.Fixture f=LeasedStemPhoneTrajectoryProbe.readFixture(raw);
  ok(f.rows.length==41&&f.episodes.length==3&&f.pairs.length==5,"actual complete fixture parse");
  int dims=offsets.getJSONObject("header").getInt("dims"),tol=offsets.getJSONObject("header").getInt("tolerances");
  JSONArray rr=offsets.getJSONArray("rows");JSONObject first=rr.getJSONObject(0);int candidate=-1,receipt=-1,cross=-1;
  for(int i=0;i<f.rows.length;i++){if(candidate<0&&f.rows[i].kind==1)candidate=i;if(receipt<0&&f.rows[i].kind==2)receipt=i;
   if(cross<0&&f.rows[i].episode==1)cross=i;}
  final JSONObject c=rr.getJSONObject(candidate),r=rr.getJSONObject(receipt),other=rr.getJSONObject(cross);
  bad(raw,"magic","fixture format",b->{b[0]='X';return b;});
  bad(raw,"source provenance","source identity",b->{b[12]='0';return b;});
  bad(raw,"text length bound","bounded ASCII",b->{view(b).putInt(8,100000);return b;});
  bad(raw,"dimensions","dimensions",b->{view(b).putInt(dims,31);return b;});
  bad(raw,"row count","dimensions",b->{view(b).putInt(dims+24,42);return b;});
  bad(raw,"numeric tolerance","criteria",b->{view(b).putDouble(tol,4e-5);return b;});
  bad(raw,"support threshold","criteria",b->{view(b).putDouble(tol+16,.6);return b;});
  bad(raw,"future self parent","parent only",b->{view(b).putInt(first.getInt("ints")+4,0);return b;});
  bad(raw,"cross-episode parent","parent only",b->{view(b).putInt(other.getInt("ints")+4,0);return b;});
  bad(raw,"invalid boolean","canonical boolean",b->{b[c.getInt("selected")]=2;return b;});
  bad(raw,"negative dt","row clock",b->{view(b).putDouble(first.getInt("elapsed"),-1);return b;});
  bad(raw,"renewed event time","event clock",b->{view(b).putDouble(first.getInt("elapsed"),.125);return b;});
  bad(raw,"future receipt frontier","fact frontier",b->{view(b).putLong(r.getInt("cursor")+20,Long.MAX_VALUE);return b;});
  bad(raw,"invented candidate fact","candidate has no receipt",b->{view(b).putDouble(c.getInt("inputs32"),1);return b;});
  bad(raw,"candidate bias","candidate has no receipt",b->{view(b).putDouble(c.getInt("inputs32")+31*8,0);return b;});
  bad(raw,"receipt semantic features","receipt-only",b->{view(b).putDouble(r.getInt("inputs32")+2*8,.1);return b;});
  bad(raw,"nonfinite state","finite fixture",b->{view(b).putDouble(c.getInt("state316"),Double.NaN);return b;});
  bad(raw,"state box","state box",b->{view(b).putDouble(c.getInt("state316"),2);return b;});
  bad(raw,"untrained output coordinate","untrained phone",b->{view(b).putDouble(c.getInt("phone_output28"),.1);return b;});
  int pairCount=offsets.getInt("pair_count"),pair0=offsets.getJSONArray("pairs").getInt(0);
  bad(raw,"pair count","pair count",b->{view(b).putInt(pairCount,6);return b;});
  bad(raw,"pair aliases","primary pair",b->{view(b).putInt(pair0+8,view(b).getInt(pair0));return b;});
  bad(raw,"untrained primary coordinate","holdout coordinate",b->{view(b).putInt(pair0+4,20);return b;});
  bad(raw,"truncated input",null,b->Arrays.copyOf(b,b.length-1));
  bad(raw,"trailing input","trailing",b->Arrays.copyOf(b,b.length+1));
  ok(EGL14.initializations==0&&GLES31.dispatches==0,"parser never allocates or dispatches GL");
  ok(sha(Files.readAllBytes(Paths.get(args[0]))).equals(args[1]),"original fixture unchanged");
  System.out.println(new JSONObject().put("pass",true).put("checks",checks).put("rejections",rejections)
   .put("phone_calls",0).put("gpu_calls",0).put("actual_parser_loaded",true).put("synthetic_mutations",true));
 }
}
