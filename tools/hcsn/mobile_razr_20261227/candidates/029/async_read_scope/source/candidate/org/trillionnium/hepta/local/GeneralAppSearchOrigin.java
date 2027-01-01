package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import org.json.JSONObject;

/** Closed provenance of one real search callback. Saved evidence cannot build
 * this object. The original Run retains it and permits one calendar claim. */
final class GeneralAppSearchOrigin {
    final GeneralAppSession.Run run;
    final LocalInference.CurrentTask originalTask;
    final GeneralAppSearchProposal.Spec spec;
    final String rawText,modelRunId,modelReceiptSha256,rawTextSha256,provider;
    private final LiteRtInferenceAdapter.SearchRequest liteRequest;
    private final LiteRtInferenceAdapter.SearchProposal liteProposal;
    private final GeneralAppNativeSearchProposal.Request nativeRequest;
    private final GeneralAppNativeSearchProposal.Proposal nativeProposal;
    private final GeneralAppHcsnSearchProposal.Request hcsnRequest;
    private final GeneralAppHcsnSearchProposal.Proposal hcsnProposal;
    private boolean calendarClaimed,flightQueryClaimed,arrivalCityClaimed;

    private GeneralAppSearchOrigin(GeneralAppSession.Run run,LiteRtInferenceAdapter.SearchRequest request,
            LiteRtInferenceAdapter.SearchProposal proposal)throws Exception {
        need(run!=null&&request!=null&&proposal!=null,"ORIGINAL_LITERT_CALLBACK_REQUIRED");
        this.run=run;liteRequest=request;liteProposal=proposal;nativeRequest=null;nativeProposal=null;hcsnRequest=null;hcsnProposal=null;
        originalTask=request.originalTask;spec=request.spec;rawText=proposal.rawText;
        modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        rawTextSha256=hash(rawText);provider="original_litert_search_callback";
        requireSource();
    }
    private GeneralAppSearchOrigin(GeneralAppSession.Run run,GeneralAppNativeSearchProposal.Request request,
            GeneralAppNativeSearchProposal.Proposal proposal)throws Exception {
        need(run!=null&&request!=null&&proposal!=null,"ORIGINAL_NATIVE_CALLBACK_REQUIRED");
        this.run=run;liteRequest=null;liteProposal=null;nativeRequest=request;nativeProposal=proposal;hcsnRequest=null;hcsnProposal=null;
        originalTask=request.originalTask;spec=request.spec;rawText=proposal.rawText;
        modelRunId=proposal.modelRunId;modelReceiptSha256=proposal.modelReceiptSha256;
        rawTextSha256=hash(rawText);provider=proposal.callbackProvider();
        requireSource();
    }
    private GeneralAppSearchOrigin(GeneralAppSession.Run run,GeneralAppHcsnSearchProposal.Request request,
            GeneralAppHcsnSearchProposal.Proposal proposal)throws Exception{
        need(run!=null&&request!=null&&proposal!=null,"ORIGINAL_HCSN_NUMERIC_PROPOSAL_REQUIRED");
        this.run=run;liteRequest=null;liteProposal=null;nativeRequest=null;nativeProposal=null;hcsnRequest=request;hcsnProposal=proposal;
        originalTask=request.originalTask;spec=request.spec;rawText=proposal.rawText;modelRunId=proposal.modelRunId;
        modelReceiptSha256=proposal.modelReceiptSha256;rawTextSha256=hash(rawText);provider="hcsn_gles31_numeric_policy";
        requireSource();
    }
    static GeneralAppSearchOrigin publishHcsn(GeneralAppSession.Run run,
            GeneralAppHcsnSearchProposal.Request request,GeneralAppHcsnSearchProposal.Proposal proposal)throws Exception{
        return publish(run,new GeneralAppSearchOrigin(run,request,proposal));
    }
    static GeneralAppSearchOrigin publishLiteRt(GeneralAppSession.Run run,
            LiteRtInferenceAdapter.SearchRequest request,LiteRtInferenceAdapter.SearchProposal proposal)throws Exception {
        return publish(run,new GeneralAppSearchOrigin(run,request,proposal));
    }
    static GeneralAppSearchOrigin publishNative(GeneralAppSession.Run run,
            GeneralAppNativeSearchProposal.Request request,GeneralAppNativeSearchProposal.Proposal proposal)throws Exception {
        return publish(run,new GeneralAppSearchOrigin(run,request,proposal));
    }
    private static GeneralAppSearchOrigin publish(GeneralAppSession.Run run,GeneralAppSearchOrigin value)throws Exception {
        synchronized(run){
            need(run.searchOrigin==null&&run.calendarReadGrant==null&&run.round==null
                    &&run.modelRounds==1&&run.actions==0,"ONE_INITIAL_SEARCH_CALLBACK");
            value.requireOwnerThread();value.requireSource();run.searchOrigin=value;value.requireCurrent();return value;
        }
    }
    private void requireSource()throws Exception {
        need(originalTask!=null&&spec!=null&&"search_flights".equals(spec.tool)
                &&CtripFlightFields.PACKAGE.equals(spec.packageName)&&run.intent.owner.equals(spec.owner)
                &&run.intent.ownerSha256.equals(spec.ownerSha)&&spec.ownerSha.equals(originalTask.ownerSha256)
                &&run.task.equals(originalTask.taskId)&&run.resource!=null
                &&run.resource.generation.equals(originalTask.backgroundGeneration)
                &&run.resource.target().packageName.equals(originalTask.packageName)
                &&run.resource.display==originalTask.displayId&&run.workDeadline()==originalTask.taskDeadlineElapsedMillis
                &&modelRunId!=null&&modelRunId.matches("[0-9a-f]{32}")
                &&modelReceiptSha256!=null&&modelReceiptSha256.matches("[0-9a-f]{64}")
                &&rawTextSha256.equals(hash(rawText)),"ORIGINAL_SEARCH_SCOPE");
        run.requireCurrent();originalTask.requireCurrent();
        if(hcsnRequest!=null){
            need(run.hcsnSearchRequest==hcsnRequest&&run.hcsnSearchProposal==hcsnProposal
                    &&hcsnRequest.run==run&&hcsnRequest.originalTask==originalTask&&run.originalBoundModelTask==originalTask
                    &&hcsnRequest.spec==spec&&hcsnProposal.spec==spec&&run.searchRequest==null&&run.searchProposal==null
                    &&run.nativeSearchRequest==null&&run.nativeSearchProposal==null
                    &&modelRunId.equals(hcsnProposal.modelRunId)&&rawText.equals(hcsnProposal.rawText)
                    &&modelReceiptSha256.equals(hcsnProposal.modelReceiptSha256),"HCSN_REQUEST_OR_NUMERIC_PROPOSAL_CHANGED");
            hcsnProposal.requireReadCurrent(originalTask,hcsnRequest);
        }else if(liteRequest!=null){
            need(nativeRequest==null&&run.nativeSearchRequest==null&&run.nativeSearchProposal==null
                    &&run.originalBoundModelTask==originalTask&&run.searchRequest==liteRequest
                    &&run.searchProposal==liteProposal&&liteRequest.spec==spec&&liteProposal.spec==spec
                    &&liteRequest.modelRunId.equals(modelRunId)&&liteProposal.modelRunId.equals(modelRunId)
                    &&rawText.equals(liteProposal.rawText)&&modelReceiptSha256.equals(liteProposal.modelReceiptSha256),
                    "LITERT_REQUEST_OR_PACKET_CHANGED");
            liteProposal.requireCurrent(originalTask,liteRequest);
        }else{
            need(nativeRequest!=null&&run.nativeSearchRequest==nativeRequest&&run.nativeSearchProposal==nativeProposal
                    &&nativeRequest.originalTask==originalTask&&nativeRequest.spec==spec&&nativeProposal.spec==spec
                    &&run.searchRequest==null&&run.searchProposal==null&&run.originalBoundModelTask==null
                    &&modelRunId.equals(nativeProposal.modelRunId)&&rawText.equals(nativeProposal.rawText)
                    &&modelReceiptSha256.equals(nativeProposal.modelReceiptSha256)
                    &&provider.equals(nativeProposal.callbackProvider()),"NATIVE_REQUEST_OR_PACKET_CHANGED");
            nativeProposal.requireCurrent(originalTask,nativeRequest);
        }
        spec.parseProposal(rawText);
    }
    void requireCurrent()throws Exception {
        need(run.searchOrigin==this,"ORIGINAL_RETAINED_ORIGIN_REQUIRED");requireSource();
    }
    private void requireOwnerThread()throws Exception {
        if(hcsnRequest!=null)hcsnRequest.requireScope();
    }
    synchronized void claimCalendar()throws Exception {
        requireOwnerThread();requireCurrent();need(!calendarClaimed,"CALENDAR_ORIGIN_ALREADY_CONSUMED");calendarClaimed=true;
    }
    synchronized boolean arrivalCityClaimed(){return arrivalCityClaimed;}
    synchronized void claimArrivalCity()throws Exception {
        requireOwnerThread();requireCurrent();need(!arrivalCityClaimed&&!calendarClaimed&&!flightQueryClaimed,"ONE_ARRIVAL_BEFORE_CALENDAR");
        arrivalCityClaimed=true;
    }
    synchronized boolean flightQueryClaimed(){return flightQueryClaimed;}
    synchronized void claimFlightQuery()throws Exception {
        requireOwnerThread();requireCurrent();need(calendarClaimed&&!flightQueryClaimed,"ONE_QUERY_AFTER_ORIGINAL_CALENDAR");
        flightQueryClaimed=true;
    }
    JSONObject fields()throws Exception {requireCurrent();return spec.parseProposal(rawText);}
    void requireLiteRt(LiteRtInferenceAdapter.SearchRequest request,LiteRtInferenceAdapter.SearchProposal proposal)throws Exception {
        requireCurrent();need(liteRequest==request&&liteProposal==proposal&&nativeRequest==null,"WRONG_LITERT_ORIGIN");
    }
    JSONObject evidence()throws Exception {
        return new JSONObject().put("schema","hepta.general-search-origin-evidence.v1").put("provider",provider)
                .put("task_id",originalTask.taskId).put("owner_sha256",originalTask.ownerSha256)
                .put("model_run_id",modelRunId).put("model_receipt_sha256",modelReceiptSha256)
                .put("raw_text_sha256",rawTextSha256).put("calendar_claimed",calendarClaimed)
                .put("serialized_record_grants_authority",false).put("model_observed_image",false)
                .put("model_observed_features",hcsnRequest!=null).put("language_model_generated_parameters",hcsnRequest==null);
    }
    private static String hash(String s){return s==null?"":MobiMindContract.sha(s.getBytes(StandardCharsets.UTF_8));}
    private static void need(boolean yes,String why){if(!yes)throw new IllegalStateException("SEARCH_ORIGIN_"+why);}
}
