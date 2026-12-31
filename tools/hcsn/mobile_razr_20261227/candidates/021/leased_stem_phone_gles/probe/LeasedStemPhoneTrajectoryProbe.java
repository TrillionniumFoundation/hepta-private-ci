package org.trillionnium.hepta.hcsn.renewal;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import org.json.*;

/** Explicit standalone shell numeric probe. No App, UI, target, or input API.
 * Real source-linked episodes are teacher-forced. Expected arrays are comparison
 * oracles only; all production matrices execute through the GLES backend. */
public final class LeasedStemPhoneTrajectoryProbe {
 static final String MODEL="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
 static final String PHONE="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
 static final String FIXTURE="c13b14c786d495ced1808c9652dc63203e2681174a973c0c6e751f6e0434c1fc";
 static final String EVENTS="57f7f8ce523f6bb6877be7cee56a2dcdf9049072198cdd62f6b2fa032bb65196";
 static final String REFERENCE="4bea1fff93f03384747e9cff9aea5892767f9a1e356c25865513ebf93e8f1d1b";
 static final String PLAN="473116c34804a9b54db06eafab42ce3858e0f83ead2029f3502fecc9459e64f8";
 static final String CORE="58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09";
 static final double ATOL=3e-5,RTOL=3e-5,SUPPORT=.5,MARGIN=.1;
 static int checks,scalars;
 static final class Episode {String id;int first,count;boolean complete;}
 static final class Row {
  String commitment;int episode,parent,kind,ordinal,index,receipt;boolean selected;
  long originalAt,cursor,receiptCursor;double elapsed,physical;
  double[] x,state,features,original,phone;
 }
 static final class Pair {int selected,head,sibling,siblingHead;String fact;}
 static final class Fixture {Episode[] episodes;Row[] rows;Pair[] pairs;}
 static void need(boolean v,String code){if(!v)throw new IllegalStateException(code);checks++;}
 static String sha(byte[] b)throws Exception{
  StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))
   s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();
 }
 static String text(DataInputStream d)throws Exception{
  int n=d.readInt();need(n>0&&n<=1024,"bounded ASCII text");byte[] b=new byte[n];d.readFully(b);
  for(byte x:b)need(x>0&&x<127,"ASCII text");return new String(b,StandardCharsets.US_ASCII);
 }
 static boolean bool(DataInputStream d)throws Exception{int b=d.readUnsignedByte();need(b<=1,"canonical boolean");return b==1;}
 static double[] values(DataInputStream d,int n)throws Exception{
  double[] a=new double[n];for(int i=0;i<n;i++){a[i]=d.readDouble();need(Double.isFinite(a[i]),"finite fixture value");}return a;
 }
 static Fixture readFixture(byte[] raw)throws Exception{
  need(raw!=null&&raw.length>150000&&raw.length<=262144,"bounded historical fixture");
  DataInputStream d=new DataInputStream(new ByteArrayInputStream(raw));byte[] magic=new byte[8];d.readFully(magic);
  need(Arrays.equals(magic,"HPSGPU01".getBytes(StandardCharsets.US_ASCII)),"historical fixture format");
  for(String h:new String[]{MODEL,PHONE,EVENTS,REFERENCE,PLAN,CORE})need(text(d).equals(h),"fixed original source identity");
  for(int n:new int[]{32,316,71,28,28,3,41})need(d.readInt()==n,"explicit original dimensions and rows");
  for(double x:new double[]{ATOL,RTOL,SUPPORT,MARGIN})need(Double.doubleToLongBits(d.readDouble())==Double.doubleToLongBits(x),"unchanged declared criteria");
  Fixture f=new Fixture();f.episodes=new Episode[3];int end=0,complete=0;Set<String> ids=new HashSet<>();
  for(int i=0;i<3;i++){
   Episode ep=new Episode();ep.id=text(d);ep.first=d.readInt();ep.count=d.readInt();ep.complete=bool(d);
   need(ep.id.matches("[0-9a-f]{64}")&&ids.add(ep.id)&&ep.first==end&&ep.count>0,"contiguous unique episodes");
   end+=ep.count;if(ep.complete)complete++;f.episodes[i]=ep;
  }
  need(end==41&&complete==2,"exact recorded episode closure");
  f.rows=new Row[41];Set<String> commitments=new HashSet<>();int candidates=0,receipts=0;
  for(int i=0;i<41;i++){
   Row r=new Row();r.commitment=text(d);r.episode=d.readInt();r.parent=d.readInt();r.kind=d.readInt();r.ordinal=d.readInt();r.index=d.readInt();
   r.selected=bool(d);r.originalAt=d.readLong();r.elapsed=d.readDouble();r.cursor=d.readLong();r.physical=d.readDouble();
   r.receipt=d.readInt();r.receiptCursor=d.readLong();
   need(r.commitment.matches("[0-9a-f]{64}")&&commitments.add(r.commitment),"unique numeric row");
   need(r.episode>=0&&r.episode<3&&i>=f.episodes[r.episode].first
     &&i<f.episodes[r.episode].first+f.episodes[r.episode].count,"exact row episode");
   need(r.parent>=-1&&r.parent<i&&(r.parent<0||f.rows[r.parent].episode==r.episode),"prior same-episode parent only");
   need(r.originalAt>=0&&r.ordinal>=0&&r.ordinal<256&&Double.isFinite(r.elapsed)&&r.elapsed>=0&&r.elapsed<=1e6,"original row clock");
   Row parent=r.parent<0?null:f.rows[r.parent];long cursor=parent==null?0:parent.cursor;double time=parent==null?0:parent.physical;
   need(r.cursor==cursor+1&&Double.isFinite(r.physical)&&r.physical>=0
     &&Double.doubleToLongBits(time+r.elapsed)==Double.doubleToLongBits(r.physical),"unchanged F64 event clock");
   need(r.receipt>=-1&&r.receipt<=1&&(r.receipt==0?r.receiptCursor==-1:r.receiptCursor>=0&&r.receiptCursor<r.cursor),"bounded fact frontier");
   r.x=values(d,32);r.state=values(d,316);r.features=values(d,71);r.original=values(d,28);r.phone=values(d,28);
   for(double x:r.x)need(Math.abs(x)<=1,"numeric input box");
   for(double x:r.state)need(x>=-1e-12&&x<=1+1e-12,"F64 state box");
   if(r.kind==1){
    candidates++;need(r.index>=0&&r.index<64&&r.x[0]==0&&r.x[31]==1,"candidate has no receipt fact");
    for(double x:r.x)need(x>=0,"nonnegative old numeric candidate");
    need(r.receipt==(parent==null?0:parent.receipt)&&r.receiptCursor==(parent==null?-1:parent.receiptCursor),"candidate cannot invent fact");
   }else{
    receipts++;need(r.kind==2&&r.index==-1&&!r.selected&&(r.x[0]==1||r.x[0]==-1),"receipt source row");
    for(int j=1;j<32;j++)need(r.x[j]==0,"receipt-only input vector");
    need(r.receipt==(int)r.x[0]&&r.receiptCursor==cursor,"actual receipt frontier");
   }
   for(int h=0;h<28;h++)if(h<21||h>23)need(r.phone[h]==0,"untrained phone row stays zero");
   f.rows[i]=r;
  }
  need(candidates==28&&receipts==13,"actual candidate and receipt inventory");
  need(d.readInt()==5,"exact independently verified holdout pair count");f.pairs=new Pair[5];Set<Integer> selected=new HashSet<>();
  for(int i=0;i<5;i++){
   Pair p=new Pair();p.selected=d.readInt();p.head=d.readInt();p.sibling=d.readInt();p.siblingHead=d.readInt();p.fact=text(d);
   need(p.selected>=0&&p.selected<41&&p.sibling>=0&&p.sibling<41&&p.selected!=p.sibling&&selected.add(p.selected),"unique primary pair");
   Row a=f.rows[p.selected],b=f.rows[p.sibling];
   need(a.kind==1&&b.kind==1&&a.selected&&!b.selected&&a.episode==b.episode&&a.ordinal==b.ordinal
     &&a.parent==b.parent&&a.originalAt==b.originalAt,"original same-event sibling relation");
   need(p.head>=21&&p.head<=23&&p.siblingHead==20&&p.fact.matches("[0-9a-f]{64}"),"typed holdout coordinate and fact");
   need(a.phone[p.head]>=SUPPORT&&a.phone[p.head]-b.phone[p.siblingHead]>=MARGIN,"frozen CPU reference criteria");
   f.pairs[i]=p;
  }
  need(d.read()==-1,"no trailing fixture bytes");return f;
 }
 static double compare(double[] actual,double[] expected,String label){
  need(actual.length==expected.length,"complete "+label);double max=0;
  for(int i=0;i<actual.length;i++){
   need(Double.isFinite(actual[i]),"finite "+label);double diff=Math.abs(actual[i]-expected[i]);
   need(diff<=ATOL+RTOL*Math.abs(expected[i]),"numeric residual "+label);max=Math.max(max,diff);scalars++;
  }
  return max;
 }
 static long count(String diagnostics,String key){
  String marker=";"+key+"=";int i=diagnostics.indexOf(marker);need(i>=0,"actual driver counter "+key);
  i+=marker.length();int end=diagnostics.indexOf(';',i);return Long.parseLong(diagnostics.substring(i,end<0?diagnostics.length():end));
 }
 public static void main(String[] args)throws Exception{
  long begun=System.nanoTime();JSONObject report=new JSONObject().put("schema","hepta.renewal-gles-phone.trajectory-numeric-probe.v1")
   .put("selected_for_business",false).put("teacher_forced_parent_graph",true).put("new_model_operated_app",false)
   .put("ui_inputs",0).put("virtual_displays_created",0).put("hard_driver_preemption",false)
   .put("phone_head_abi",LeasedStemPhoneGlesMixed.PHONE_HEAD_ABI);
  LeasedStemPhoneGlesMixed model=null;boolean initializationAttempted=false,numeric=false,cleanup=false;int completed=0;
  double stateError=0,featureError=0,stemError=0,phoneError=0;JSONArray primary=new JSONArray();
  try{
   need(args.length==7,"model/modelSHA/phone/phoneSHA/fixture/fixtureSHA/budgetMillis");
   need(MODEL.equals(args[1])&&PHONE.equals(args[3])&&FIXTURE.equals(args[5]),"frozen CLI identities");
   long ms=Long.parseLong(args[6]);need(ms>=1000&&ms<=120000,"bounded numeric-only budget");
   long deadline=System.nanoTime()+ms*1000000L;
   byte[] raw=Files.readAllBytes(Paths.get(args[0])),head=Files.readAllBytes(Paths.get(args[2])),input=Files.readAllBytes(Paths.get(args[4]));
   need(sha(raw).equals(MODEL)&&sha(head).equals(PHONE)&&sha(input).equals(FIXTURE),"exact staged bytes");
   Fixture f=readFixture(input);
   report.put("model_sha256",MODEL).put("phone_head_sha256",PHONE).put("fixture_sha256",FIXTURE)
    .put("source_events_sha256",EVENTS).put("frozen_CPU_reference_sha256",REFERENCE).put("source_plan_sha256",PLAN)
    .put("original_budget_ms",ms).put("episode_count",3).put("expected_rows",41).put("candidate_rows",28).put("receipt_rows",13);
   need(System.nanoTime()<deadline,"original budget before allocation");initializationAttempted=true;
   model=LeasedStemPhoneGlesMixed.loadStandalone(raw,MODEL,head,PHONE,deadline);
   need(CORE.equals(model.portableCorePayloadSha256())&&PHONE.equals(model.phoneHeadSha256()),"actual backend identity");
   report.put("runtime_profile",model.runtimeProfile()).put("model_id",model.modelId()).put("core_id",model.coreId())
    .put("phone_head_id",model.phoneHeadId()).put("backend",LeasedStemPhoneGlesMixed.BACKEND);
   LeasedStemPhoneGlesMixed.State[] states=new LeasedStemPhoneGlesMixed.State[41];double[][] phone=new double[41][];
   for(int i=0;i<41;i++){
    Row r=f.rows[i];LeasedStemPhoneGlesMixed.State parent=r.parent<0?model.initial():states[r.parent];
    double[] before=parent.packed();
    LeasedStemPhoneGlesMixed.Result value=model.step(r.x,parent,r.elapsed,deadline);
    need(Arrays.equals(before,parent.packed()),"original parent not mutated");
    LeasedStemPhoneGlesMixed.State next=value.state();states[i]=next;phone[i]=value.phoneOutput();
    need(next.coreId().equals(model.coreId())&&next.cursor()==r.cursor&&next.receipt()==r.receipt
      &&next.receiptCursor()==r.receiptCursor&&Double.doubleToLongBits(next.physicalTime())==Double.doubleToLongBits(r.physical),"exact state clock and receipt");
    stateError=Math.max(stateError,compare(next.packed(),r.state,"state316"));
    featureError=Math.max(featureError,compare(value.features(),r.features,"features71"));
    stemError=Math.max(stemError,compare(value.output(),r.original,"original stem output28"));
    phoneError=Math.max(phoneError,compare(phone[i],r.phone,"independent phone output28"));
    for(int h=0;h<28;h++)if(h<21||h>23)need(phone[i][h]==0,"GPU untrained rows unchanged");
    completed++;
   }
   for(int i=0;i<f.pairs.length;i++){
    Pair p=f.pairs[i];double score=phone[p.selected][p.head],other=phone[p.sibling][p.siblingHead];
    boolean good=score>=SUPPORT&&score-other>=MARGIN;need(good,"original frozen holdout criterion on GPU values");
    primary.put(new JSONObject().put("pair_index",i).put("coordinate",p.head).put("score",score)
     .put("sibling_score",other).put("margin",score-other).put("criteria_pass",good));
   }
   String diagnostics=model.kernelDiagnostics();need(count(diagnostics,"dispatchAttempts")==451&&count(diagnostics,"completedDense")==451,"eleven actual dense calls per original row");
   need(completed==41&&scalars==18163&&System.nanoTime()<deadline,"complete original bounded numeric replay");numeric=true;
  }catch(Throwable error){
   report.put("error_type",error.getClass().getName()).put("error",String.valueOf(error.getMessage()));
   if(model!=null)model.requestRetirement();
  }finally{
   if(model!=null){
    try{model.close();}catch(Throwable error){report.put("cleanup_error",error.getClass().getName()+":"+String.valueOf(error.getMessage()));}
    cleanup=model.cleanupKnown();report.put("kernel_diagnostics",model.kernelDiagnostics());
   }else cleanup=!initializationAttempted;
  }
  report.put("numeric_pass",numeric).put("cleanup_known",cleanup).put("pass",numeric&&cleanup)
   .put("rows_completed",completed).put("numeric_scalars_compared",scalars).put("expected_dense_calls",451)
   .put("max_state_abs_error",stateError).put("max_feature_abs_error",featureError)
   .put("max_original_output_abs_error",stemError).put("max_phone_output_abs_error",phoneError)
   .put("atol",ATOL).put("rtol",RTOL).put("primary_holdout_pairs",primary)
   .put("support_threshold",SUPPORT).put("minimum_margin",MARGIN).put("scores_are_probabilities",false)
   .put("assertions",checks).put("elapsed_ms",(System.nanoTime()-begun)/1000000.0);
  System.out.println(report.toString());if(!(numeric&&cleanup))System.exit(2);
 }
}
