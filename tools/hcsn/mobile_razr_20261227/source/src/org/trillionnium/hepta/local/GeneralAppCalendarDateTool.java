package org.trillionnium.hepta.local;

import org.trillionnium.hepta.background.GeneralAppCalendarRoundedScope;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.background.GeneralAppContract;

/** Bounded local date subtool called by the ordinary Run only after its
 * actual search_flights proposal and a fresh complete correct-route FORM.
 * It consumes two original history/input slots, then returns to normal query
 * and result verification. No city setter, month scroll or second worker. */
final class GeneralAppCalendarDateTool {
    private GeneralAppCalendarDateTool() {}
    static final long CTRIP_VERSION=1779;
    static final String CTRIP_APK="666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa";

    static JSONObject execute(GeneralAppSession.Run run,LocalInference.CurrentTask original,
            LiteRtInferenceAdapter.SearchRequest request,LiteRtInferenceAdapter.SearchProposal proposal,
            GeneralAppObservation originalForm,int firstStep)throws Exception {
        need(run!=null&&run.searchOrigin!=null&&run.searchOrigin.originalTask==original,"ORIGINAL_LITERT_ORIGIN_REQUIRED");
        run.searchOrigin.requireLiteRt(request,proposal);
        return execute(run,run.searchOrigin,originalForm,firstStep);
    }
    static JSONObject execute(GeneralAppSession.Run run,GeneralAppSearchOrigin origin,
            GeneralAppObservation originalForm,int firstStep)throws Exception {
        GeneralAppCalendarReadGrant grant=GeneralAppCalendarReadGrant.begin(run,origin,originalForm,firstStep);
        JSONObject terminal=null;Exception failure=null;
        try {
            write(grant,"plan",new JSONObject().put("schema","hepta.general-calendar-tool-plan.v1")
                    .put("grant",grant.evidence()).put("original_model_output",grant.origin.rawText)
                    .put("model_decisions",1).put("model_coordinates_used",false).put("maximum_input_attempts",2)
                    .put("model_observed_image",false).put("external_model_used",false)
                    .put("ordinary_session_loop_integration_enabled",true));
            openCalendar(grant,originalForm);
            pause(grant,200);
            GeneralAppCalendarGeometry.Reading reading=selectDate(grant);
            pause(grant,200);
            try(GeneralAppObservation after=GeneralAppObservation.captureCalendarTool(grant,grant.deadline,false)){
                terminal=run.flight.acceptCalendarSelection(grant,after,reading);
                if(run.hcsnSearchRequest!=null)run.hcsnSearchRequest.dateToolEffect(after,terminal);
            }
            return terminal;
        } catch(Exception error){failure=error;throw error;}
        finally {
            try {
                grant.readSequence.finish(failure);
                if(terminal==null)terminal=new JSONObject().put("schema","hepta.general-calendar-date-readback.v1")
                        .put("grant",grant.evidence()).put("date_selected_and_read_back",false)
                        .put("query_submitted",false).put("flight_search_completed",false).put("business_goal_verified",false)
                        .put("error",failure==null?"UNKNOWN_TERMINAL":HeptaAccessibilityService.message(failure))
                        .put("input_attempts",run.actions-grant.initialActions).put("automatic_retry",false).put("model_observed_image",false);
                // New tasks preserve every rejection in the explicit bounded sequence receipt.
                if(run.hcsnSearchRequest!=null)terminal.put("hcsn_policy",run.hcsnSearchRequest.evidence());
                write(grant,"terminal",terminal);
            } catch(Exception auditFailure){if(failure!=null)failure.addSuppressed(auditFailure);else throw auditFailure;}
            finally {grant.retire();}
        }
    }
    /** Preserve an already saved sealed rejection for diagnosis only. This
     * never renews a budget, creates a capture/claim or changes the failed result. */
    static JSONObject terminalDatePixelEvidence(GeneralAppCalendarReadGrant grant,Exception failure)throws Exception {
        UnclaimedDatePixelsChanged rejected=failure instanceof UnclaimedDatePixelsChanged
                ?(UnclaimedDatePixelsChanged)failure:null;
        for(Throwable other:failure.getSuppressed())if(other instanceof UnclaimedDatePixelsChanged){
            need(rejected==null,"ONE_TERMINAL_DATE_PIXEL_WITNESS");rejected=(UnclaimedDatePixelsChanged)other;
        }
        if(rejected==null)return null;
        Child child=rejected.child;JSONObject current=grant.evidence();
        need(child.grant==grant&&child.point&&child.finished&&child.datePixelsStale==rejected
                &&current.isNull("date_attempt_id")&&!current.isNull("open_attempt_id")
                &&grant.run.actions==grant.initialActions+1,"TERMINAL_DATE_PIXELS_NO_INPUT");
        return new JSONObject().put("schema","hepta.general-calendar-terminal-pixel-rejection.v1")
                .put("rejection",rejected.evidence()).put("diagnostic_only",true)
                .put("new_capture_created",false).put("additional_reobserve_granted",false)
                .put("business_goal_verified",false).put("serialized_record_grants_authority",false);
    }
    /** A second complete local date reading is allowed only by the sealed
     * pre-claim pixel witness. The replacement call is outside the catch. */
    interface DateSelectionRead {
        GeneralAppCalendarGeometry.Reading read(UnclaimedDatePixelsChanged changed)throws Exception;
        void reobserve(UnclaimedDatePixelsChanged changed)throws Exception;
    }
    /** The one-shot control flow used by the real Calendar path. Ports perform
     * full observation/OCR and private grant validation; this adds no authority. */
    static GeneralAppCalendarGeometry.Reading onceMoreAfterPixels(DateSelectionRead read)throws Exception {
        try{return read.read(null);}
        catch(UnclaimedDatePixelsChanged changed){
            try{read.reobserve(changed);}
            catch(Exception refused){refused.addSuppressed(changed);throw refused;}
            return read.read(changed);
        }
    }
    private static GeneralAppCalendarGeometry.Reading selectDateLegacy(final GeneralAppCalendarReadGrant grant)throws Exception {
        return onceMoreAfterPixels(new DateSelectionRead(){
            public GeneralAppCalendarGeometry.Reading read(UnclaimedDatePixelsChanged changed)throws Exception {
                return readAndSelectDate(grant,changed);
            }
            public void reobserve(UnclaimedDatePixelsChanged changed)throws Exception {
                grant.beginDateReobserve(changed);
                write(grant,"date-rejected",grant.dateReplanEvidence());
                long waitStarted=SystemClock.elapsedRealtime();
                while(true){
                    grant.requireOwnerThread();
                    long pause=grant.dateReadBudget.waitMillis(SystemClock.elapsedRealtime());
                    if(pause==0)break;
                    Thread.sleep(pause);
                }
                changed.waitStarted=waitStarted;changed.waitFinished=SystemClock.elapsedRealtime();
            }
        });
    }
    private static GeneralAppCalendarGeometry.Reading readAndSelectDate(GeneralAppCalendarReadGrant grant,
            UnclaimedDatePixelsChanged changed)throws Exception {
        try{return readDateOnce(grant,changed,null);}
        catch(UnclaimedCalendarOcclusion blocked){
            need(changed==null,"OCCLUSION_REOBSERVE_IS_FIRST_DATE_READ");
            blocked.waitStarted=SystemClock.elapsedRealtime();
            blocked.begin();write(grant,"occlusion-rejected",blocked.evidence());
            while(true){
                grant.requireUnclaimedDateRead();
                long pause=grant.dateReadBudget.waitMillis(SystemClock.elapsedRealtime());
                if(pause==0)break;
                Thread.sleep(pause);
            }
            blocked.waitFinished=SystemClock.elapsedRealtime();
            // A second rejection escapes. Neither input nor an old Child is replayed.
            return readDateOnce(grant,null,blocked);
        }
    }
    private static GeneralAppCalendarGeometry.Reading readDateOnce(GeneralAppCalendarReadGrant grant,
            UnclaimedDatePixelsChanged changed,UnclaimedCalendarOcclusion blocked)throws Exception {
        need(changed==null||blocked==null,"ONE_DATE_READ_REJECTION_KIND");
        final long deadline=changed!=null||blocked!=null
                ?grant.dateReadBudget.replacementDeadline(SystemClock.elapsedRealtime()):grant.deadline;
        try(GeneralAppObservation calendar=GeneralAppObservation.captureCalendarTool(grant,deadline,false)){
            grant.requireCalendar(calendar);
            GeneralAppVisualCapture full=calendar.captureCalendarImage(grant,deadline);
            long ocrDeadline=Math.min(deadline,SystemClock.elapsedRealtime()+10000);
            GeneralAppVisualSemantics semantics=blocked!=null
                    ?GeneralAppVisualSemantics.readAfterOcclusion(calendar,full,ocrDeadline,blocked)
                    :changed==null?GeneralAppVisualSemantics.read(calendar,full,ocrDeadline)
                    :GeneralAppVisualSemantics.read(calendar,full,ocrDeadline,changed);
            grant.requireOwnerThread();calendar.requireCalendarCurrent(grant,deadline,true);
            GeneralAppCalendarGeometry.Reading reading;
            try {
                reading=inspectReadyDateOnlyV2(calendar.evidence.getJSONArray("nodes"),calendar.graph.window.id,
                        full.frame.width,full.frame.height,grant.date,semantics.evidence.getJSONArray("boxes"));
            } catch(GeneralAppCalendarGeometry.PriceUpdateToastPresent rejected){
                if(changed!=null||blocked!=null)throw rejected;
                throw new UnclaimedCalendarOcclusion(grant,calendar,full,semantics,null,rejected);
            } catch(GeneralAppCalendarGeometry.OccludedTargetRow rejected){
                if(changed!=null||blocked!=null)throw rejected;
                throw new UnclaimedCalendarOcclusion(grant,calendar,full,semantics,rejected,null);
            }
            JSONObject occlusion=blocked==null?null:blocked.complete(calendar,full,semantics,reading);
            if(occlusion!=null)write(grant,"occlusion-replan",occlusion);
            if(changed!=null){
                grant.finishDateReobserve(changed,calendar,full,semantics,reading);
                write(grant,"date-replan",grant.dateReplanEvidence());
            }
            JSONObject bundle=new JSONObject().put("grant",grant.evidence()).put("source",calendar.evidence)
                    .put("visual",full.evidence).put("ocr",semantics.evidence).put("reading",reading.evidence())
                    .put("input_authority_granted",false).put("historical_fixture_used",false);
            if(occlusion!=null)bundle.put("preinput_price_update_reobserve",occlusion);
            write(grant,changed==null?"reading":"reading-reobserve",bundle);
            Child select=new Child(grant,calendar,null,null,full,semantics,reading);
            ActionDecision selected=ActionDecision.calendarWorkflowPoint(select,calendar.id,full.frame.imageSha256,reading.x,reading.y);
            dispatch(select,selected,grant.firstStep+1);
            return reading;
        }
    }
    /** Data-only pre-Child readiness, followed by every original date/price gate. */
    static GeneralAppCalendarGeometry.Reading inspectReadyDate(JSONArray nodes,int window,int width,int height,
            java.time.LocalDate date,JSONArray boxes)throws Exception {
        GeneralAppCalendarGeometry.requireNoPriceUpdateToast(nodes,window,width,height,date,boxes);
        return GeneralAppCalendarGeometry.inspect(nodes,window,width,height,date,boxes);
    }
    /** Same original readiness/budget, with an explicit date-only data contract. */
    static GeneralAppCalendarGeometry.Reading inspectReadyDateOnly(JSONArray nodes,int window,int width,int height,
            java.time.LocalDate date,JSONArray boxes)throws Exception {
        GeneralAppCalendarGeometry.requireNoPriceUpdateToast(nodes,window,width,height,date,boxes);
        return GeneralAppCalendarGeometry.inspectDateOnly(nodes,window,width,height,date,boxes);
    }
    /** Current contract preserves the same toast refusal and complete-read budget. */
    static GeneralAppCalendarGeometry.Reading inspectReadyDateOnlyV2(JSONArray nodes,int window,int width,int height,
            java.time.LocalDate date,JSONArray boxes)throws Exception {
        GeneralAppCalendarGeometry.requireNoPriceUpdateToast(nodes,window,width,height,date,boxes);
        return GeneralAppCalendarGeometry.inspectDateOnlyV2(nodes,window,width,height,date,boxes);
    }

