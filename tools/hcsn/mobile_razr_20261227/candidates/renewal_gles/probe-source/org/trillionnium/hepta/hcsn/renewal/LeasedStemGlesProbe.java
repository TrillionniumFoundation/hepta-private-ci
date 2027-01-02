package org.trillionnium.hepta.hcsn.renewal;

import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Standalone numerical-only entry. No UI, accessibility, Binder input, ADB or model adoption. */
public final class LeasedStemGlesProbe {
    private static final double ATOL=3e-5,RTOL=3e-5;
    private static byte[] read(String path,int bound,String expected)throws Exception {
        if(!expected.matches("[0-9a-f]{64}"))throw new IllegalArgumentException("explicit file digest");
        byte[] raw;
        try(FileInputStream in=new FileInputStream(path);ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] block=new byte[8192];int count;
            while((count=in.read(block))!=-1) {
                if(out.size()+count>bound)throw new IllegalArgumentException("bounded numeric input file");
                out.write(block,0,count);
            }raw=out.toByteArray();
        }
        if(!hash(raw).equals(expected))throw new IllegalArgumentException("numeric input digest mismatch");
        return raw;
    }
    private static String hash(byte[] b)throws Exception {
        StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();
    }
    private static double[] values(ByteBuffer b,int n){double[] a=new double[n];for(int i=0;i<n;i++)a[i]=b.getDouble();return a;}
    private static String text(ByteBuffer b) {
        int n=b.getInt();if(n<=0||n>1024||n>b.remaining())throw new IllegalArgumentException("fixture text");
        byte[] raw=new byte[n];b.get(raw);return new String(raw,StandardCharsets.UTF_8);
    }
    private static double compare(double[] actual,double[] expected,String label) {
        if(actual.length!=expected.length)throw new IllegalArgumentException("numeric dimensions "+label);
        double max=0;
        for(int i=0;i<actual.length;i++) {
            double e=StrictMath.abs(actual[i]-expected[i]);
            if(!Double.isFinite(actual[i])||e>ATOL+RTOL*StrictMath.abs(expected[i]))
                throw new IllegalStateException("mixed numeric mismatch "+label+" coordinate "+i);
            max=StrictMath.max(max,e);
        }return max;
    }
    private static void remaining(long deadline){if(deadline-System.nanoTime()<=0)throw new IllegalStateException("original probe deadline expired");}
    public static void main(String[] args)throws Exception {
        if(args.length!=6)throw new IllegalArgumentException("model_path model_sha256 reference_path reference_sha256 original_budget_ms portable_core_sha256");
        long budget=Long.parseLong(args[4]);
        if(budget<1000||budget>600000||!args[5].matches("[0-9a-f]{64}"))throw new IllegalArgumentException("bounded original probe budget/core");
        final long started=System.nanoTime(),deadline=started+budget*1000000L;
        JSONObject report=new JSONObject().put("schema","hepta.leased-stem.gles-numeric-probe.v1")
                .put("pass",false).put("numeric_pass",false).put("cleanup_known",false)
                .put("purpose","standalone synthetic numeric comparison only")
                .put("selected_for_business",false).put("semantic_phone_policy_qualified",false)
                .put("physical_inputs",0).put("ui_calls",0).put("external_model_used",false)
                .put("original_budget_ms",budget).put("original_deadline_nanos",deadline)
                .put("model_payload_sha256",args[1]).put("reference_sha256",args[3])
                .put("atol",ATOL).put("rtol",RTOL).put("native_driver_hard_timeout_supported",false);
        LeasedStemGlesMixed model=null;int events=0;long scalars=0,maxEventNanos=0;
        double maxState=0,maxFeatures=0,maxOutput=0;JSONArray rows=new JSONArray();
        try {
            byte[] payload=read(args[0],262144,args[1]),raw=read(args[2],6291456,args[3]);
            remaining(deadline);
            model=LeasedStemGlesMixed.loadStandalone(payload,args[1],deadline);
            if(!model.portableCorePayloadSha256().equals(args[5]))throw new IllegalStateException("expected portable core");
            report.put("backend",LeasedStemGlesMixed.BACKEND).put("runtime_profile",model.runtimeProfile())
                .put("model_id",model.modelId()).put("core_id",model.coreId())
                .put("portable_core_payload_sha256",model.portableCorePayloadSha256())
                .put("encoder",model.originMetadata()[5]).put("contract",model.originMetadata()[6]);
            ByteBuffer b=ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN);byte[] magic=new byte[8];b.get(magic);
            if(!Arrays.equals(magic,"HCSNREF1".getBytes(StandardCharsets.US_ASCII)))throw new IllegalArgumentException("numeric reference magic");
            int sequences=b.getInt();
            if(sequences!=6||b.getDouble()!=3e-12||b.getDouble()!=3e-12)throw new IllegalArgumentException("original F64 reference profile");
            for(int c=0;c<sequences;c++) {
                String name=text(b);int count=b.getInt();
                if(count<=0||count>4096)throw new IllegalArgumentException("bounded numeric sequence");
                LeasedStemGlesMixed.State state=model.initial();long sequenceStart=System.nanoTime();
                for(int i=0;i<count;i++) {
                    remaining(deadline);
                    double[] x=values(b,32);double elapsed=b.getDouble();
                    double[] y=values(b,28),packed=values(b,316),features=values(b,71);
                    long cursor=b.getLong();double physical=b.getDouble();int receipt=b.getInt();long receiptCursor=b.getLong();
                    long eventStart=System.nanoTime();
                    // Every dense call, event and constructor shares this same original deadline.
                    LeasedStemGlesMixed.Result result=model.step(x,state,elapsed,deadline);
                    maxEventNanos=StrictMath.max(maxEventNanos,System.nanoTime()-eventStart);state=result.state();
                    maxState=StrictMath.max(maxState,compare(state.packed(),packed,name+" state"));
                    maxFeatures=StrictMath.max(maxFeatures,compare(result.features(),features,name+" features"));
                    maxOutput=StrictMath.max(maxOutput,compare(result.output(),y,name+" output"));
                    if(state.cursor()!=cursor||state.receipt()!=receipt||state.receiptCursor()!=receiptCursor
                            ||Double.doubleToLongBits(state.physicalTime())!=Double.doubleToLongBits(physical))
                        throw new IllegalStateException("exact receipt/frontier/F64 physical clock differs");
                    events++;scalars+=415;
                }
                rows.put(new JSONObject().put("name",name).put("events",count).put("duration_nanos",System.nanoTime()-sequenceStart));
            }
            if(b.hasRemaining()||events!=1344||scalars!=557760)throw new IllegalStateException("complete original numeric fixture required");
            remaining(deadline);report.put("numeric_pass",true);
        } catch(Throwable failure) {
            report.put("error_class",failure.getClass().getName()).put("error",String.valueOf(failure.getMessage()));
        } finally {
            if(model!=null) {
                try {model.close();report.put("cleanup_known",model.cleanupKnown());}
                catch(Throwable cleanup) {report.put("cleanup_error_class",cleanup.getClass().getName()).put("cleanup_error",String.valueOf(cleanup.getMessage()));}
                report.put("kernel_diagnostics",model.kernelDiagnostics()).put("retired",model.retired()).put("closed",model.closed());
            }
            report.put("events_completed",events).put("numeric_scalars_compared",scalars)
                .put("expected_dense_dispatches_for_completed_events",events*10)
                .put("max_state_abs_error",maxState).put("max_features_abs_error",maxFeatures).put("max_output_abs_error",maxOutput)
                .put("max_event_nanos",maxEventNanos).put("duration_nanos",System.nanoTime()-started).put("sequences",rows)
                .put("artifact_process_and_hardware_binding_required_by_caller",true);
            report.put("pass",report.getBoolean("numeric_pass")&&report.getBoolean("cleanup_known"));
            System.out.println(report.toString());
        }
        if(!report.getBoolean("pass"))throw new IllegalStateException("standalone numeric probe failed; see original JSON");
    }
}
