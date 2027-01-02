package org.trillionnium.hepta.background;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;

/** Historical eligibility for one failed INITIAL preflight. This is not a live
 * custodian, a Process handle, current absence, or permission for an effect.
 * The independent read-only census must still prove the old generation absent. */
public final class GeneralAppNeverEffectiveOrigin {
    public static final String SCHEMA="hepta.general-app-before-listen-failure-origin.v1";
    public static final String HCSN_SCHEMA="hepta.general-app-hcsn-pre-native-wm-failure-origin.v1";
    public static final int MAX_ORIGIN=16384,MAX_BROKER=2097152;
    private static final String[] FILES={"RESULT.json","RESOURCE-RESULT.json","DISPLAY-CLOSE.json",
            "BROKER-DRAIN.json","broker-output-stream.txt","broker-output.txt"};
    private static final String[] HCSN_FILES={"RESULT.json","RESOURCE-RESULT.json","DISPLAY-CLOSE.json",
            "BROKER-DRAIN.json","broker-output-stream.txt","broker-output.txt",
            GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE,GeneralAppHcsnPreNativeEvidence.CONFIG_FILE};
    private static String[] originalNames(GeneralAppContract.Lease lease)throws Exception{
        return GeneralAppHcsnPreNativeEvidence.candidate(lease)?HCSN_FILES:FILES;
    }
    public interface Originals {byte[] read(String name,int maximum)throws Exception;}
    private final byte[] original;
    public final String sha256,journalSha256,task,generation;
    public final int boot;
    public final long observed;
    private GeneralAppNeverEffectiveOrigin(byte[] bytes,JSONObject value)throws Exception{
        original=bytes.clone();sha256=GeneralAppContract.sha(original);
        journalSha256=s(value,"journal_sha256");task=s(value,"task_id");generation=s(value,"generation");
        boot=GeneralAppContract.integer(value,"boot_count");observed=n(value,"observed_elapsed_ms");
    }
    public byte[] bytes(){return original.clone();}
    public JSONObject json()throws Exception{return GeneralAppContract.object(original);}
    /** Selection only; capture/read below must verify every original record. */
    public static boolean candidate(GeneralAppContract.Lease lease)throws Exception{
        return lease!=null&&"CLEANUP_UNKNOWN".equals(lease.state)&&lease.spawned&&!lease.launchAttempted
                &&lease.display==-1&&lease.json().get("last_response")==JSONObject.NULL;
    }
    /** A recognized producer subtype is distinct from broad journal candidacy.
     * Other valid failures retain the old recovery path. Once selected, all six
     * files and this exact transcript must validate; no catch-all fallback. */
    public static final class Recognition {
        private final String transcriptSha;
        private Recognition(byte[] bytes){transcriptSha=GeneralAppContract.sha(bytes);}
    }
    public static Recognition recognize(GeneralAppContract.Lease lease,byte[] bytes)throws Exception{
        if(!candidate(lease))return null;
        JSONObject model=lease.json().optJSONObject("model_cleanup");
        final boolean hcsn=GeneralAppHcsnPreNativeEvidence.candidate(lease);
        if(!hcsn&&(model==null||!Boolean.TRUE.equals(model.opt("process_started"))))return null;
        need(bytes!=null&&bytes.length>0&&bytes.length<=MAX_BROKER,"GENERAL_NEVER_EFFECTIVE_RECOGNITION_BOUND");
        String[] lines=utf8(bytes).split("\\n",-1);
        if(lines.length!=3||!lines[2].isEmpty())return null;
        JSONObject first=GeneralAppContract.object(lines[0].getBytes(StandardCharsets.UTF_8));
        JSONObject last=GeneralAppContract.object(lines[1].getBytes(StandardCharsets.UTF_8));
        if(!"hepta.background-broker-terminal.v1".equals(first.opt("schema"))||!"INITIAL".equals(first.opt("state"))
                ||!(hcsn?GeneralAppHcsnPreNativeEvidence.FAILURE:"FRAMEWORK_OPERATION_FAILED").equals(first.opt("error")))return null;
        JSONObject operation=last.optJSONObject("operation_failure_diagnostics");
        JSONObject failure=operation==null?null:operation.optJSONObject("first_failure");
        JSONObject locations=operation==null?null:operation.optJSONObject("first_failure_source_locations");
        JSONArray frames=locations==null?null:locations.optJSONArray("frames");
        if(failure==null||!"broker_main".equals(failure.opt("operation"))||!"UNKNOWN".equals(failure.opt("request_id"))
                ||!"NOT_STARTED".equals(failure.opt("phase"))||frames==null||frames.length()!=4)return null;
        String[] classes=hcsn?new String[]{"PublicRetiredForeignObservation$Read","PublicRetiredForeignObservation$Read","PublicRetiredForeignObservation","PublicRetiredForeignReader"}:
                new String[]{"PublicRetiredForeignObservation","PublicRetiredForeignObservation","PublicDormantRecentRead","PublicDormantRecentRead"};
        String[] methods=hcsn?new String[]{"<init>","<init>","live","read"}:new String[]{"need","required","finish","physicalScope"};
        for(int i=0;i<4;i++){JSONObject frame=frames.optJSONObject(i);
            if(frame==null||!("org.trillionnium.hepta.background."+classes[i]).equals(frame.opt("class"))
                    ||!methods[i].equals(frame.opt("method")))return null;}
        return new Recognition(bytes);
    }
    public static GeneralAppNeverEffectiveOrigin captureRecognized(Recognition recognition,GeneralAppContract.Lease lease,
            int boot,long now,Originals files)throws Exception{
        need(recognition!=null,"GENERAL_NEVER_EFFECTIVE_RECOGNITION_REQUIRED");
        GeneralAppNeverEffectiveOrigin result=capture(lease,boot,now,files);
        need(recognition.transcriptSha.equals(s(result.json().getJSONObject("original_files").getJSONObject("broker-output-stream.txt"),"sha256")),
                "GENERAL_NEVER_EFFECTIVE_RECOGNIZED_TRANSCRIPT_CHANGED");return result;
    }
    public void requireLease(GeneralAppContract.Lease lease,int currentBoot,long now)throws Exception{
        need(candidate(lease)&&currentBoot==lease.boot&&boot==currentBoot&&observed>=lease.created&&now>=observed,
                "GENERAL_NEVER_EFFECTIVE_ORIGIN_CLOCK");
        JSONObject value=json();
        need(journalSha256.equals(lease.journalSha256)&&task.equals(lease.task)&&generation.equals(lease.generation)
                &&n(value,"owner_uid")==lease.ownerUid&&s(value,"target_sha256").equals(lease.target.sha256)
                &&s(value,"scope_sha256").equals(lease.scope.sha256),"GENERAL_NEVER_EFFECTIVE_ORIGIN_BINDING");
    }
    public static GeneralAppNeverEffectiveOrigin capture(GeneralAppContract.Lease lease,int boot,long now,Originals files)throws Exception{
        need(candidate(lease)&&files!=null&&boot==lease.boot,"GENERAL_NEVER_EFFECTIVE_ORIGIN_DOMAIN");
        lease.requireExpired(boot,now);
        final boolean hcsn=GeneralAppHcsnPreNativeEvidence.candidate(lease);
        JSONObject refs=new JSONObject();for(String name:originalNames(lease)){byte[] data=files.read(name,bound(name));
            need(data!=null&&data.length>0&&data.length<=bound(name),"GENERAL_NEVER_EFFECTIVE_ORIGINAL_BOUND");
            refs.put(name,new JSONObject().put("bytes",data.length).put("sha256",GeneralAppContract.sha(data)));}
        JSONObject out=new JSONObject().put("schema",hcsn?HCSN_SCHEMA:SCHEMA).put("task_id",lease.task).put("generation",lease.generation)
                .put("owner_uid",lease.ownerUid).put("journal_sha256",lease.journalSha256).put("target_sha256",lease.target.sha256)
                .put("scope_sha256",lease.scope.sha256).put("boot_count",boot).put("observed_elapsed_ms",now)
                .put("failure_domain",hcsn?GeneralAppHcsnPreNativeEvidence.DOMAIN:"initial_preflight_before_listen_no_create").put("original_files",refs)
                .put("historical_evidence_only",true).put("independent_current_census_required",true)
                .put("live_custodian_recreated",false).put("target_app_absence_claimed",false)
                .put("provides_cleanup_proof",false).put("historical_cleanup_rewritten",false).put("grants_action_authority",false);
        return read(out.toString().getBytes(StandardCharsets.UTF_8),lease,boot,now,files);
    }
    public static GeneralAppNeverEffectiveOrigin read(byte[] bytes,GeneralAppContract.Lease lease,int boot,long now,Originals files)throws Exception{
        need(bytes!=null&&bytes.length>0&&bytes.length<=MAX_ORIGIN&&files!=null,"GENERAL_NEVER_EFFECTIVE_ORIGIN_BOUND");
        JSONObject value=GeneralAppContract.object(bytes);
        GeneralAppContract.keys(value,"schema","task_id","generation","owner_uid","journal_sha256","target_sha256","scope_sha256",
                "boot_count","observed_elapsed_ms","failure_domain","original_files","historical_evidence_only",
                "independent_current_census_required","live_custodian_recreated","target_app_absence_claimed",
                "provides_cleanup_proof","historical_cleanup_rewritten","grants_action_authority");
        final boolean hcsn=GeneralAppHcsnPreNativeEvidence.candidate(lease);
        need((hcsn?HCSN_SCHEMA:SCHEMA).equals(s(value,"schema"))
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.DOMAIN:"initial_preflight_before_listen_no_create").equals(s(value,"failure_domain")),
                "GENERAL_NEVER_EFFECTIVE_ORIGIN_SCHEMA");
        for(String k:new String[]{"historical_evidence_only","independent_current_census_required"})flag(value,k,true);
        for(String k:new String[]{"live_custodian_recreated","target_app_absence_claimed","provides_cleanup_proof","historical_cleanup_rewritten","grants_action_authority"})flag(value,k,false);
        GeneralAppNeverEffectiveOrigin origin=new GeneralAppNeverEffectiveOrigin(bytes,value);origin.requireLease(lease,boot,now);
        lease.requireExpired(boot,now);
        String[] names=originalNames(lease);
        JSONObject refs=value.getJSONObject("original_files");GeneralAppContract.keys(refs,names);
        JSONObject parsed=new JSONObject();byte[] stream=null,copy=null;
        byte[] hcsnCleanup=null,hcsnConfig=null;
        for(String name:names){JSONObject pin=refs.getJSONObject(name);GeneralAppContract.keys(pin,"bytes","sha256");
            long size=n(pin,"bytes");need(size>0&&size<=bound(name)&&ProfileIdentity.hash(s(pin,"sha256")),"GENERAL_NEVER_EFFECTIVE_ORIGINAL_PIN");
            byte[] data=files.read(name,bound(name));
            need(data!=null&&data.length==size&&s(pin,"sha256").equals(GeneralAppContract.sha(data)),"GENERAL_NEVER_EFFECTIVE_ORIGINAL_CHANGED");
            if(name.equals("broker-output-stream.txt"))stream=data;
            else if(name.equals("broker-output.txt"))copy=data;
            else if(name.equals(GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE))hcsnCleanup=data;
            else if(name.equals(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE))hcsnConfig=data;
            else parsed.put(name,GeneralAppContract.object(data));
        }
        need(Arrays.equals(stream,copy),"GENERAL_NEVER_EFFECTIVE_OUTPUT_COPIES_DIFFER");
        requireOriginals(lease,origin.observed,parsed,stream);
        if(hcsn)GeneralAppHcsnPreNativeEvidence.require(lease,parsed.getJSONObject("RESULT.json"),
                parsed.getJSONObject("DISPLAY-CLOSE.json"),hcsnCleanup,hcsnConfig,origin.observed);
        return origin;
    }
    public static int bound(String name)throws Exception{
        need(Arrays.asList(HCSN_FILES).contains(name),"GENERAL_NEVER_EFFECTIVE_ORIGINAL_NAME");
        return name.endsWith(".txt")?MAX_BROKER:GeneralAppContract.MAX_JOURNAL;
    }
    private static void requireOriginals(GeneralAppContract.Lease lease,long observed,JSONObject files,byte[] stream)throws Exception{
        JSONObject task=files.getJSONObject("RESULT.json"),resource=files.getJSONObject("RESOURCE-RESULT.json"),
                close=files.getJSONObject("DISPLAY-CLOSE.json"),drain=files.getJSONObject("BROKER-DRAIN.json");
        need("hepta.general-app-task-terminal.v1".equals(s(task,"schema"))&&lease.task.equals(s(task,"task_id"))
                &&lease.generation.equals(s(task,"generation"))&&lease.target.sha256.equals(s(task,"target_sha256"))
                &&lease.intent.ownerSha256.equals(s(task,"owner_sha256"))&&lease.intent.sha256.equals(s(task,"intent_sha256"))
                &&s(task,"runtime_generation").matches("[0-9a-f]{32}")&&!s(task,"model_profile").isEmpty(),"GENERAL_NEVER_EFFECTIVE_TASK_IDENTITY");
        for(String k:new String[]{"cleanup_known","goal_verified","model_reported_complete","cancellation_worker_failed","external_model_used"})flag(task,k,false);
        for(String k:new String[]{"cancellation_worker_drained","visual_capture_drained"})flag(task,k,true);
        for(String k:new String[]{"model_rounds","action_attempts","physical_input_count","observation_readiness_dropped"})need(n(task,k)==0,"GENERAL_NEVER_EFFECTIVE_TASK_EFFECT");
        for(String k:new String[]{"steps","observation_readiness"})need(task.getJSONArray(k).length()==0,"GENERAL_NEVER_EFFECTIVE_TASK_EFFECT");
        for(String k:new String[]{"initial_window_readiness","last_window_read","model_preparation","last_observation_id","last_observation_sha256","result_proof","model_summary"})nil(task,k);
        need("hepta.general-app-resource-terminal.v1".equals(s(resource,"schema")),"GENERAL_NEVER_EFFECTIVE_RESOURCE_SCHEMA");identity(resource,lease);
        for(String k:new String[]{"cleanup_known","display_cleanup_known","broker_output_overflow","broker_output_read_failed",
                "broker_output_drain_alive","first_create_failure_saved","last_observation_saved","business_goal_verified"})flag(resource,k,false);
        for(String k:new String[]{"broker_exit_observed","broker_output_eof","broker_output_snapshot_complete","cancellation_worker_drained","broker_exit_wait_attempted"})flag(resource,k,true);
        for(String k:new String[]{"first_create_failure","first_create_failure_write_failure","broker_output_read_error","cleanup",
                "broker_exit_observation_failure","broker_exit_observation_error"})nil(resource,k);
        need(n(resource,"action_attempts")==0&&n(resource,"physical_input_count")==0&&n(resource,"broker_exit_code")==70,
                "GENERAL_NEVER_EFFECTIVE_RESOURCE_EFFECT");
        need(n(resource,"broker_output_bytes")==stream.length&&s(resource,"broker_output_sha256").equals(GeneralAppContract.sha(stream)),
                "GENERAL_NEVER_EFFECTIVE_OUTPUT_BINDING");
        JSONObject model=task.getJSONObject("model_cleanup");requireModel(model,lease);
        need(same(model,resource.getJSONObject("model_cleanup"))&&same(model,lease.json().getJSONObject("model_cleanup")),
                "GENERAL_NEVER_EFFECTIVE_MODEL_CHANGED");
        need("hepta.general-app-display-close.v1".equals(s(close,"schema")),"GENERAL_NEVER_EFFECTIVE_CLOSE_SCHEMA");identity(close,lease);
        flag(close,"display_cleanup_known",false);flag(close,"broker_exit_observed",true);flag(close,"broker_exit_wait_attempted",true);
        flag(close,"model_cleanup_still_required",true);nil(close,"cleanup");nil(close,"broker_exit_observation_failure");nil(close,"broker_exit_observation_error");
        need(n(close,"display_id")==-1&&n(close,"broker_exit_code")==70&&n(close,"finished_elapsed_ms")>=lease.created
                &&n(close,"finished_elapsed_ms")<=observed,"GENERAL_NEVER_EFFECTIVE_CLOSE_STATUS");
        requireDrain(drain,lease,stream,observed);
        need(same(resource.getJSONObject("broker_output_stream"),drain.getJSONObject("stream"))
                &&n(close,"finished_elapsed_ms")>=n(drain,"finished_elapsed_ms"),"GENERAL_NEVER_EFFECTIVE_DRAIN_ORDER");
        requireBroker(stream,lease,n(drain,"finished_elapsed_ms"));
    }
    private static void requireModel(JSONObject m,GeneralAppContract.Lease l)throws Exception{
        GeneralAppContract.keys(m,"cleanup_known","process_started","process_exit_observed","exit_code","generation","task_id","receipt_valid","receipt_sha256");
        if(GeneralAppHcsnPreNativeEvidence.candidate(l)){
            GeneralAppHcsnPreNativeEvidence.requireTuple(m,l);return;
        }
        for(String k:new String[]{"cleanup_known","process_started","process_exit_observed","receipt_valid"})flag(m,k,true);
        need(l.task.equals(s(m,"task_id"))&&n(m,"exit_code")==0&&s(m,"generation").matches("[0-9a-f]{32}")
                &&ProfileIdentity.hash(s(m,"receipt_sha256")),"GENERAL_NEVER_EFFECTIVE_MODEL_NOT_FINISHED");
    }
    private static void requireDrain(JSONObject d,GeneralAppContract.Lease l,byte[] broker,long observed)throws Exception{
        GeneralAppContract.keys(d,"schema","task_id","generation","finished_elapsed_ms","captured_bytes","captured_sha256","output_eof",
                "output_overflow","output_read_failed","stream","process_exit_observed","exit_code","exit_observation","diagnostic_only","provides_cleanup_proof");
        need("hepta.general-app-broker-drain.v1".equals(s(d,"schema"))&&l.task.equals(s(d,"task_id"))&&l.generation.equals(s(d,"generation"))
                &&n(d,"finished_elapsed_ms")>=l.created&&n(d,"finished_elapsed_ms")<=observed&&n(d,"captured_bytes")==broker.length
                &&s(d,"captured_sha256").equals(GeneralAppContract.sha(broker))&&n(d,"exit_code")==70
                &&"nonblocking_after_drain".equals(s(d,"exit_observation")),"GENERAL_NEVER_EFFECTIVE_DRAIN_IDENTITY");
        for(String k:new String[]{"output_eof","process_exit_observed","diagnostic_only"})flag(d,k,true);
        for(String k:new String[]{"output_overflow","output_read_failed","provides_cleanup_proof"})flag(d,k,false);
        JSONObject st=d.getJSONObject("stream");GeneralAppContract.keys(st,"schema","file","limit_bytes","opened","bytes_written","synced","closed",
                "path_identity_checked_after_writes","drain_finished","persistence_failure","receipt_failure","diagnostic_only","provides_cleanup_proof");
        need("hepta.general-app-broker-output-stream.v1".equals(s(st,"schema"))&&"broker-output-stream.txt".equals(s(st,"file"))
                &&n(st,"limit_bytes")==MAX_BROKER&&n(st,"bytes_written")==broker.length,"GENERAL_NEVER_EFFECTIVE_STREAM_IDENTITY");
        for(String k:new String[]{"opened","synced","closed","path_identity_checked_after_writes","drain_finished","diagnostic_only"})flag(st,k,true);
        flag(st,"provides_cleanup_proof",false);nil(st,"persistence_failure");nil(st,"receipt_failure");
    }
    private static void requireBroker(byte[] bytes,GeneralAppContract.Lease l,long drainAt)throws Exception{
        String text=utf8(bytes);String[] lines=text.split("\\n",-1);
        need(lines.length==3&&lines[2].isEmpty(),"GENERAL_NEVER_EFFECTIVE_BROKER_TRANSCRIPT");
        JSONObject fail=GeneralAppContract.object(lines[0].getBytes(StandardCharsets.UTF_8)),b=GeneralAppContract.object(lines[1].getBytes(StandardCharsets.UTF_8));
        GeneralAppContract.keys(fail,"schema","error","state");
        final boolean hcsn=GeneralAppHcsnPreNativeEvidence.candidate(l);
        need("hepta.background-broker-terminal.v1".equals(s(fail,"schema"))
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.FAILURE:"FRAMEWORK_OPERATION_FAILED").equals(s(fail,"error"))
                &&"INITIAL".equals(s(fail,"state")),"GENERAL_NEVER_EFFECTIVE_INITIAL_FAILURE");
        need("hepta.background-broker-terminal.v1".equals(s(b,"schema"))&&l.generation.equals(s(b,"generation"))
                &&"CLEANUP_UNKNOWN".equals(s(b,"state"))&&n(b,"display_id")==-1&&"process_finally".equals(s(b,"reason"))
                &&l.scope.sha256.equals(s(b,"display_scope_sha256")),"GENERAL_NEVER_EFFECTIVE_BROKER_IDENTITY");
        flag(b,"release_confirmed",false);flag(b,"profile_custody_retained",false);flag(b,"public_scope_admission_retired",true);
        for(String k:new String[]{"owned_single_task","boot_count_read_retirement_failure","profile_last_leaf_validation",
                "profile_first_root_refusal","profile_permission_first_read_mismatch","public_display_activation"})nil(b,k);
        JSONObject cleanup=b.getJSONObject("profile_cleanup");
        GeneralAppContract.keys(cleanup,"schema","generation","display_id","target_sha256","user_id","user_serial","full_uid",
                "cleanup_known","live_tasks_absent","recents_tasks_absent","foreign_tasks_present","identity_unknown","owned_tasks");
        need("hepta.profile-task-cleanup.v1".equals(s(cleanup,"schema"))&&l.generation.equals(s(cleanup,"generation"))
                &&n(cleanup,"display_id")==-1&&l.target.sha256.equals(s(cleanup,"target_sha256"))
                &&n(cleanup,"user_id")==l.target.profile.userId&&n(cleanup,"user_serial")==l.target.profile.serial
                &&n(cleanup,"full_uid")==l.target.fullUid&&cleanup.getJSONArray("owned_tasks").length()==0,"GENERAL_NEVER_EFFECTIVE_OWNED_EFFECT");
        for(String k:new String[]{"cleanup_known","live_tasks_absent","recents_tasks_absent","foreign_tasks_present"})flag(cleanup,k,false);
        flag(cleanup,"identity_unknown",true);
        JSONObject surface=b.getJSONObject("public_surface_detach");
        need("hepta.public-own-group.surface-retirement.v1".equals(s(surface,"schema"))
                &&"IDENTITY_UNAVAILABLE_UNVERIFIED".equals(s(surface,"state"))&&"NONE".equals(s(surface,"identity_source")),"GENERAL_NEVER_EFFECTIVE_SURFACE_DOMAIN");
        for(String k:new String[]{"late_create_worker_claimed","identity_read_completed","adapter_entered","api_attempted","api_returned",
                "deadline_exceeded","surface_stopped_verified","provides_task_or_display_cleanup_proof","allows_input_or_model_resumption"})flag(surface,k,false);
        flag(surface,"worker_finished",true);flag(surface,"admission_irrevocably_retired",true);
        JSONObject power=b.getJSONObject("public_screen_lease");
        need("hepta.public-own-group.screen-lease.v1".equals(s(power,"schema"))&&l.generation.equals(s(power,"generation"))
                &&n(power,"display_id")==-1&&n(power,"display_group_id")==-1&&n(power,"expires_elapsed_ms")==l.expires,
                "GENERAL_NEVER_EFFECTIVE_POWER_DOMAIN");
        for(String k:new String[]{"acquire_entered","acquire_returned","release_entered","release_returned","grants_cleanup_or_business_success"})flag(power,k,false);
        for(String k:new String[]{"acquired_elapsed_ms","released_elapsed_ms","initial_readiness_started_elapsed_ms",
                "initial_readiness_deadline_elapsed_ms","initial_readiness_census_count","initial_on_observed_elapsed_ms"})need(n(power,k)==0,"GENERAL_NEVER_EFFECTIVE_POWER_EFFECT");
        flag(power,"admission_retired",true);nil(power,"failure");
        JSONObject op=b.getJSONObject("operation_failure_diagnostics"),f=op.getJSONObject("first_failure");
        need("hepta.broker-operation-first-failure.v1".equals(s(op,"schema"))&&"NOT_STARTED".equals(s(f,"phase"))
                &&"broker_main".equals(s(f,"operation"))&&"UNKNOWN".equals(s(f,"request_id"))
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.FAILURE:"FRAMEWORK_OPERATION_FAILED").equals(s(f,"code"))
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.REFUSAL:"java.lang.IllegalArgumentException").equals(s(f,"exception_class"))
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.REFUSAL:"java.lang.IllegalArgumentException").equals(s(f,"cause_class"))
                &&(hcsn?"FRAMEWORK_CHECKED_FAILURE":"LOCAL_CHECK_REFUSED").equals(s(f,"category"))
                &&n(f,"observed_elapsed_ms")>=l.created&&n(f,"observed_elapsed_ms")<=drainAt,"GENERAL_NEVER_EFFECTIVE_PREFLIGHT_PHASE");
        for(String k:new String[]{"diagnostics_grant_authority","provides_cleanup_proof","allows_input_or_model_resumption","exception_messages_recorded"})flag(op,k,false);
        flag(f,"cause_chain_cycle",false);flag(f,"cause_chain_truncated",false);
        JSONArray causes=f.getJSONArray("cause_classes");need(causes.length()==1
                &&(hcsn?GeneralAppHcsnPreNativeEvidence.REFUSAL:"java.lang.IllegalArgumentException").equals(causes.get(0)),"GENERAL_NEVER_EFFECTIVE_CAUSE_CHAIN");
        JSONObject source=op.getJSONObject("first_failure_source_locations");JSONArray frames=source.getJSONArray("frames");
        need("hepta.broker-operation-source-locations.v1".equals(s(source,"schema"))&&frames.length()==4&&n(source,"frame_limit")==4,
                "GENERAL_NEVER_EFFECTIVE_SOURCE_BOUND");
        String[] classes=hcsn?new String[]{"PublicRetiredForeignObservation$Read","PublicRetiredForeignObservation$Read","PublicRetiredForeignObservation","PublicRetiredForeignReader"}:
                new String[]{"PublicRetiredForeignObservation","PublicRetiredForeignObservation","PublicDormantRecentRead","PublicDormantRecentRead"};
        String[] methods=hcsn?new String[]{"<init>","<init>","live","read"}:new String[]{"need","required","finish","physicalScope"};
        for(int i=0;i<4;i++){JSONObject frame=frames.getJSONObject(i);GeneralAppContract.keys(frame,"class","method","line","exception_role");
            need(("org.trillionnium.hepta.background."+classes[i]).equals(s(frame,"class"))&&methods[i].equals(s(frame,"method"))
                    &&n(frame,"line")>0&&"first_exception".equals(s(frame,"exception_role")),"GENERAL_NEVER_EFFECTIVE_PREFLIGHT_SOURCE");}
        for(String k:new String[]{"scan_truncated","source_frame_read_failed","raw_stack_recorded","exception_messages_recorded","file_paths_recorded","grants_authority"})flag(source,k,false);
        flag(source,"compiled_source_methods_only",true);flag(source,"frame_limit_reached",true);
    }
    private static String utf8(byte[] bytes)throws Exception{
        return StandardCharsets.UTF_8.newDecoder().onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT).decode(java.nio.ByteBuffer.wrap(bytes)).toString();
    }
    private static void identity(JSONObject j,GeneralAppContract.Lease l)throws Exception{
        need(l.task.equals(s(j,"task_id"))&&l.generation.equals(s(j,"generation"))&&l.target.sha256.equals(s(j,"target_sha256"))
                &&l.scope.sha256.equals(s(j,"scope_sha256")),"GENERAL_NEVER_EFFECTIVE_RECORD_IDENTITY");
    }
    static boolean same(JSONObject a,JSONObject b)throws Exception{return PublicProfileBusinessAbsenceRecovery.same(a,b);}
    static String s(JSONObject j,String k)throws Exception{return GeneralAppContract.string(j,k);}
    static long n(JSONObject j,String k)throws Exception{return GeneralAppContract.number(j,k);}
    static void nil(JSONObject j,String k)throws Exception{need(j.get(k)==JSONObject.NULL,"GENERAL_NEVER_EFFECTIVE_UNEXPECTED_EFFECT_"+k);}
    static void flag(JSONObject j,String k,boolean value)throws Exception{need(Boolean.valueOf(value).equals(j.get(k)),"GENERAL_NEVER_EFFECTIVE_FLAG_"+k);}
    static void need(boolean value,String code)throws Exception{GeneralAppContract.need(value,code);}
}