    /** Keep complete-image toast, ownership and freshness checks for the new date reading. */
    static GeneralAppCalendarGeometry.Reading inspectReadyDateOnlyV3(JSONArray nodes,int window,int width,int height,
            java.time.LocalDate date,JSONArray boxes)throws Exception {
        GeneralAppCalendarGeometry.requireNoPriceUpdateToast(nodes,window,width,height,date,boxes);
        return GeneralAppCalendarGeometry.inspectDateOnlyV3(nodes,window,width,height,date,boxes);
    }

    /** Current v4 requires both the common-band and bounded-edge proofs.
     * Toast refusal and the original complete-read budget remain unchanged. */
    static GeneralAppCalendarGeometry.Reading inspectReadyDateOnlyV4(JSONArray nodes,int window,int width,int height,
            java.time.LocalDate date,JSONArray boxes)throws Exception {
        GeneralAppCalendarGeometry.requireNoPriceUpdateToast(nodes,window,width,height,date,boxes);
        return GeneralAppCalendarGeometry.inspectDateOnlyV4(nodes,window,width,height,date,boxes);
    }

    /** New-task protocol. Legacy one-reobservation helpers below remain unchanged. */
    static final String READ_GRANT_V3="hepta.general-calendar-read-grant-evidence.v3";
    static JSONObject sharedReadPolicy()throws Exception {
        return new JSONObject().put("schema","hepta.general-calendar-stage-read-policy.v1")
                .put("maximum_shared_reobservations",2).put("maximum_complete_date_reads",3)
                .put("maximum_occlusion_reobservations",1).put("maximum_pixel_reobservations",1)
                .put("maximum_date_input_claims",1).put("toast_wait_ms",250)
                .put("original_deadlines_extended",false).put("full_pixel_validation_unchanged",true)
                .put("counter_can_reset",false).put("serialized_record_grants_authority",false);
    }
    /** Pure bounded accounting, not a Child, witness, clock source or input authority. */
    static final class SharedDateReads {
        private int consumed,started;private long overall=-1,notBefore=-1,tool=-1;
        private boolean waiting,ended,occlusionConsumed,pixelsConsumed;
        private void tool(long deadline){if(tool<0)tool=deadline;need(tool==deadline&&tool>0,"SEQUENCE_TOOL_DEADLINE_CHANGED");}
        int start(long now,long original,long toolDeadline){
            tool(toolDeadline);
            need(!ended&&!waiting&&started==consumed&&started<3&&now>=0&&toolDeadline>now,"SEQUENCE_READ_BOUND");
            if(original>=0){
                if(overall<0)overall=original;
                need(overall==original&&now<overall&&overall<=toolDeadline,"SEQUENCE_ORIGINAL_OVERALL");
                if(started>0)need(now>=notBefore&&overall-now>=1500,"SEQUENCE_REPLACEMENT_BUDGET");
            }else need(started==0&&overall<0,"SEQUENCE_INITIAL_OVERALL_ONLY");
            return started++;
        }
        void admit(boolean pixels,long original,long ticket,long now){
            need(!ended&&!waiting&&started==consumed+1&&consumed<2,"SEQUENCE_SHARED_REOBSERVATION_LIMIT");
            need(pixels?!pixelsConsumed:!occlusionConsumed,"SEQUENCE_ONE_REOBSERVATION_PER_STAGE");
            need(original>now&&now>=0&&tool>0&&original<=tool,"SEQUENCE_ORIGINAL_DEADLINE");
            if(overall<0)overall=original;
            need(overall==original,"SEQUENCE_OVERALL_CHANGED");
            if(pixels)need(ticket>0&&ticket<overall,"SEQUENCE_ORIGINAL_TICKET");
            else need(ticket==-1&&overall-now>=1750,"SEQUENCE_TOAST_REMAINING");
            if(pixels)pixelsConsumed=true;else occlusionConsumed=true;
            consumed++;notBefore=pixels?ticket:Math.addExact(now,250);waiting=true;
        }
        long waitMillis(long now){
            need(!ended&&waiting&&now>=0&&now<overall,"SEQUENCE_WAIT_ORIGINAL_DEADLINE");
            return now>=notBefore?0:Math.min(25,notBefore-now);
        }
        void waited(long now){
            need(!ended&&waiting&&now>=notBefore&&overall-now>=1500,"SEQUENCE_WAIT_FINISHED");
            waiting=false;
        }
        long deadline(long original,long toolDeadline,long now){
            tool(toolDeadline);
            need(!ended&&now>=0&&toolDeadline>now,"SEQUENCE_READ_DEADLINE");
            if(original<0){need(started==0&&overall<0,"SEQUENCE_NO_OVERALL_RESET");return toolDeadline;}
            if(overall<0)overall=original;
            need(overall==original&&overall<=toolDeadline&&overall-now>=1500,"SEQUENCE_FIXED_DEADLINE");
            return overall;
        }
        void end(){ended=true;}
        int consumed(){return consumed;}int started(){return started;}long overall(){return overall;}
    }
    /** Retains the actual Run and sealed rejection objects. Nothing is reconstructed from JSON. */
    static final class DateReadSequence {
        final GeneralAppCalendarReadGrant grant;final SharedDateReads budget=new SharedDateReads();
        private final JSONArray reads=new JSONArray(),rejections=new JSONArray();
        private final java.util.HashSet<String> observations=new java.util.HashSet<>();
        private GeneralAppObservation current;private GeneralAppVisualCapture image;
        private GeneralAppVisualSemantics semantics;private int index=-1,selected=-1;
        private UnclaimedDatePixelsChanged pixels;private UnclaimedCalendarOcclusion occlusion;
        private JSONObject pending;private String currentBundle;private boolean readRecorded,returned,finished;
        DateReadSequence(GeneralAppCalendarReadGrant grant){this.grant=grant;}
        private void requireOriginal(){
            need(grant!=null&&grant.readSequence==this,"ONE_SEQUENCE_INSTANCE_PER_ORIGINAL_GRANT");
        }
        int start()throws Exception {
            requireOriginal();grant.requireUnclaimedDateRead();
            index=budget.start(SystemClock.elapsedRealtime(),grant.dateReadBudget.original(),grant.deadline);
            current=null;image=null;semantics=null;currentBundle=null;readRecorded=false;return index;
        }
        long deadline()throws Exception {
            requireOriginal();grant.requireUnclaimedDateRead();
            return budget.deadline(grant.dateReadBudget.original(),grant.deadline,SystemClock.elapsedRealtime());
        }
        void requireOcr(GeneralAppObservation view,GeneralAppVisualCapture full,long deadline)throws Exception {
            requireOriginal();grant.requireUnclaimedDateRead();grant.requireCalendar(view);full.requireStoredImage();
            need(!finished&&index>=0&&index<3&&view!=null&&view.run==grant.run&&full==view.calendarImage(grant)
                    &&view.id.equals(full.frame.observationId)&&deadline>SystemClock.elapsedRealtime()
                    &&deadline<=grant.deadline,"SEQUENCE_LIVE_OCR");
            if(current==null){
                need(observations.add(view.id),"SEQUENCE_DISTINCT_COMPLETE_READ");
                current=view;image=full;
            }else need(current==view&&image==full,"SEQUENCE_ONE_CURRENT_READ");
            if(index==0)need(pending==null&&pixels==null&&occlusion==null,"SEQUENCE_INITIAL_READ");
            else {
                need(pending!=null&&pending.getBoolean("admitted")&&pending.getInt("replacement_read_index")==index
                        &&budget.consumed()==index&&view.started>=pending.getLong("wait_finished_elapsed_ms")
                        &&view.completed<budget.overall()&&deadline<=budget.overall(),"SEQUENCE_ORDERED_FRESH_READ");
                GeneralAppObservation old=pixels!=null?pixels.child.view:occlusion.view;
                GeneralAppVisualCapture oldImage=pixels!=null?pixels.child.source:occlusion.source;
                need(view!=old&&full!=oldImage&&!view.id.equals(old.id)&&view.graph.window.id==old.graph.window.id
                        &&full.frame.width==oldImage.frame.width&&full.frame.height==oldImage.frame.height,
                        "SEQUENCE_SAME_OWNED_WINDOW_AND_GEOMETRY");
                if(pixels!=null)need(view!=pixels.pixels.fresh&&!view.id.equals(pixels.pixels.fresh.id)
                        &&view.started>=pixels.pixels.prepared.inputDeadline,"SEQUENCE_OLD_TICKET_EXPIRED");
            }
        }
        String rawName(GeneralAppObservation view,GeneralAppVisualCapture full,long deadline)throws Exception{
            requireOcr(view,full,deadline);
            return "calendar-tool-"+grant.id+"-date-read-"+index+"-ocr-raw.json";
        }
        void record(GeneralAppObservation view,GeneralAppVisualCapture full,GeneralAppVisualSemantics actual,
                GeneralAppCalendarGeometry.Reading reading)throws Exception {
            requireOcr(view,full,actual.evidence.getLong("deadline_elapsed_ms"));
            need(!readRecorded&&actual.source==full,"SEQUENCE_COMPLETE_READ_ONCE");semantics=actual;
            JSONObject bundle=new JSONObject().put("schema","hepta.general-calendar-complete-read.v1")
                    .put("sequence_read_index",index).put("grant",grant.evidence()).put("source",view.evidence)
                    .put("visual",full.evidence).put("ocr",actual.evidence)
                    .put("reading",reading==null?JSONObject.NULL:reading.evidence())
                    .put("input_authority_granted",false).put("historical_fixture_used",false);
            currentBundle=bundle.toString();write(grant,"date-read-"+index,bundle);readRecorded=true;
            reads.put(new JSONObject().put("read_index",index).put("observation_id",view.id)
                    .put("image_sha256",full.frame.imageSha256).put("pixels_sha256",full.pixelsSha256)
                    .put("complete_read_sha256",hash(currentBundle))
                    .put("reading_sha256",reading==null?JSONObject.NULL:reading.sha256)
                    .put("started_elapsed_ms",view.started).put("finished_elapsed_ms",view.completed));
        }
        private JSONObject commonRejection(String kind,long failed,long overall)throws Exception {
            need(!finished&&readRecorded&&current!=null&&image!=null&&semantics!=null
                    &&index==budget.consumed()&&budget.started()==index+1,"SEQUENCE_ACTUAL_CURRENT_REJECTION");
            return new JSONObject().put("schema","hepta.general-calendar-shared-read-rejection.v1")
                    .put("rejection_index",rejections.length()+1).put("source_read_index",index)
                    .put("kind",kind).put("source_observation_id",current.id)
                    .put("source_graph_sha256",current.graph.sha256).put("source_window_set_sha256",current.graph.window.set.sha256)
                    .put("source_image_sha256",image.frame.imageSha256).put("source_pixels_sha256",image.pixelsSha256)
                    .put("failed_elapsed_ms",failed).put("original_overall_deadline_elapsed_ms",overall)
                    .put("open_attempt_id",grant.evidence().get("open_attempt_id")).put("date_attempt_id",JSONObject.NULL)
                    .put("dispatch_claim_issued",false).put("input_attempted",false)
                    .put("shared_consumed_before",budget.consumed()).put("shared_consumed_after",budget.consumed())
                    .put("admission_elapsed_ms",JSONObject.NULL).put("not_before_elapsed_ms",JSONObject.NULL)
                    .put("admission_error",JSONObject.NULL).put("admitted",false)
                    .put("replacement_read_index",JSONObject.NULL).put("wait_started_elapsed_ms",JSONObject.NULL)
                    .put("wait_finished_elapsed_ms",JSONObject.NULL).put("old_ticket_deadline_elapsed_ms",JSONObject.NULL)
                    .put("old_child_retired",false).put("old_broker_ticket_cancelled_or_renewed",false)
                    .put("original_deadlines_extended",false).put("serialized_record_grants_authority",false);
        }
        void reject(UnclaimedCalendarOcclusion blocked)throws Exception {
            requireOriginal();grant.requireUnclaimedDateRead();
            need(blocked!=null&&blocked.getSuppressed().length==0&&blocked.grant==grant&&blocked.view==current
                    &&blocked.source==image&&blocked.semantics==semantics&&!blocked.claimed&&!blocked.completed,
                    "SEQUENCE_ACTUAL_DRAINED_OCCLUSION");
            image.requireStoredImage();
            JSONObject record=commonRejection(blocked.toast!=null?"price_update_toast":"target_row_occlusion",
                    blocked.failedAt,blocked.overall).put("source_reading_refusal",
                    blocked.toast!=null?blocked.toast.evidence():blocked.refusal.evidence())
                    .put("pixel_rejection",JSONObject.NULL).put("rejected_prepare_attempt_id",JSONObject.NULL)
                    .put("rejected_fresh_observation_id",JSONObject.NULL).put("rejected_graph_sha256",JSONObject.NULL)
                    .put("rejected_window_set_sha256",JSONObject.NULL);
            blocked.claimed=true;admit(record,false,blocked.overall,-1);pixels=null;occlusion=blocked;waitForNext(record);
        }
        void reject(UnclaimedDatePixelsChanged changed)throws Exception {
            requireOriginal();need(changed!=null&&changed.getSuppressed().length==0&&changed.child.grant==grant
                    &&changed.child.view==current&&changed.child.source==image&&changed.child.semantics==semantics,
                    "SEQUENCE_ACTUAL_DRAINED_PIXEL_WITNESS");
            grant.requireUnclaimedDate(changed.child);changed.claim(grant);
            JSONObject record=commonRejection("pixels_changed",changed.pixels.failedAt,changed.overall)
                    .put("source_reading_refusal",JSONObject.NULL).put("pixel_rejection",changed.pixels.evidence())
                    .put("rejected_prepare_attempt_id",changed.attempt)
                    .put("rejected_fresh_observation_id",changed.pixels.fresh.id)
                    .put("rejected_graph_sha256",changed.pixels.fresh.graph.sha256)
                    .put("rejected_window_set_sha256",changed.pixels.fresh.graph.window.set.sha256)
                    .put("old_ticket_deadline_elapsed_ms",changed.pixels.prepared.inputDeadline);
            admit(record,true,changed.overall,changed.pixels.prepared.inputDeadline);
            grant.retireSequenceDateChild(changed);record.put("old_child_retired",true);
            pixels=changed;occlusion=null;waitForNext(record);
        }
        private void admit(JSONObject record,boolean pixel,long overall,long ticket)throws Exception {
            rejections.put(record);
            try {
                long admitted=SystemClock.elapsedRealtime();budget.admit(pixel,overall,ticket,admitted);
                record.put("admission_elapsed_ms",admitted).put("not_before_elapsed_ms",pixel?ticket:Math.addExact(admitted,250));
                record.put("admitted",true).put("shared_consumed_after",budget.consumed())
                        .put("replacement_read_index",budget.consumed());pending=record;
            }catch(Exception stopped){
                record.put("shared_consumed_after",budget.consumed()).put("admission_error",HeptaAccessibilityService.message(stopped));
                throw stopped;
            }
        }
        private void waitForNext(JSONObject record)throws Exception {
            long started=SystemClock.elapsedRealtime();record.put("wait_started_elapsed_ms",started);
            while(true){
                grant.requireUnclaimedDateRead();long millis=budget.waitMillis(SystemClock.elapsedRealtime());
                if(millis==0)break;Thread.sleep(millis);
            }
            grant.requireUnclaimedDateRead();long ended=SystemClock.elapsedRealtime();
            budget.waited(ended);record.put("wait_finished_elapsed_ms",ended);
        }
        void returned()throws Exception {
            requireOriginal();need(!finished&&readRecorded&&currentBundle!=null&&selected<0
                    &&!grant.evidence().isNull("date_attempt_id"),"SEQUENCE_ONE_DATE_RETURN");
            selected=index;returned=true;
            MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"calendar-tool-"+grant.id+"-reading.json"),
                    currentBundle.getBytes(StandardCharsets.UTF_8));
        }
        JSONObject evidence(Exception failure)throws Exception {
            JSONObject g=grant.evidence();
            return new JSONObject().put("schema","hepta.general-calendar-date-read-sequence.v2")
                    .put("grant_id",grant.id).put("task_id",grant.taskId).put("generation",grant.generation)
                    .put("owner_sha256",grant.ownerSha).put("target_sha256",grant.targetSha)
                    .put("authorization_sha256",grant.authorizationSha).put("parent_model_run_id",grant.modelRun)
                    .put("requested_date",grant.date.toString()).put("policy",sharedReadPolicy())
                    .put("original_work_deadline_elapsed_ms",grant.workDeadline)
                    .put("local_tool_deadline_elapsed_ms",grant.deadline)
                    .put("original_overall_deadline_elapsed_ms",grant.dateReadBudget.original())
                    .put("complete_reads_started",budget.started()).put("shared_reobservations_consumed",budget.consumed())
                    .put("reads",new JSONArray(reads.toString())).put("rejections",new JSONArray(rejections.toString()))
                    .put("selected_read_index",selected<0?JSONObject.NULL:selected)
                    .put("date_input_returned",returned).put("date_attempt_id",g.get("date_attempt_id"))
                    .put("open_attempt_id",g.get("open_attempt_id")).put("input_attempts",grant.run.actions-grant.initialActions)
                    .put("error",failure==null?JSONObject.NULL:HeptaAccessibilityService.message(failure))
                    .put("original_deadlines_extended",false).put("old_broker_ticket_cancelled_or_renewed",false)
                    .put("serialized_record_grants_authority",false);
        }
        void finish(Exception failure)throws Exception {
            requireOriginal();need(!finished,"SEQUENCE_TERMINAL_ONCE");finished=true;budget.end();
            write(grant,"date-read-sequence",evidence(failure));
        }
    }
    private static GeneralAppCalendarGeometry.Reading selectDate(final GeneralAppCalendarReadGrant grant)throws Exception {
        while(true){
            final long deadline=grant.readSequence.deadline();grant.readSequence.start();
            try(GeneralAppObservation calendar=GeneralAppObservation.captureCalendarTool(grant,deadline,false)){
                grant.requireCalendar(calendar);
                GeneralAppVisualCapture full=calendar.captureCalendarImage(grant,deadline);
                GeneralAppVisualSemantics semantics=GeneralAppVisualSemantics.readSequence(
                        calendar,full,Math.min(deadline,SystemClock.elapsedRealtime()+10000),grant.readSequence);
                grant.requireOwnerThread();calendar.requireCalendarCurrent(grant,deadline,true);
                GeneralAppCalendarGeometry.Reading reading;
                try {
                    reading=inspectReadyDateOnlyV4(calendar.evidence.getJSONArray("nodes"),calendar.graph.window.id,
                            full.frame.width,full.frame.height,grant.date,semantics.evidence.getJSONArray("boxes"));
                }catch(GeneralAppCalendarGeometry.PriceUpdateToastPresent rejected){
                    grant.readSequence.record(calendar,full,semantics,null);
                    throw new UnclaimedCalendarOcclusion(grant,calendar,full,semantics,null,rejected);
                }catch(GeneralAppCalendarGeometry.OccludedTargetRow rejected){
                    grant.readSequence.record(calendar,full,semantics,null);
                    throw new UnclaimedCalendarOcclusion(grant,calendar,full,semantics,rejected,null);
                }catch(Exception rejected){
                    // Retain the complete failed reading for diagnosis before its live view closes.
                    // The original refusal still ends this attempt and creates no input authority.
                    try{grant.readSequence.record(calendar,full,semantics,null);}
                    catch(Exception auditFailure){rejected.addSuppressed(auditFailure);}
                    throw rejected;
                }
                grant.readSequence.record(calendar,full,semantics,reading);
                Child select=new Child(grant,calendar,null,null,full,semantics,reading);
                ActionDecision selected=ActionDecision.calendarWorkflowPoint(select,calendar.id,full.frame.imageSha256,reading.x,reading.y);
                dispatch(select,selected,grant.firstStep+1);grant.readSequence.returned();return reading;
            }catch(UnclaimedCalendarOcclusion rejected){
                try{grant.readSequence.reject(rejected);}catch(Exception stopped){stopped.addSuppressed(rejected);throw stopped;}
            }catch(UnclaimedDatePixelsChanged rejected){
                try{grant.readSequence.reject(rejected);}catch(Exception stopped){stopped.addSuppressed(rejected);throw stopped;}
            }
        }
    }

    /** Budget data only. This object cannot construct a Child, ticket or claim. */
    static final class DateReadBudget {
        private long overall=-1,notBefore=-1;private boolean rejected;
        long fix(long proposed,long now){
            need(now>=0&&proposed>now,"DATE_OVERALL_DEADLINE");
            if(overall<0)overall=proposed;
            long result=Math.min(overall,proposed);
            need(result-now>=1500,"DATE_ORIGINAL_OVERALL_EXHAUSTED");return result;
        }
        void reject(long expectedOverall,long ticketDeadline,long now){
            need(!rejected&&overall==expectedOverall&&now>=0&&now<overall
                    &&ticketDeadline>0&&ticketDeadline<overall,"ONE_DATE_REOBSERVATION_WITHIN_ORIGINAL_OVERALL");
            rejected=true;notBefore=ticketDeadline;
        }
        void rejectOcclusion(long expectedOverall,long now){
            need(!rejected&&overall==expectedOverall&&now>=0&&overall-now>=1750,
                    "ONE_OCCLUSION_REOBSERVATION_WITHIN_ORIGINAL_OVERALL");
            rejected=true;notBefore=now+250;
        }
        long waitMillis(long now){
            need(rejected&&now>=0&&now<overall,"DATE_REOBSERVATION_ORIGINAL_DEADLINE");
            return now>=notBefore?0:Math.min(25,notBefore-now);
        }
        long replacementDeadline(long now){
            need(rejected&&now>=notBefore&&overall-now>=1500,"DATE_REOBSERVATION_BUDGET");
            return overall;
        }
        long original(){return overall;}
    }
    /** Live, pre-Child read rejection. OCR status text can delay a read but
     * cannot supply a day, coordinate, Child, claim or native input authority. */
    static final class UnclaimedCalendarOcclusion extends java.io.IOException {
        final GeneralAppCalendarReadGrant grant;
        final GeneralAppObservation view;
        final GeneralAppVisualCapture source;
        final GeneralAppVisualSemantics semantics;
        final GeneralAppCalendarGeometry.OccludedTargetRow refusal;
        final GeneralAppCalendarGeometry.PriceUpdateToastPresent toast;
        final long failedAt,overall;
        private boolean claimed,completed;
        long waitStarted=-1,waitFinished=-1;
        private UnclaimedCalendarOcclusion(GeneralAppCalendarReadGrant grant,GeneralAppObservation view,
                GeneralAppVisualCapture source,GeneralAppVisualSemantics semantics,
                GeneralAppCalendarGeometry.OccludedTargetRow refusal,
                GeneralAppCalendarGeometry.PriceUpdateToastPresent toast)throws Exception {
            super(toast==null?"GENERAL_CALENDAR_PRICE_UPDATE_OCCLUDED_BEFORE_CHILD"
                    :"GENERAL_CALENDAR_PRICE_UPDATE_PRESENT_BEFORE_CHILD");
            need((refusal==null)!=(toast==null),"ONE_TYPED_PRECHILD_PRICE_UPDATE_REFUSAL");
            this.grant=grant;this.view=view;this.source=source;this.semantics=semantics;this.refusal=refusal;this.toast=toast;
            grant.requireUnclaimedDateRead();grant.requireCalendar(view);
            need(source==view.calendarImage(grant)&&semantics.source==source
                    &&view.id.equals(source.frame.observationId),"OCCLUSION_ORIGINAL_IMAGE_OCR");
            source.requireStoredImage();failedAt=SystemClock.elapsedRealtime();
            overall=grant.dateReadBudget.fix(GeneralAppObservation.backPreparationDeadline(failedAt,view.started,
                    grant.deadline,grant.run.resource.expires),failedAt);
        }
        void begin()throws Exception {
            grant.requireUnclaimedDateRead();source.requireStoredImage();
            need(!claimed&&!completed&&SystemClock.elapsedRealtime()>=failedAt,"ONE_LIVE_OCCLUSION_WITNESS");
            grant.dateReadBudget.rejectOcclusion(overall,SystemClock.elapsedRealtime());claimed=true;
        }
        void requireNewOcr(GeneralAppObservation current,GeneralAppVisualCapture full,long deadline)throws Exception {
            grant.requireUnclaimedDateRead();grant.requireCalendar(current);source.requireStoredImage();
            need(claimed&&!completed&&current!=view&&!current.id.equals(view.id)
                    &&current.graph.window.id==view.graph.window.id&&current.started>=waitFinished
                    &&waitStarted>=failedAt&&waitFinished>=waitStarted+250
                    &&current.completed<overall&&deadline<=overall&&SystemClock.elapsedRealtime()<deadline,
                    "COMPLETE_FRESH_OCCLUSION_REOBSERVATION");
            need(full!=source&&full==current.calendarImage(grant)&&current.id.equals(full.frame.observationId)
                    &&full.frame.width==source.frame.width&&full.frame.height==source.frame.height
                    &&!source.frame.imageSha256.equals(full.frame.imageSha256),"NEW_UNMASKED_OCCLUSION_IMAGE");
        }
        JSONObject evidence()throws Exception {
            return new JSONObject().put("schema",toast==null?"hepta.general-calendar-prechild-occlusion-reobserve.v1"
                    :"hepta.general-calendar-prechild-toast-reobserve.v1")
                    .put("phase","rejected_before_child").put("grant_id",grant.id).put("task_id",grant.taskId)
                    .put("generation",grant.generation).put("owner_sha256",grant.ownerSha).put("target_sha256",grant.targetSha)
                    .put("parent_model_run_id",grant.modelRun).put("source_observation_id",view.id)
                    .put("source_graph_sha256",view.graph.sha256).put("source_window_set_sha256",view.graph.window.set.sha256)
                    .put("source_image_sha256",source.frame.imageSha256).put("source_pixels_sha256",source.pixelsSha256)
                    .put("source_ocr_boxes_sha256",hash(semantics.evidence.getJSONArray("boxes").toString()))
                    .put("source_ocr_raw_name","calendar-tool-"+grant.id+"-ocr-raw.json")
                    .put("source_reading_refusal",toast==null?refusal.evidence():toast.evidence()).put("failed_elapsed_ms",failedAt)
                    .put("original_planning_started_elapsed_ms",view.started).put("original_overall_deadline_elapsed_ms",overall)
                    .put("original_action_attempts",grant.initialActions).put("action_attempts_at_rejection",grant.run.actions)
                    .put("open_attempt_id",grant.evidence().get("open_attempt_id")).put("date_attempt_id",JSONObject.NULL)
                    .put("date_child_created",false).put("dispatch_claim_issued",false).put("input_attempted",false)
                    .put("read_only_reobservation_count",1).put("shares_original_date_reobserve_limit",true)
                    .put("original_deadlines_extended",false).put("missing_digits_inferred",false)
                    .put("serialized_record_grants_authority",false);
        }
        JSONObject complete(GeneralAppObservation current,GeneralAppVisualCapture full,GeneralAppVisualSemantics actual,
                GeneralAppCalendarGeometry.Reading reading)throws Exception {
            requireNewOcr(current,full,overall);
            need(actual.source==full&&grant.date.equals(reading.date),"NEW_COMPLETE_OCCLUSION_GROUNDING");
            JSONObject value=evidence().put("phase","reobserved_before_child")
                    .put("wait_started_elapsed_ms",waitStarted).put("wait_finished_elapsed_ms",waitFinished)
                    .put("replanned_observation_id",current.id).put("replanned_graph_sha256",current.graph.sha256)
                    .put("replanned_window_set_sha256",current.graph.window.set.sha256)
                    .put("replanned_started_elapsed_ms",current.started).put("replanned_finished_elapsed_ms",current.completed)
                    .put("replanned_image_sha256",full.frame.imageSha256).put("replanned_pixels_sha256",full.pixelsSha256)
                    .put("replanned_ocr_raw_name","calendar-tool-"+grant.id+"-ocr-occlusion-reobserve-raw.json")
                    .put("replanned_reading_sha256",reading.sha256);
            completed=true;return value;
        }
    }

    /** An immutable live rejection; serialized records cannot recreate it. */
    static final class UnclaimedDatePixelsChanged extends java.io.IOException {
        final Child child;final GeneralAppVisualCapture.UnsentPixelsChanged pixels;
        final String attempt;final long overall;private boolean claimed,completed;
        long waitStarted=-1,waitFinished=-1;
        private UnclaimedDatePixelsChanged(Child child,String attempt,long overall,
                GeneralAppVisualCapture.UnsentPixelsChanged pixels){
            super(pixels.getMessage());
            this.child=child;this.attempt=attempt;this.overall=overall;this.pixels=pixels;
        }
        void claim(GeneralAppCalendarReadGrant grant)throws Exception{
            need(!claimed&&!completed&&grant==child.grant&&child.finished&&child.point&&child.datePixelsStale==this,
                    "ONE_DATE_PIXEL_WITNESS");pixels.requireFor(child.source,pixels.prepared);claimed=true;
        }
        void requireSequenceRetirement(GeneralAppCalendarReadGrant grant)throws Exception{
            need(claimed&&!completed&&grant==child.grant&&child.finished&&child.datePixelsStale==this,
                    "SEQUENCE_PERMANENTLY_RETIRED_CHILD");pixels.requireFor(child.source,pixels.prepared);
        }
        JSONObject evidence()throws Exception{
            GeneralAppCalendarReadGrant g=child.grant;
            return new JSONObject().put("schema","hepta.general-calendar-date-preinput-reobserve.v1")
                    .put("phase","rejected_before_claim").put("grant_id",g.id).put("task_id",g.taskId)
                    .put("generation",g.generation).put("owner_sha256",g.ownerSha).put("target_sha256",g.targetSha)
                    .put("parent_model_run_id",g.modelRun).put("source_observation_id",child.view.id)
                    .put("source_graph_sha256",child.view.graph.sha256).put("source_window_set_sha256",child.view.graph.window.set.sha256)
                    .put("rejected_fresh_observation_id",pixels.fresh.id).put("rejected_graph_sha256",pixels.fresh.graph.sha256)
                    .put("rejected_window_set_sha256",pixels.fresh.graph.window.set.sha256)
                    .put("rejected_prepare_attempt_id",attempt).put("pixel_rejection",pixels.evidence())
                    .put("original_planning_started_elapsed_ms",child.view.started)
                    .put("original_overall_deadline_elapsed_ms",overall)
                    .put("original_action_attempts",g.initialActions).put("action_attempts_at_rejection",g.run.actions)
                    .put("open_attempt_id",g.evidence().get("open_attempt_id")).put("date_attempt_id",JSONObject.NULL)
                    .put("dispatch_claim_issued",false).put("input_attempted",false).put("input_replayed",false)
                    .put("old_child_retired",true).put("old_app_preparation_discarded",true)
                    .put("old_broker_ticket_cancelled_or_renewed",false).put("read_only_reobservation_count",1)
                    .put("original_deadlines_extended",false).put("serialized_record_grants_authority",false);
        }
        /** The second OCR may only name a new audit file for this live witness.
         * This check creates no input authority and keeps the first raw original. */
        void requireNewOcr(GeneralAppObservation current,GeneralAppVisualCapture full,long deadline)throws Exception {
            GeneralAppCalendarReadGrant grant=child.grant;
            grant.requireUnclaimedDate(child);grant.requireCalendar(current);
            need(claimed&&!completed&&current!=child.view&&current!=pixels.fresh
                    &&!current.id.equals(child.view.id)&&!current.id.equals(pixels.fresh.id)
                    &&current.graph.window.id==child.view.graph.window.id&&current.started>=pixels.failedAt
                    &&current.completed<overall&&deadline<=overall&&SystemClock.elapsedRealtime()<deadline
                    &&waitStarted>=pixels.failedAt&&waitFinished>=waitStarted
                    &&waitFinished>=pixels.prepared.inputDeadline&&current.started>=waitFinished,
                    "COMPLETE_FRESH_DATE_REOBSERVATION");
            need(full!=child.source&&full==current.calendarImage(grant)
                    &&current.id.equals(full.frame.observationId),"NEW_DATE_IMAGE_FOR_OCR");
        }
        JSONObject complete(GeneralAppCalendarReadGrant grant,GeneralAppObservation current,
                GeneralAppVisualCapture full,GeneralAppVisualSemantics semantics,
                GeneralAppCalendarGeometry.Reading reading)throws Exception {
            need(grant==child.grant,"ORIGINAL_DATE_REOBSERVATION_GRANT");
            requireNewOcr(current,full,overall);
            need(semantics.source==full&&reading!=child.reading&&grant.date.equals(reading.date),
                    "NEW_DATE_IMAGE_OCR_AND_GROUNDING");
            JSONObject record=evidence().put("phase","reobserved_before_claim")
                    .put("wait_started_elapsed_ms",waitStarted).put("wait_finished_elapsed_ms",waitFinished)
                    .put("replanned_observation_id",current.id).put("replanned_graph_sha256",current.graph.sha256)
                    .put("replanned_window_set_sha256",current.graph.window.set.sha256)
                    .put("replanned_started_elapsed_ms",current.started).put("replanned_finished_elapsed_ms",current.completed)
                    .put("replanned_image_sha256",full.frame.imageSha256).put("replanned_pixels_sha256",full.pixelsSha256)
                    .put("replanned_reading_sha256",reading.sha256);
            completed=true;return record;
        }
    }
    /** One fresh local plan is permitted only after the exact pre-claim frame gate.
     * The retained model origin/grant and every original deadline stay fixed.
     * No catch surrounds the replacement dispatch: a second stale terminates. */
    private static void openCalendar(GeneralAppCalendarReadGrant grant,GeneralAppObservation originalForm)throws Exception {
        try {dispatchOpen(grant,originalForm);}
        catch(UnclaimedOpeningFrameChanged changed){
            grant.requireUnclaimedOpening(changed.child);
            if(grant.run.hcsnSearchRequest!=null)grant.run.hcsnSearchRequest.discardedDateOpening(changed);
            try(GeneralAppObservation current=GeneralAppObservation.captureCalendarTool(grant,changed.preparationDeadline,false)){
                grant.replanUnclaimedOpening(changed,current);
                write(grant,"replan",grant.openingReplanEvidence());
                dispatchOpen(grant,current);
            }
        }
    }
    private static void dispatchOpen(GeneralAppCalendarReadGrant grant,GeneralAppObservation form)throws Exception {
        CtripFlightFields.Form planned=grant.openingForm(form);
        String node=planned.date.id;
        GeneralAppObservation.Node dateNode=form.graph.nodes.get(node);
        need(dateNode!=null&&literalDateControl(dateNode.json(),planned.date.text),"ACTUAL_LITERAL_DATE_CONTROL");
        if(grant.run.hcsnSearchRequest!=null)grant.run.hcsnSearchRequest.beforeDateTool(form);
        String label=ObservedTargetLabels.project(dateNode.semantic(form.graph.nodes));
        Child open=new Child(grant,form,node,label,null,null,null);
        ActionDecision action=ActionDecision.calendarWorkflowNode(open,form.id,node,label);
        dispatch(open,action,grant.firstStep);
    }
    /** Closed live witness. Only Child.changedBeforeClaim can create this after
     * Observation's full-frame comparison and before UUID, claim or input. */
    static final class UnclaimedOpeningFrameChanged extends java.io.IOException {
        final Child child;
        final long preparationStarted,preparationDeadline,failedAt;
        final String rejectedObservation,rejectedGraph,rejectedWindowSet;
        private boolean consumed;
        private UnclaimedOpeningFrameChanged(Child child,GeneralAppObservation rejected,long began,long deadline,long now){
            super("GENERAL_APP_FRAME_CHANGED_BEFORE_ACTION");this.child=child;
            preparationStarted=began;preparationDeadline=deadline;failedAt=now;
            rejectedObservation=rejected.id;rejectedGraph=rejected.graph.sha256;rejectedWindowSet=rejected.graph.window.set.sha256;
        }
        synchronized JSONObject consume(GeneralAppCalendarReadGrant grant,GeneralAppObservation current)throws Exception {
            need(!consumed&&grant==child.grant&&child.preclaimStale==this&&child.finished&&!child.point,
                    "ONE_ORIGINAL_UNCLAIMED_OPENING_WITNESS");
            grant.requireUnclaimedOpening(child);
            need(current!=child.view&&!current.id.equals(child.view.id)&&!current.id.equals(rejectedObservation)
                    &&current.started>=failedAt&&current.completed<preparationDeadline
                    &&SystemClock.elapsedRealtime()<preparationDeadline,"FRESH_REPLAN_WITHIN_ORIGINAL_PREPARATION");
            JSONObject record=new JSONObject().put("schema","hepta.general-calendar-preinput-replan.v1")
                    .put("grant_id",grant.id).put("task_id",grant.taskId).put("generation",grant.generation)
                    .put("owner_sha256",grant.ownerSha).put("parent_model_run_id",grant.modelRun)
                    .put("source_observation_id",child.view.id).put("source_graph_sha256",child.view.graph.sha256)
                    .put("source_window_set_sha256",child.view.graph.window.set.sha256)
                    .put("rejected_fresh_observation_id",rejectedObservation).put("rejected_graph_sha256",rejectedGraph)
                    .put("rejected_window_set_sha256",rejectedWindowSet)
                    .put("replanned_observation_id",current.id).put("replanned_graph_sha256",current.graph.sha256)
                    .put("replanned_window_set_sha256",current.graph.window.set.sha256)
                    .put("original_preparation_started_elapsed_ms",preparationStarted)
                    .put("original_preparation_deadline_elapsed_ms",preparationDeadline).put("rejected_elapsed_ms",failedAt)
                    .put("replanned_started_elapsed_ms",current.started).put("replanned_finished_elapsed_ms",current.completed)
                    .put("original_action_attempts",grant.initialActions).put("action_attempts_at_replan",grant.run.actions)
                    .put("error",getMessage()).put("open_attempt_id",JSONObject.NULL).put("date_attempt_id",JSONObject.NULL)
                    .put("dispatch_claim_issued",false).put("input_attempted",false).put("input_replayed",false)
                    .put("old_child_retired",true).put("read_only_reobservation_count",1)
                    .put("original_deadlines_extended",false).put("serialized_record_grants_authority",false);
            consumed=true;return record;
        }
    }
    private static void dispatch(Child child,ActionDecision action,int ordinal)throws Exception {
        child.bindAction(action);child.enterService(child.grant.taskId,child.grant.authorizationSha,
                child.grant.modelRun,child.view.id);
        JSONObject receipt=child.view.dispatch(action,child.grant.modelRun);
        child.requireReturned(child.view,action,child.grant.modelRun,receipt);
        // History validates the real returned action before any business progress.
        recordAccepted(child.grant.run.actionHistory,child.grant.run.flight,ordinal,child.view.evidence,
                action,child.grant.modelRun,receipt);
        child.grant.returned(child,child.point,receipt);child.finished=true;
        if(!child.point&&child.grant.run.hcsnSearchRequest!=null)child.grant.run.hcsnSearchRequest.afterDateOpen(receipt);
    }
    static void recordAccepted(GeneralAppActionHistory history,GeneralAppFlightResult.Progress progress,int ordinal,
            JSONObject source,ActionDecision action,String modelRun,JSONObject actualReturn)throws Exception {
        history.record(ordinal,source,action,modelRun,actualReturn);
        progress.accepted(source,actualReturn);
    }
    private static void pause(GeneralAppCalendarReadGrant grant,long millis)throws Exception {
        grant.requireOwnerThread();need(SystemClock.elapsedRealtime()+millis<grant.deadline,"ORIGINAL_TOOL_DEADLINE");
        Thread.sleep(millis);grant.requireOwnerThread();
    }
    private static void write(GeneralAppCalendarReadGrant grant,String part,JSONObject object)throws Exception {
        MobiMindPrivateFiles.writeNew(new File(grant.resource.directory,"calendar-tool-"+grant.id+"-"+part+".json"),
                object.toString().getBytes(StandardCharsets.UTF_8));
    }

    /** Closed concrete origin. Only this class, with an actual retained Run,
     * can construct a child. There is no parser or public capability constructor. */
    static final class Child implements ActionDecision.ToolChildOrigin {
        final GeneralAppCalendarReadGrant grant;
        final GeneralAppObservation view;
        final boolean point;
        final GeneralAppVisualCapture source;
        final GeneralAppVisualSemantics semantics;
        final GeneralAppCalendarGeometry.Reading reading;
        final GeneralAppCalendarPanel panel;
        final String panelPixelsSha256;
        final boolean roundedPanel;
        private final String node,label,boxesSha;
        private final GeneralAppCalendarOpenForm originalOpenForm;
        private ActionDecision action;
        private boolean entered,finished;
        private UnclaimedOpeningFrameChanged preclaimStale;
        private UnclaimedDatePixelsChanged datePixelsStale;
        private Child(GeneralAppCalendarReadGrant grant,GeneralAppObservation view,String node,String label,
                GeneralAppVisualCapture source,GeneralAppVisualSemantics semantics,GeneralAppCalendarGeometry.Reading reading)throws Exception {
            this.grant=grant;this.view=view;this.node=node;this.label=label;this.source=source;this.semantics=semantics;this.reading=reading;
            point=source!=null;grant.requireOwnerThread();grant.requireObservation(view);
            if(point){
                need(node==null&&label==null&&semantics!=null&&reading!=null&&semantics.source==source
                        &&source==view.calendarImage(grant)&&view.id.equals(source.frame.observationId)
                        &&grant.date.equals(reading.date),"POINT_SOURCE_BINDING");
                grant.requireCalendar(view);source.requireStoredImage();
                String readingVersion=reading.evidence().getString("schema");
                need(GeneralAppCalendarGeometry.DATE_ONLY_SCHEMA_V2.equals(readingVersion)
                        ||GeneralAppCalendarGeometry.DATE_ONLY_SCHEMA_V3.equals(readingVersion)
                        ||GeneralAppCalendarGeometry.DATE_ONLY_SCHEMA_V4.equals(readingVersion),"ORIGINAL_READING_VERSION");
                GeneralAppCalendarGeometry.Reading actual=GeneralAppCalendarGeometry.DATE_ONLY_SCHEMA_V4.equals(readingVersion)
                        ?GeneralAppCalendarGeometry.inspectDateOnlyV4(view.evidence.getJSONArray("nodes"),
                                view.graph.window.id,source.frame.width,source.frame.height,grant.date,boxes(semantics))
                        :GeneralAppCalendarGeometry.DATE_ONLY_SCHEMA_V3.equals(readingVersion)
                        ?GeneralAppCalendarGeometry.inspectDateOnlyV3(view.evidence.getJSONArray("nodes"),
                                view.graph.window.id,source.frame.width,source.frame.height,grant.date,boxes(semantics))
                        :GeneralAppCalendarGeometry.inspectDateOnlyV2(view.evidence.getJSONArray("nodes"),
                                view.graph.window.id,source.frame.width,source.frame.height,grant.date,boxes(semantics));
                need(actual.sha256.equals(reading.sha256),"ORIGINAL_FULL_OCR_READING_BINDING");
                boxesSha=hash(boxes(semantics).toString());originalOpenForm=null;
                GeneralAppCalendarPanel eligible=null;
                if(view.graph.window.set.rows.length()==1){
                    try {
                        eligible=GeneralAppCalendarPanel.inspect(view.evidence.getJSONArray("nodes"),view.graph.window.id,
                                source.frame.width,source.frame.height,grant.date,reading);
                    }catch(GeneralAppCalendarPanel.Unsupported unsupported){
                        // Pure unsupported layout only, before any scope/ticket exists.
                        // Owner, grant, original Reading, JSON types, image and time failures escape.
                    }
                }
                panel=eligible;
                GeneralAppVisualCapture.PixelRead pixels=panel==null?null:source.selectPanelPixels(panel,roundedLayout());
                panelPixelsSha256=pixels==null?null:pixels.panel;roundedPanel=pixels!=null&&pixels.rounded;
            } else {
                need(node!=null&&label!=null&&semantics==null&&reading==null&&grant.openingForm(view).date.id.equals(node),
                        "OPEN_DATE_SOURCE_BINDING");
                originalOpenForm=GeneralAppCalendarOpenForm.inspect(view.graph.json(),view.graph.window.id,node);
                requireOpenTarget(view,view.graph.nodes.get(node));boxesSha=null;panel=null;panelPixelsSha256=null;roundedPanel=false;
            }
        }
        /** V2 eligibility is narrower than the original complete AX panel:
         * one fixed viewport/role geometry and no OCR box in either cap. */
        private boolean roundedLayout()throws Exception {
            if(panel==null||!GeneralAppCalendarRoundedScope.geometry(panel.width,panel.height,panel.top)
                    ||view.evidence.getJSONArray("nodes").length()!=30)return false;
            JSONObject p=panel.evidence();
            String[] roles={"excluded_top_background","close","title","filter","list","viewport_month","footer"};
            int[][] bounds={{0,0,1224,169},{0,169,174,301},{174,169,1050,301},{856,327,1188,408},
                    {0,508,1224,2896},{0,508,1224,613},{0,2896,1224,2992}};
            for(int i=0;i<roles.length;i++){
                JSONArray actual=p.getJSONObject(roles[i]).getJSONArray("bounds");
                for(int j=0;j<4;j++)if(actual.getInt(j)!=bounds[i][j])return false;
            }
            JSONArray nodes=view.evidence.getJSONArray("nodes");
            for(int i=0;i<nodes.length();i++){
                JSONObject n=nodes.getJSONObject(i);String path=n.getString("path");
                if(!path.equals("0")&&!path.equals("0/0")&&!path.equals("0/1")&&!path.equals("0/2")
                        &&n.getJSONArray("bounds").getInt(1)<301)return false;
            }
            JSONArray all=boxes(semantics);
            for(int i=0;i<all.length();i++){
                JSONArray r=all.getJSONObject(i).getJSONArray("bounds_ltrb");
                if(GeneralAppCalendarRoundedScope.intersectsExcluded(r.getInt(0),r.getInt(1),r.getInt(2),r.getInt(3)))return false;
            }
            return true;
        }
        String pixelScope(){return roundedPanel?GeneralAppCalendarRoundedScope.REVISION:GeneralAppCalendarPanel.REVISION;}
        JSONObject roundedEvidence()throws Exception {
            need(roundedPanel&&panel!=null,"ROUNDED_SCOPE_SELECTED_BY_ORIGINAL_CHILD");
            return new JSONObject().put("schema",GeneralAppCalendarRoundedScope.SCHEMA)
                    .put("revision",GeneralAppCalendarRoundedScope.REVISION).put("shape_id",GeneralAppCalendarRoundedScope.SHAPE_ID)
                    .put("shape_sha256",GeneralAppCalendarRoundedScope.SHAPE_SHA256)
                    .put("width",panel.width).put("height",panel.height).put("top",panel.top)
                    .put("radius",GeneralAppCalendarRoundedScope.RADIUS).put("white_cap_rows",GeneralAppCalendarRoundedScope.WHITE_CAP_ROWS)
                    .put("excluded_pixel_count",GeneralAppCalendarRoundedScope.EXCLUDED_PIXELS)
                    .put("row_exclusions_per_side",new JSONArray(GeneralAppCalendarRoundedScope.cuts()))
                    .put("complete_panel_layout_sha256",panel.sha256).put("calendar_reading_sha256",reading.sha256)
                    .put("actual_node_count",30).put("all_ocr_boxes_outside_excluded_caps",true)
                    .put("source_contour_verified",true).put("each_fresh_capture_revalidates_contour",true)
                    .put("complete_native_rectangle_occlusion_retained",true).put("mask_derived_from_pair_difference",false)
                    .put("caller_supplied_mask",false).put("grants_input_authority",false);
        }
        /** Only this live typed date Child owns the derived scope. A wire
         * rectangle or saved evidence cannot construct or renew this object. */
        void requirePanel(GeneralAppObservation current,GeneralAppVisualCapture expected)throws Exception{
            need(point&&panel!=null&&source==expected&&current!=null&&current.run==grant.run,"PANEL_PRIVATE_CHILD");
            requireDispatch(grant.taskId,grant.authorizationSha,grant.modelRun,action);
            grant.requireCalendar(current);
            need(current.graph.window.set.rows.length()==1&&current.graph.sha256.equals(view.graph.sha256)
                    &&current.graph.window.same(view.graph.window)
                    &&current.after.taskTokenId.equals(view.after.taskTokenId)
                    &&current.after.parentTaskId==view.after.parentTaskId,"PANEL_COMPLETE_WINDOW_GRAPH");
            panel.requireSame(GeneralAppCalendarPanel.inspect(current.evidence.getJSONArray("nodes"),current.graph.window.id,
                    source.frame.width,source.frame.height,grant.date,reading));
        }
        private void bindAction(ActionDecision action){
            need(this.action==null&&action!=null&&action.toolChildOrigin==this&&"click".equals(action.action)
                    &&view.id.equals(action.observationId)&&CtripFlightFields.PACKAGE.equals(action.packageName)
                    &&(point? action.calendarPoint()&&action.nodeId==null&&action.nodeLabel==null
                        &&source.frame.imageSha256.equals(action.imageSha256)&&reading.x==action.x&&reading.y==action.y
                        : !action.visualPoint()&&node.equals(action.nodeId)&&label.equals(action.nodeLabel)),"EXACT_CHILD_ACTION");
            this.action=action;
        }
        public synchronized void enterService(String task,String authorizationSha,String modelRun,String observation){
            try {
                need(!entered&&!finished&&action!=null&&grant.taskId.equals(task)&&grant.authorizationSha.equals(authorizationSha)
                        &&grant.modelRun.equals(modelRun)&&view.id.equals(observation),"CHILD_ENTRY_IDENTITY_OR_REPLAY");
                grant.enterChild(this,point);entered=true;requireObservation(view,action,modelRun);
            }catch(Exception error){throw new IllegalStateException("GENERAL_CALENDAR_CHILD_ENTRY_REFUSED",error);}
        }
        public synchronized void requireDispatch(String task,String authorizationSha,String modelRun,ActionDecision actual){
            try {
                need(entered&&!finished&&actual==action&&actual.toolChildOrigin==this&&grant.taskId.equals(task)
                        &&grant.authorizationSha.equals(authorizationSha)&&grant.modelRun.equals(modelRun),"EXACT_ACTIVE_CHILD");
                grant.requireChild(this,point);grant.requireObservation(view);
                if(point){
                    grant.requireCalendar(view);need(source==view.calendarImage(grant)&&semantics.source==source
                            &&boxesSha.equals(hash(boxes(semantics).toString()))&&grant.date.equals(reading.date),"UNCHANGED_LOCAL_READING");
                    source.requireStoredImage();
                }
            }catch(Exception error){throw new IllegalStateException("GENERAL_CALENDAR_CHILD_DISPATCH_REFUSED",error);}
        }
        void requireObservation(GeneralAppObservation actual,ActionDecision selected,String modelRun){
            need(actual==view&&actual.run==grant.run,"ORIGINAL_CHILD_OBSERVATION");
            requireDispatch(grant.taskId,grant.authorizationSha,modelRun,selected);
        }
        /** A returned input may have closed its source window. Retain the live
         * owner/child and immutable source, but never re-authorize that input by
         * reading the old window after the effect. New business proof still
         * requires the separate full-form capture in acceptCalendarSelection. */
        private void requireReturned(GeneralAppObservation actual,ActionDecision selected,
                String modelRun,JSONObject receipt)throws Exception {
            consumeReturned(actual,selected,modelRun,receipt,SystemClock.elapsedRealtime());
            grant.requireChild(this,point);grant.requireObservation(view);
            if(point){
                grant.requireCalendar(view);
                need(source!=null&&semantics.source==source
                        &&view.id.equals(source.frame.observationId)
                        &&boxesSha.equals(hash(boxes(semantics).toString()))&&grant.date.equals(reading.date),
                        "RETURNED_ORIGINAL_LOCAL_READING");
                source.requireStoredImage();
            }
        }
        /** Same synchronous Child only. Consumption precedes receipt validation:
         * a malformed/unknown return never makes the spent child reusable.
         * This checks returned data; it cannot dispatch or prove the new page. */
        private synchronized void consumeReturned(GeneralAppObservation actual,ActionDecision selected,
                String modelRun,JSONObject receipt,long now)throws Exception {
            need(actual==view&&actual.run==grant.run&&entered&&!finished&&selected==action
                    &&selected!=null&&selected.toolChildOrigin==this&&grant.modelRun.equals(modelRun),
                    "EXACT_RETURNED_CHILD");
            finished=true;
            need(receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.getString("schema"))
                    &&"click".equals(receipt.getString("action"))&&Boolean.TRUE.equals(receipt.get("dispatch_attempted"))
                    &&Boolean.TRUE.equals(receipt.get("accepted"))&&Boolean.FALSE.equals(receipt.get("physical_input"))
                    &&!receipt.has("error"),"ACTUAL_ACCEPTED_CHILD_RETURN");
            JSONObject expected=grant.evidence(),before=view.evidence;
            String attempt=expected.getString(point?"date_attempt_id":"open_attempt_id");
            need(attempt.matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                    &&attempt.equals(receipt.getString("attempt_id")),"RETURNED_ORIGINAL_ATTEMPT");
            for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256"})
                need(expected.getString(key).equals(before.getString(key))
                        &&expected.getString(key).equals(receipt.getString(key)),"RETURNED_CHILD_"+key);
            need(view.id.equals(receipt.getString("observation_id"))&&view.id.equals(selected.observationId)
                    &&modelRun.equals(receipt.getString("model_run_id"))
                    &&modelRun.equals(receipt.getString("parent_model_run_id"))
                    &&grant.modelReceiptSha.equals(receipt.getString("model_receipt_sha256"))
                    &&grant.id.equals(receipt.getJSONObject("tool_workflow").getJSONObject("grant").getString("grant_id")),
                    "RETURNED_CHILD_ORIGIN");
            for(String key:new String[]{"display_id","window_id","task_id_android"})
                need(before.getInt(key)==receipt.getInt(key),"RETURNED_CHILD_"+key);
            JSONObject window=receipt.getJSONObject("window_ownership");
            need(window.getInt("display_id")==grant.displayId&&window.getInt("task_id")==grant.androidTask
                    &&window.getInt("parent_task_id")==grant.parentTask&&window.getInt("full_uid")==grant.targetUid
                    &&window.getInt("user_id")==10&&grant.taskToken.equals(window.getString("task_token_id")),
                    "RETURNED_CHILD_WINDOW_OWNER");
            long ended=receipt.getLong("finished_elapsed_ms");
            need(ended>=view.completed&&ended<=now&&now<grant.deadline,"RETURNED_CHILD_ORIGINAL_CLOCK");
            if(point)GeneralAppActionHistory.requireCalendarImageReceipt(before,receipt,view.id,
                    source.frame.imageSha256,reading.x,reading.y,modelRun);
        }
        long datePreparationDeadline(long proposed)throws Exception {
            need(point,"DATE_DEADLINE_DOMAIN");requireObservation(view,action,grant.modelRun);
            return grant.datePreparationDeadline(this,proposed);
        }
        UnclaimedDatePixelsChanged changedBeforeDateClaim(GeneralAppObservation original,ActionDecision selected,
                String modelRun,String attempt,long overall,GeneralAppVisualCapture.UnsentPixelsChanged changed)throws Exception {
            requireObservation(original,selected,modelRun);grant.requireUnclaimedDate(this);
            changed.requireFor(source,changed.prepared);
            need(point&&!finished&&datePixelsStale==null&&original==view&&changed.source==source
                    &&changed.fresh.run==grant.run&&overall==grant.dateReadBudget.original()
                    &&SystemClock.elapsedRealtime()<overall
                    &&attempt.matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"),
                    "EXACT_UNCLAIMED_DATE_PIXEL_REJECTION");
            changed.prepared.discardUnsentCapture(changed,attempt);
            datePixelsStale=new UnclaimedDatePixelsChanged(this,attempt,overall,changed);finished=true;
            return datePixelsStale;
        }
        long openingPreparationDeadline(long proposed)throws Exception {
            need(!point,"OPENING_DEADLINE_DOMAIN");requireObservation(view,action,grant.modelRun);
            return grant.openingPreparationDeadline(view,proposed);
        }
        UnclaimedOpeningFrameChanged changedBeforeClaim(GeneralAppObservation original,ActionDecision selected,
                String modelRun,GeneralAppObservation rejected,long began,long deadline)throws Exception {
            requireObservation(original,selected,modelRun);grant.requireUnclaimedOpening(this);
            grant.requireObservation(rejected);
            long now=SystemClock.elapsedRealtime();
            need(!point&&!finished&&preclaimStale==null&&original==view&&rejected!=view
                    &&!rejected.id.equals(view.id)&&began>=view.completed&&rejected.started>=began
                    &&rejected.completed<=now&&now<deadline&&deadline<=grant.deadline
                    &&!view.graph.window.same(rejected.graph.window),
                    "EXACT_PRECLAIM_FRAME_REJECTION");
            preclaimStale=new UnclaimedOpeningFrameChanged(this,rejected,began,deadline,now);
            finished=true;return preclaimStale;
        }
        /** Re-observation never replaces the original window or any node in
         * the complete form. Only the rejected whole-window-set snapshot may
         * differ; the new Child still performs the original fresh/final AX gates. */
        void requireReplannedOpen(GeneralAppObservation current)throws Exception {
            grant.requireUnclaimedOpening(this);grant.requireObservation(current);
            need(!point&&finished&&preclaimStale!=null&&view.graph.window.id==current.graph.window.id,
                    "REPLAN_ORIGINAL_WINDOW_REQUIRED");
            GeneralAppCalendarOpenForm next=GeneralAppCalendarOpenForm.inspect(current.graph.json(),current.graph.window.id,node);
            originalOpenForm.requireSame(next);
            requireLiteralDate(current.graph,current.graph.nodes.get(node),next.form);
        }
        /** Exact control for date setting already requested in the complete OWNER.
         * Only the original correct-route form and its same literal date field
         * receive this interpretation; the model offered-node set is unchanged. */
        void requireOpenTarget(GeneralAppObservation actual,GeneralAppObservation.Node target)throws Exception {
            openTargetForm(actual,target);
        }
        private GeneralAppCalendarOpenForm openTargetForm(GeneralAppObservation actual,
                GeneralAppObservation.Node target)throws Exception {
            need(!point&&actual!=null&&target!=null&&target==actual.graph.nodes.get(target.id),"ACTUAL_DATE_NODE_REQUIRED");
            grant.requireObservation(actual);
            GeneralAppCalendarOpenForm.requireObservationPair(view.evidence,actual.evidence);
            need(view.graph.window.same(actual.graph.window)
                    &&view.after.taskTokenId.equals(actual.after.taskTokenId)&&view.after.parentTaskId==actual.after.parentTaskId,
                    "OPEN_DATE_WINDOW_OR_TASK_CHANGED");
            final GeneralAppCalendarOpenForm current;
            if(actual==view){
                need(target==view.graph.nodes.get(node),"ORIGINAL_DATE_NODE_REQUIRED");
                current=GeneralAppCalendarOpenForm.inspect(actual.graph.json(),actual.graph.window.id,node);
                originalOpenForm.requireSame(current);
            }else{
                GeneralAppObservation.CalendarOpenRoles roles=GeneralAppObservation.requireCalendarOpenContinuity(
                        view.graph,actual.graph,originalOpenForm.rootId,node);
                roles.requireFor(view.graph,actual.graph,target);
                current=GeneralAppCalendarOpenForm.inspect(actual.graph.json(),actual.graph.window.id,roles.date.id);
                roles.requireProjection(current);
                originalOpenForm.requireSameAfterLiveContinuity(current);
            }
            requireLiteralDate(actual.graph,target,current.form);return current;
        }
        private void requireLiteralDate(GeneralAppObservation.Graph graph,GeneralAppObservation.Node target,CtripFlightFields.Form form)throws Exception{
            need(target!=null&&target==graph.nodes.get(form.date.id)&&target.path.equals(form.date.path)
                    &&grant.initialForm.sameValues(form)&&literalDateControl(target.json(),form.date.text)
                    &&label.equals(ObservedTargetLabels.project(target.semantic(graph.nodes))),"SAME_COMPLETE_FORM_DATE_ROLE");
        }
        JSONObject openPreparation(GeneralAppObservation fresh,GeneralAppObservation.Node selected)throws Exception{
            GeneralAppCalendarOpenForm current=openTargetForm(fresh,selected);grant.requireChild(this,false);
            return new JSONObject().put("schema","hepta.general-calendar-open-binding.v1").put("grant_id",grant.id)
                    .put("source_observation_id",view.id).put("fresh_observation_id",fresh.id)
                    .put("source_graph_sha256",view.graph.sha256).put("fresh_graph_sha256",fresh.graph.sha256)
                    .put("complete_form",current.liveContinuityEvidence(fresh.graph.json(),fresh.graph.window.id))
                    .put("source_and_fresh_complete_form_equal",true).put("live_form_identity_and_subtree_verified",true)
                    .put("complete_form_comparison","same_live_AX_subtree_and_relative_form_state")
                    .put("ordinary_deny_preserved",true).put("atomic_compare_and_dispatch",false)
                    .put("serialized_record_grants_authority",false);
        }
        JSONObject requireFinalOpen(GeneralAppObservation prepared,GeneralAppObservation.Graph current,
                GeneralAppObservation.Node preparedTarget,GeneralAppObservation.Node target)throws Exception{
            grant.requireChild(this,false);GeneralAppCalendarOpenForm preparedForm=openTargetForm(prepared,preparedTarget);
            GeneralAppObservation.CalendarOpenRoles roles=GeneralAppObservation.requireCalendarOpenContinuity(
                    prepared.graph,current,preparedForm.rootId,preparedForm.dateId);
            roles.requireFor(prepared.graph,current,target);
            GeneralAppCalendarOpenForm finalForm=GeneralAppCalendarOpenForm.inspect(current.json(),current.window.id,roles.date.id);
            roles.requireProjection(finalForm);
            originalOpenForm.requireSameAfterLiveContinuity(finalForm);requireLiteralDate(current,target,finalForm.form);
            return finalForm.liveContinuityEvidence(current.json(),current.window.id);
        }
        GeneralAppActionPolicy.Verdict openPolicy(GeneralAppObservation actual,GeneralAppObservation.Node target,
                GeneralAppActionPolicy.Verdict ordinary)throws Exception {
            requireOpenTarget(actual,target);
            return ordinary==GeneralAppActionPolicy.Verdict.DENY?ordinary:GeneralAppActionPolicy.Verdict.ALLOW;
        }
        GeneralAppActionPolicy.Verdict pointAxPolicy(GeneralAppObservation.Node target,
                GeneralAppActionPolicy.Verdict ordinary)throws Exception {
            need(point&&target==view.graph.nodes.get(target.id),"ACTUAL_CALENDAR_AX_RESTRICTION");
            if(ordinary==GeneralAppActionPolicy.Verdict.DENY)return ordinary;
            JSONObject row=reading.evidence().getJSONArray("actual_week_rows").getJSONObject(reading.slot/7);
            // Every other ancestor/control retains the original verdict. Only
            // this exact empty leaf row has separately established day semantics.
            return plainWeekRow(target.json(),row)?GeneralAppActionPolicy.Verdict.ALLOW:ordinary;
        }
        public Map<String,Object> evidence(){
            try {
                JSONObject record=new JSONObject().put("schema","hepta.general-calendar-child.v1").put("grant",grant.evidence())
                        .put("kind",point?"select_observed_date":"open_observed_calendar")
                        .put("source_observation_id",view.id).put("source_graph_sha256",view.graph.sha256)
                        .put("source_window_set_sha256",view.graph.window.set.sha256).put("requested_date",grant.date.toString())
                        .put("ordinal",grant.firstStep+(point?1:0)).put("local_step",point?2:1).put("actor_kind","local_calendar_tool").put("model_issued",false)
                        .put("local_role",point?"strict_ocr_date_in_same_plain_week_row":"literal_date_in_same_complete_form")
                        .put("model_coordinates_used",false).put("input_authority_from_serialized_record",false);
                if(point)record.put("reading",reading.evidence()).put("reading_sha256",reading.sha256)
                        .put("image_sha256",source.frame.imageSha256).put("pixels_sha256",source.pixelsSha256).put("ocr_boxes_sha256",boxesSha);
                Map<String,Object> result=new LinkedHashMap<>();
                for(Iterator<String> it=record.keys();it.hasNext();){String key=it.next();result.put(key,record.get(key));}
                return Collections.unmodifiableMap(result);
            }catch(Exception error){throw new IllegalStateException("GENERAL_CALENDAR_CHILD_EVIDENCE",error);}
        }
    }
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        need(action!=null&&action.toolChildOrigin instanceof Child,"CLOSED_CHILD_REQUIRED");
        ((Child)action.toolChildOrigin).requireObservation(source,action,modelRun);
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception {
        requireDispatch(source,action,modelRun);Child child=(Child)action.toolChildOrigin;
        child.grant.auditAttempt(child,child.point,receipt);
        receipt.put("actor_kind","tool_workflow").put("model_issued",false).put("parent_model_run_id",modelRun)
                .put("tool_workflow",new JSONObject(child.evidence())).put("model_receipt_sha256",child.grant.modelReceiptSha)
                .put("model_observed_image",false);
    }
    /** Data-only readiness; begin() still requires the original live objects.
     * Other pages remain with normal model navigation and ordinary policy. */
    static boolean ready(GeneralAppSession.Run run,GeneralAppObservation current)throws Exception {
        if(!supports(run)||run.calendarReadGrant!=null||run.searchOrigin==null
                ||run.round!=null||current==null||current.run!=run)return false;
        run.requireCurrent();current.requireCalendarSource();run.searchOrigin.requireCurrent();
        JSONObject fields=run.searchOrigin.fields();
        if(!"search_flights".equals(fields.getString("tool")))return false;
        CtripFlightFields.Page page=CtripFlightFields.inspect(current.evidence.getJSONArray("nodes"),current.graph.window.id);
        if(!CtripFlightFields.FORM.equals(page.phase)||!matchingForm(page.form,fields))return false;
        // Establish this task's calendar grant and fresh date proof once, even
        // if an earlier displayed date happens to equal the owner literal.
        return run.runtime.configuration().hcsnConfiguration()||!(current.flightResult.optBoolean("full_form_date_proven")
                &&fields.getString("departure_date").equals(current.flightResult.optString("proved_form_date")));
    }
    static boolean matchingForm(CtripFlightFields.Form form,JSONObject fields)throws Exception {
        return form!=null&&"search_flights".equals(fields.getString("tool"))
                &&fields.getString("from").equals(form.from.text)&&fields.getString("to").equals(form.to.text)
                &&"one_way".equals(fields.getString("trip"))&&"economy".equals(fields.getString("cabin"))
                &&fields.getInt("adults")==1&&"1成人".equals(form.adults.text)
                &&"0儿童".equals(form.children.text)&&"0婴儿".equals(form.infants.text)
                &&form.trip.selected&&form.economy.selected;
    }
    static boolean supports(GeneralAppSession.Run run){
        if(run==null||run.resource==null||run.runtime==null||run.inference==null)return false;
        org.trillionnium.hepta.background.ProfileInstallation target=run.resource.target();LocalRuntimeConfig config=run.runtime.configuration();
        return supportsInstallation(target)
                // Eligibility is separate from the closed live callback origin required by ready/begin.
                &&(config.litert021TextToolsConfiguration()||GeneralAppNativeSearchProposal.configured(config)||config.hcsnConfiguration())
                &&!run.inference.acceptsObservedImage()
                &&GeneralAppFlightResult.Spec.parse(run.intent.owner).supported();
    }
    /** Installation-only part of supports(); catalogue semantics grants no input. */
    static boolean supportsInstallation(org.trillionnium.hepta.background.ProfileInstallation target){
        return target!=null&&CtripFlightFields.PACKAGE.equals(target.packageName)&&target.profile.userId==10
                &&target.versionCode==CTRIP_VERSION&&CTRIP_APK.equals(target.apkHashes.get("base"));
    }
    /** Pure narrow role predicates. These do not own a grant; production calls
     * them only after the closed Child proves the complete authorized form or
     * full original calendar/geometry/OCR source. They are not a deny-word filter. */
    static boolean literalDateControl(JSONObject node,String expected)throws Exception {
        return node!=null&&expected!=null&&expected.matches("[0-9]{1,2}月[0-9]{1,2}日(?:今天|明天|后天|周[一二三四五六日天])")
                &&(CtripFlightFields.PREFIX+"tv_depart_date").equals(node.getString("resource"))
                &&"android.widget.TextView".equals(node.getString("class"))&&expected.equals(node.getString("text"))
                &&node.getString("description").isEmpty()&&node.getString("hint").isEmpty()
                &&node.getBoolean("visible")&&node.getBoolean("enabled")&&node.getBoolean("clickable")
                &&!node.getBoolean("editable")&&!node.getBoolean("password")&&!node.getBoolean("scrollable")
                &&!node.getBoolean("checkable")&&!node.getBoolean("checked")&&node.getInt("children")==0
                &&hasAction(node.getJSONArray("actions"),16);
    }
    static boolean plainWeekRow(JSONObject node,JSONObject actualRow)throws Exception {
        if(node==null||actualRow==null||!node.getString("id").equals(actualRow.getString("node_id"))
                ||!node.getString("path").equals(actualRow.getString("node_path"))
                ||!"android.view.View".equals(node.getString("class"))||!node.getString("resource").isEmpty()
                ||!node.getString("text").isEmpty()||!node.getString("description").isEmpty()||!node.getString("hint").isEmpty()
                ||!node.getBoolean("visible")||!node.getBoolean("enabled")||node.getBoolean("editable")||node.getBoolean("password")
                ||node.getBoolean("scrollable")||node.getBoolean("checkable")||node.getBoolean("checked")||node.getBoolean("selected")
                ||node.getInt("children")!=0)return false;
        JSONArray a=node.getJSONArray("bounds"),b=actualRow.getJSONArray("bounds");
        if(a.length()!=4||b.length()!=4)return false;for(int i=0;i<4;i++)if(a.getInt(i)!=b.getInt(i))return false;
        return true;
    }
    private static boolean hasAction(JSONArray actions,int id)throws Exception {
        for(int i=0;i<actions.length();i++)if(actions.getInt(i)==id)return true;return false;
    }
    private static JSONArray boxes(GeneralAppVisualSemantics semantics)throws Exception {
        JSONArray out=new JSONArray();for(GeneralAppVisualSemantics.Box box:semantics.boxes)out.put(box.json());return out;
    }
    private static String hash(String text){return GeneralAppContract.sha(text.getBytes(StandardCharsets.UTF_8));}
    private static void need(boolean value,String why){if(!value)throw new IllegalStateException("GENERAL_CALENDAR_TOOL_"+why);}
}
