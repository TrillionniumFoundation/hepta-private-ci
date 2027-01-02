package org.trillionnium.hepta.hcsn.renewal;
import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
/** HOST-only teacher-forced historical replay. No Android APIs or adoption authority. */
public final class PhoneStemHistoricalReplay {
  static final String ABI="hepta.phone-effect-support-28x71.v1";
  static int checks,forwards,adoptions,receiptSteps,discarded;
  static void need(boolean v,String why){checks++;if(!v)throw new IllegalArgumentException(why);}
  static String sha(byte[] b)throws Exception{
    byte[] h=MessageDigest.getInstance("SHA-256").digest(b);
    StringBuilder s=new StringBuilder();for(byte x:h)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();
  }
  static String text(DataInputStream d)throws Exception{
    int n=d.readInt();need(n>0&&n<=4096,"bounded text");byte[] b=new byte[n];d.readFully(b);
    String s=new String(b,StandardCharsets.UTF_8);need(Arrays.equals(b,s.getBytes(StandardCharsets.UTF_8)),"canonical UTF8");return s;
  }
  static String q(String s){
    StringBuilder b=new StringBuilder("\"");
    for(int i=0;i<s.length();i++){char c=s.charAt(i);if(c=='\"'||c=='\\')b.append('\\').append(c);else if(c<32)b.append(String.format(Locale.ROOT,"\\u%04x",(int)c));else b.append(c);}
    return b.append('\"').toString();
  }
  static String arr(double[] x){StringBuilder s=new StringBuilder("[");for(int i=0;i<x.length;i++){if(i>0)s.append(',');s.append(Double.toString(x[i]));}return s.append(']').toString();}
  static byte[] packed(LeasedStemF64.State s)throws Exception{
    ByteArrayOutputStream b=new ByteArrayOutputStream();DataOutputStream d=new DataOutputStream(b);
    d.writeUTF(s.coreId());d.writeLong(s.cursor());d.writeDouble(s.physicalTime());d.writeInt(s.receipt());d.writeLong(s.receiptCursor());
    for(double x:s.packed())d.writeDouble(x);d.flush();return b.toByteArray();
  }
  static String state(LeasedStemF64.State s)throws Exception{return sha(packed(s));}
  static double[] phone(double[] w,double[] x){
    double[] y=new double[28];for(int i=0;i<28;i++){double sum=0;for(int j=0;j<71;j++)sum+=w[i*71+j]*x[j];need(Double.isFinite(sum),"finite phone output");y[i]=sum;}return y;
  }
  static String row(String episode,String event,String kind,String role,int ordinal,int index,
      boolean selected,long at,String parent,LeasedStemF64.Result r,double[] w)throws Exception{
    return "{\"episode_id\":"+q(episode)+",\"event_id\":"+q(event)+",\"kind\":"+q(kind)+",\"role\":"+q(role)
      +",\"ordinal\":"+ordinal+",\"row_index\":"+index+",\"legacy_selected\":"+selected+",\"original_elapsed_ms\":"+at
      +",\"parent_state_sha256\":"+q(parent)+",\"next_state_sha256\":"+q(state(r.state()))
      +",\"state_cursor\":"+r.state().cursor()+",\"state_physical_time\":"+r.state().physicalTime()
      +",\"receipt\":"+r.state().receipt()+",\"receipt_cursor\":"+r.state().receiptCursor()
      +",\"features71\":"+arr(r.features())+",\"original_stem_output28\":"+arr(r.output())
      +",\"phone_output28\":"+arr(phone(w,r.features()))+"}";
  }
  static String candidateRole(String semantic){
    if(semantic.equals("create_note"))return "CREATE";
    if(semantic.equals("title_value"))return "TITLE";
    if(semantic.equals("body_value"))return "BODY";
    if(semantic.equals("reopen_exact_title"))return "REOPEN";
    if(semantic.equals("goal_verified"))return "FINISH";
    if(semantic.equals("dismiss_authentication"))return "DISMISS_AUTHENTICATION";
    throw new IllegalArgumentException("unsupported executed semantic role");
  }
  public static void main(String[] args)throws Exception{
    need(args.length==7,"model,model SHA,input,input SHA,phone weights,weights SHA,actual reference JAR");
    Path actual=Paths.get(LeasedStemF64.class.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
    need(actual.equals(Paths.get(args[6]).toRealPath()),"actual frozen reference CodeSource");
    byte[] model=Files.readAllBytes(Paths.get(args[0]));
    LeasedStemF64 stem=LeasedStemF64.load(model,args[1]);
    need(stem.portableCorePayloadSha256().equals("58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"),"frozen numeric core");
    byte[] input=Files.readAllBytes(Paths.get(args[2]));need(input.length<=65536&&sha(input).equals(args[3]),"bounded exact replay input");
    byte[] weights=Files.readAllBytes(Paths.get(args[4]));need(weights.length==28*71*4&&sha(weights).equals(args[5]),"separate exact F32 phone readout");
    ByteBuffer wb=ByteBuffer.wrap(weights).order(ByteOrder.LITTLE_ENDIAN);double[] w=new double[28*71];
    for(int i=0;i<w.length;i++){
      w[i]=wb.getFloat();need(Double.isFinite(w[i]),"finite stored readout");
      int head=i/71,column=i%71;
      if(head<21||head>23||column==68||column==69)need(w[i]==0,"protected untrained rows and receipt columns");
    }
    DataInputStream d=new DataInputStream(new ByteArrayInputStream(input));byte[] magic=new byte[8];d.readFully(magic);
    need(Arrays.equals(magic,"HPSR0001".getBytes(StandardCharsets.US_ASCII)),"replay format");
    int episodes=d.readInt();need(episodes==2,"exact historical episode count");
    List<String> rows=new ArrayList<>(),transitions=new ArrayList<>(),finals=new ArrayList<>();
    Set<String> eventIds=new HashSet<>(),episodeIds=new HashSet<>();
    for(int ep=0;ep<episodes;ep++){
      String id=text(d);need(id.matches("[0-9a-f]{64}")&&episodeIds.add(id),"unique episode");
      boolean complete=d.readBoolean();long deadline=d.readLong();int count=d.readInt();need(count>0&&count<=256,"bounded event count");
      LeasedStemF64.State adopted=stem.initial();
      LeasedStemF64.Result[] pending=null;String[] pendingRoles=null;boolean[] pendingSelected=null;
      long origin=-1,adoptedAt=-1,last=-1,pendingAt=-1;String pendingId=null;
      int adoptedCount=0,factCount=0;boolean closed=false;
      for(int n=0;n<count;n++){
        int ordinal=d.readInt(),kind=d.readInt();String eid=text(d),semantic=text(d);long at=d.readLong();
        int adoptIndex=d.readInt(),sign=d.readInt();
        need(ordinal==n&&!closed&&eventIds.add(eid),"ordered unique original event");
        need(at>=0&&at>=last&&at<deadline,"original event clock and deadline");
        if(origin<0){origin=at;adoptedAt=at;}last=at;
        String before=state(adopted),adoptedFrom="";int discardedNow=0;
        if(kind==1){
          need(adoptIndex==-1&&sign==0,"candidate has no receipt or adoption");
          int k=d.readInt();need(k>=2&&k<=64,"candidate row count");
          if(pending!=null){discardedNow=pending.length;discarded+=discardedNow;}
          pending=new LeasedStemF64.Result[k];pendingRoles=new String[k];pendingSelected=new boolean[k];
          pendingAt=at;pendingId=eid;int selectedCount=0;
          for(int j=0;j<k;j++){
            String role=text(d);boolean selected=d.readBoolean();if(selected)selectedCount++;
            double[] x=new double[32];for(int z=0;z<32;z++)x[z]=d.readDouble();
            need(x[0]==0&&x[31]==1,"candidate neutral receipt and original bias");
            for(double z:x)need(Double.isFinite(z)&&z>=0&&z<=1,"candidate input box");
            LeasedStemF64.Result r=stem.step(x,adopted,(at-adoptedAt)/1000.0);forwards++;
            need(r.state().receipt()==adopted.receipt()&&r.state().receiptCursor()==adopted.receiptCursor(),"candidate cannot create fact");
            pending[j]=r;pendingRoles[j]=role;pendingSelected[j]=selected;
            rows.add(row(id,eid,"candidate",role,n,j,selected,at,before,r,w));
            need(state(adopted).equals(before),"same parent not mutated");
          }
          need(selectedCount==1,"one original selected row");
        }else if(kind==2||kind==3){
          need(sign==1||sign==-1,"verified signed fact");
          if(adoptIndex>=0){
            need(pending!=null&&adoptIndex<pending.length&&pendingSelected[adoptIndex],"effect links pending original selected row");
            need(pendingRoles[adoptIndex].equals(candidateRole(semantic)),"executed role and effect binding");
            if(kind==3)need(semantic.equals("goal_verified"),"terminal requires original verified goal");
            adopted=pending[adoptIndex].state();adoptedAt=pendingAt;
            adoptedFrom=pendingId+":"+adoptIndex;adoptions++;adoptedCount++;
            discardedNow=pending.length-1;discarded+=discardedNow;pending=null;
          }else{
            need(kind==2&&semantic.equals("leave_created_editor")&&pending==null,"only actual internal BACK has no model branch");
          }
          String receiptParent=state(adopted);
          double[] x=new double[32];x[0]=sign;
          LeasedStemF64.Result r=stem.step(x,adopted,(at-adoptedAt)/1000.0);forwards++;receiptSteps++;factCount++;
          need(r.state().receipt()==sign&&r.state().receiptCursor()==adopted.cursor(),"receipt fact frontier");
          rows.add(row(id,eid,"receipt",semantic,n,-1,false,at,receiptParent,r,w));
          adopted=r.state();adoptedAt=at;
          if(kind==3)closed=true;
        }else{
          need((kind==4||kind==5)&&adoptIndex==-1&&sign==0,"retired and unknown are neutral");
          if(pending!=null){discardedNow=pending.length;discarded+=discardedNow;pending=null;}
          need(state(adopted).equals(before),"neutral event cannot advance or erase state");
          if(kind==5)closed=true;
        }
        need(Math.abs(adopted.physicalTime()-(adoptedAt-origin)/1000.0)<1e-10,"original cumulative physical clock");
        transitions.add("{\"episode_id\":"+q(id)+",\"event_id\":"+q(eid)+",\"ordinal\":"+n+",\"kind_code\":"+kind+
          ",\"before_state_sha256\":"+q(before)+",\"after_state_sha256\":"+q(state(adopted))+
          ",\"adopted_candidate\":"+q(adoptedFrom)+",\"discarded_candidate_count\":"+discardedNow+
          ",\"receipt\":"+adopted.receipt()+",\"cursor\":"+adopted.cursor()+",\"original_elapsed_ms\":"+at+"}");
      }
      need(closed&&pending==null,"complete retained episode traversal");
      finals.add("{\"episode_id\":"+q(id)+",\"original_complete_success\":"+complete+
        ",\"state_sha256\":"+q(state(adopted))+",\"cursor\":"+adopted.cursor()+
        ",\"physical_time\":"+adopted.physicalTime()+",\"branch_adoptions\":"+adoptedCount+",\"receipt_steps\":"+factCount+"}");
    }
    need(d.read()==-1,"no trailing replay input");
    System.out.println("{\"schema\":\"hepta.phone-stem.actual-f64-historical-replay.v1\",\"pass\":true,\"phone_head_abi\":"+q(ABI)+
      ",\"kernel_core_id\":"+q(stem.coreId())+",\"kernel_model_id\":"+q(stem.modelId())+",\"runtime_profile\":"+q(stem.runtimeProfile())+
      ",\"kernel_code_source\":"+q(actual.toString())+",\"model_sha256\":"+q(args[1])+",\"input_sha256\":"+q(args[3])+
      ",\"phone_readout_sha256\":"+q(args[5])+",\"checks\":"+checks+",\"kernel_forward_calls\":"+forwards+
      ",\"verified_branch_adoptions\":"+adoptions+",\"receipt_steps\":"+receiptSteps+",\"discarded_branches\":"+discarded+
      ",\"rows\":["+String.join(",",rows)+"],\"transitions\":["+String.join(",",transitions)+"],\"finals\":["+String.join(",",finals)+
      "],\"teacher_forced_historical_replay\":true,\"phone_calls\":0,\"business_action_selected\":false,\"business_adoption_allowed\":false}");
  }
}
