package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.background.ExplicitReadTaskIntent;
import org.trillionnium.hepta.background.ProfileInstallation;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.policy.HcsnIntent;

/** Finite JD semantics and actual HCSN candidate scoring. Existing exact005
 * dispatch retains every input fence. No legacy model or fake child identity. */
final class GeneralAppHcsnJdQuery {
    static final String PACKAGE="com.jingdong.app.mall";
    static final String CHECKPOINT=GeneralAppHcsnNoteProposal.CHECKPOINT;
    private static final long AGE_MS=1500;
    private static final float SCORE=.5f,MARGIN=.1f;
    private GeneralAppHcsnJdQuery(){}
    private enum Kind { OBSERVE(20),OPEN_SEARCH(21),TYPE_QUERY(22),SEARCH(21);
        final int head;Kind(int h){head=h;} }
    private static final class Choice {
        final Kind kind;final GeneralAppObservation.Node node;
        Choice(Kind k,GeneralAppObservation.Node n){kind=k;node=n;}
    }
    private static final class Selected {
        final Choice choice;final GeneralAppObservation source;final float[] next;
        final String modelRunId,receiptSha;final JSONObject numeric;
        final ActionDecision action;final long deadline;
        Selected(Choice c,GeneralAppObservation v,HcsnStep s,String id,String sha,JSONObject e,ActionDecision a,long d){
            choice=c;source=v;next=s.state.clone();modelRunId=id;receiptSha=sha;numeric=e;action=a;deadline=d;}
    }
    static boolean supports(GeneralAppSession.Run run){
        if(run==null||run.resource==null||!run.runtime.configuration().hcsnConfiguration())return false;
        HcsnIntent p=HcsnIntent.parse(run.intent.owner);ProfileInstallation t=run.resource.target();
        GeneralAppJdReadOnlyRequest.Search original=GeneralAppJdReadOnlyRequest.parseSearch(run.intent.owner,t.packageName);
        return p.kind==HcsnIntent.Kind.PRODUCT&&"query_results_only".equals(p.fields.get("scope"))
                &&PACKAGE.equals(p.packageName)&&PACKAGE.equals(t.packageName)&&original!=null
                &&original.query.equals(p.fields.get("query"))&&original.ownerSha256.equals(run.intent.ownerSha256)
                &&t.profile.userId==10&&t.versionCode==GeneralAppJdHomeProjection.VERSION
                &&GeneralAppJdHomeProjection.APK.equals(t.apkHashes.get("base"))
                &&t.signerSha256.size()==1&&t.signerSha256.contains(GeneralAppJdHomeProjection.SIGNER);
    }
    static final class Request {
        final GeneralAppSession.Run run;final GeneralAppResource resource;
        final LocalModelEngine.RuntimeGeneration runtime;final HcsnLocalInferenceAdapter adapter;
        final LocalRuntimeConfig config;final LocalInference.CurrentTask originalTask;
        final GeneralAppJdReadOnlyRequest.Search owner;
        final String ownerText,targetSha,authorizationSha,runtimeSha;final long began;
        private final Thread thread=Thread.currentThread();private final JSONArray events=new JSONArray();
        private float[] state=HcsnModel.initialState();private volatile boolean cancelled;
        private Selected pending;private JSONObject returned,querySource,queryReturn,submitSource,submitReturn,result;
        private boolean dispatchInFlight,executed,terminalWritten,gpuReady;private int forwards,decisions,verifiedInputs;
        private long returnedAt;
        private Request(GeneralAppSession.Run r,GeneralAppObservation view)throws Exception{
            need(supports(r)&&view!=null&&view.run==r&&r.inference instanceof HcsnLocalInferenceAdapter
                    &&r.hcsnJdRequest==null&&r.hcsnNoteRequest==null&&r.hcsnSearchRequest==null
                    &&r.originalBoundModelTask==null&&r.round==null&&r.actions==0&&r.modelRounds==0
                    &&r.searchOrigin==null&&r.searchRequest==null&&r.searchProposal==null
                    &&r.nativeSearchRequest==null&&r.nativeSearchProposal==null&&r.readTask.matched(),"EMPTY_ORIGINAL_JD_SCOPE");
            r.requireCurrent();run=r;resource=r.resource;runtime=r.runtime;config=runtime.configuration();
            adapter=(HcsnLocalInferenceAdapter)r.inference;ownerText=r.intent.owner;
            owner=GeneralAppJdReadOnlyRequest.parseSearch(ownerText,resource.target().packageName);
            targetSha=resource.target().sha256;authorizationSha=r.authorization.sha256;runtimeSha=runtime.source.sha();
            began=SystemClock.elapsedRealtime();
            originalTask=new LocalInference.CurrentTask(r.task,r.intent.ownerSha256,resource.generation,PACKAGE,
                    resource.display,r.workDeadline(),ownerText.getBytes(StandardCharsets.UTF_8),this::requireScope);
        }
        void requireScope()throws Exception{
            need(!cancelled&&Thread.currentThread()==thread&&run.hcsnJdRequest==this&&run.hcsnNoteRequest==null
                    &&run.hcsnSearchRequest==null&&run.originalBoundModelTask==originalTask&&run.runtime==runtime
                    &&run.resource==resource&&run.inference==adapter&&adapter.configuration()==config
                    &&resource.owner==run&&resource.selected==run.selected&&resource.display>1
                    &&resource.display==originalTask.displayId&&resource.generation.equals(originalTask.backgroundGeneration)
                    &&targetSha.equals(resource.target().sha256)&&authorizationSha.equals(run.authorization.sha256)
                    &&runtimeSha.equals(runtime.source.sha())&&run.task.equals(originalTask.taskId)
                    &&ownerText.equals(run.intent.owner)&&owner.ownerSha256.equals(run.intent.ownerSha256)
                    &&supports(run)&&(!gpuReady||CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==1)
                    &&run.workDeadline()==originalTask.taskDeadlineElapsedMillis
                    &&SystemClock.elapsedRealtime()<originalTask.taskDeadlineElapsedMillis,"SCOPE_RETIRED_OR_CHANGED");
            run.requireCurrent();run.gate.ready();resource.requireReadActive();
        }
        void cancel(){cancelled=true;}
        JSONObject execute(GeneralAppObservation initial)throws Exception{
            requireScope();need(!executed,"ONE_WORKFLOW");executed=true;requireObservation(initial);
            run.hcsnOpen(originalTask,Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+20000));
            need(CHECKPOINT.equals(adapter.modelSha256())&&adapter.editEpoch()==1,"EDITED_GPU_IDENTITY");gpuReady=true;
            GeneralAppObservation current=initial;
            try{
                List<Choice> edit=queries(current);
                if(edit.isEmpty()){
                    need(current.jdHomeProjection!=null&&current.jdHomeProjection.search!=null
                            &&current.jdHomeProjection.search.contractSha256.equals(owner.contractSha256)
                            &&!current.jdHomeProjection.diagnostic,"ORIGINAL_HOME_SEARCH_ROLE_REQUIRED");
                    List<Choice> open=new ArrayList<>();open.add(choice(current,Kind.OPEN_SEARCH,current.jdHomeProjection.textId));
                    dispatch(choose(current,Kind.OPEN_SEARCH,open));
                    current=awaitEffect(initial,current,Kind.OPEN_SEARCH);commit(current);
                }
                edit=queries(current);need(!edit.isEmpty(),"QUERY_EDITOR_REQUIRED");
                Selected type=choose(current,Kind.TYPE_QUERY,edit);querySource=new JSONObject(current.evidence.toString());
                dispatch(type);queryReturn=new JSONObject(returned.toString());
                current=awaitEffect(initial,current,Kind.TYPE_QUERY);commit(current);
                JSONObject progress=current.readResult.getJSONObject("jd_query_progress");
                need(Boolean.TRUE.equals(progress.opt("literal_query_readback_verified"))
                        &&Boolean.TRUE.equals(progress.opt("query_chain_current")),"REAL_LITERAL_READBACK_BEFORE_SEARCH");
                List<Choice> submits=searchButtons(current);need(!submits.isEmpty(),"CURRENT_ORDINARY_SEARCH_BUTTON_REQUIRED");
                Selected search=choose(current,Kind.SEARCH,submits);submitSource=new JSONObject(current.evidence.toString());
                dispatch(search);submitReturn=new JSONObject(returned.toString());
                current=awaitEffect(initial,current,Kind.SEARCH);
                // Retain the pending branch: a returned query is not a verified result.
                result=GeneralAppHcsnJdResult.collect(run,current,querySource,queryReturn,submitSource,submitReturn);
                events.put(new JSONObject().put("kind","accepted_search_and_fresh_read_result_unverified")
                        .put("observation_id",current.id).put("graph_sha256",current.graph.sha256)
                        .put("numeric_state_committed",false).put("result_candidate",result));
                return evidence(null);
            }finally{if(current!=initial)current.close();}
        }
        private GeneralAppObservation awaitEffect(GeneralAppObservation initial,GeneralAppObservation old,Kind effect)throws Exception{
            need(pending!=null&&returned!=null,"ACCEPTED_INPUT_REQUIRED");
            long limit=Math.min(originalTask.taskDeadlineElapsedMillis,SystemClock.elapsedRealtime()+8000);
            for(int i=0;i<8&&SystemClock.elapsedRealtime()<limit;i++){
                requireScope();GeneralAppObservation next=GeneralAppObservation.capture(run);boolean keep=false;
                try{
                    requireObservation(next);need(next.started>=returnedAt&&!next.id.equals(pending.source.id),"FRESH_EFFECT_OBSERVATION");
                    JSONObject progress=next.readResult.optJSONObject("jd_query_progress");boolean verified;
                    if(effect==Kind.OPEN_SEARCH)verified=!queries(next).isEmpty()&&next.jdHomeProjection==null;
                    else if(effect==Kind.TYPE_QUERY)verified=progress!=null
                            &&Boolean.TRUE.equals(progress.opt("literal_query_edit_accepted"))
                            &&Boolean.TRUE.equals(progress.opt("literal_query_readback_verified"))
                            &&Boolean.TRUE.equals(progress.opt("query_chain_current"))
                            &&returned.getString("attempt_id").equals(progress.optString("query_attempt_id"));
                    else verified=progress!=null&&Boolean.TRUE.equals(progress.opt("submit_accepted_and_bound"))
                            &&Boolean.TRUE.equals(progress.opt("fresh_current_read_after_submit"));
                    events.put(new JSONObject().put("kind","fresh_effect_read").put("observation_id",next.id)
                            .put("graph_sha256",next.graph.sha256).put("expected_effect",effect.name())
                            .put("effect_readback_condition",verified).put("business_result_verified",false)
                            .put("numeric_state_committed",false));
                    if(verified){keep=true;if(old!=initial)old.close();return next;}
                }finally{if(!keep)next.close();}
                requireScope();long remaining=limit-SystemClock.elapsedRealtime();if(remaining>0)Thread.sleep(Math.min(200,remaining));
            }
            throw new IllegalStateException("HCSN_JD_FRESH_EFFECT_NOT_VERIFIED_NO_REPLAY");
        }
        private void commit(GeneralAppObservation view)throws Exception{
            requireObservation(view);need(pending!=null&&returned!=null&&view.started>=returnedAt
                    &&pending.choice.kind!=Kind.SEARCH,"REAL_FIELD_EFFECT_BEFORE_COMMIT");
            state=pending.next.clone();verifiedInputs++;
            events.put(new JSONObject().put("kind","verified_effect_numeric_commit").put("observation_id",view.id)
                    .put("accepted_receipt_sha256",hash(returned.toString())).put("role",pending.choice.kind.name())
                    .put("model_run_id",pending.modelRunId).put("state_sha256",HcsnModel.floatHash(state))
                    .put("numeric_state_committed",true));pending=null;returned=null;
        }
        private Selected choose(GeneralAppObservation view,Kind role,List<Choice> actual)throws Exception{
            requireObservation(view);need(pending==null&&returned==null&&actual!=null&&!actual.isEmpty()
                    &&actual.size()<=16&&run.modelRounds<run.intent.budget.maxRounds,"BOUNDED_NEW_DECISION");
            long now=SystemClock.elapsedRealtime(),deadline=Math.min(originalTask.taskDeadlineElapsedMillis,view.completed+AGE_MS);
            need(now>=view.completed&&now<deadline,"OBSERVATION_EXPIRED");
            String modelRun=UUID.randomUUID().toString().replace("-","");
            float[] parent=state.clone();List<Choice> options=new ArrayList<>(actual);options.add(new Choice(Kind.OBSERVE,null));
            float best=-Float.MAX_VALUE,second=-Float.MAX_VALUE;Choice winner=null;HcsnStep next=null;
            JSONObject winnerEvent=null;JSONArray candidates=new JSONArray();
            for(Choice c:options){
                requireObservation(view);need(c.kind==role||c.kind==Kind.OBSERVE,"ONE_CURRENT_TYPED_ROLE");
                need(SystemClock.elapsedRealtime()<deadline,"LATE_CANDIDATE");float[] x=features(view,c,role,actual.size(),now);
                HcsnStep value=run.hcsnForward(originalTask,x.clone(),parent.clone(),deadline);forwards++;
                HcsnModel.validateState(value.state);need(value.heads!=null&&value.heads.length==28,"HEAD_SHAPE");
                for(float f:value.heads)need(HcsnModel.finite(f),"NONFINITE_HEAD");
                requireObservation(view);need(SystemClock.elapsedRealtime()<deadline&&CHECKPOINT.equals(adapter.modelSha256())
                        &&adapter.editEpoch()==1,"LATE_OR_REPLACED_CHECKPOINT");
                float score=value.heads[c.kind.head]-value.heads[27];need(HcsnModel.finite(score),"NONFINITE_SCORE");
                JSONObject event=new JSONObject().put("kind","actual_hcsn_numeric_candidate").put("model_run_id",modelRun)
                        .put("task_id",run.task).put("observation_id",view.id).put("graph_sha256",view.graph.sha256)
                        .put("role",c.kind.name()).put("node_id",c.node==null?JSONObject.NULL:c.node.id)
                        .put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1).put("features",array(x))
                        .put("parent_state",array(parent)).put("next_state",array(value.state)).put("heads",array(value.heads))
                        .put("selected_head_index",c.kind.head).put("abstain_head_index",27).put("score",score)
                        .put("elapsed_nanos",value.elapsedNanos).put("original_deadline_elapsed_ms",deadline)
                        .put("same_parent_state_for_all_candidates",true).put("grants_input_authority",false);
                candidates.put(event);events.put(event);
                if(score>best){second=best;best=score;winner=c;next=value;winnerEvent=event;}
                else if(score>second)second=score;
            }
            need(winner!=null&&best>=SCORE&&best-second>=MARGIN,"ABSTAIN_LOW_SCORE_OR_ROLE_AMBIGUITY");
            need(winner.kind==role,"MODEL_SELECTED_OBSERVE_NO_INPUT");
            winnerEvent.put("selected",true).put("margin",best-second).put("minimum_score",SCORE).put("minimum_margin",MARGIN);
            JSONObject typed=new JSONObject().put("action",role==Kind.TYPE_QUERY?"type":"click")
                    .put("observation_id",view.id).put("package",PACKAGE).put("node_id",winner.node.id)
                    .put("node_label",view.labels.labels.get(winner.node.id));
            if(role==Kind.TYPE_QUERY)typed.put("text",owner.query);
            ActionDecision action=ActionDecision.parse(typed.toString(),view.grammar().schema);
            need(action.toolChildOrigin==null&&!action.visualPoint()&&action.nodeId.equals(winner.node.id),"TYPED_AX_ONLY");
            JSONObject record=new JSONObject().put("schema","hepta.hcsn-jd-typed-proposal.v1")
                    .put("task_id",run.task).put("owner_sha256",run.intent.ownerSha256).put("model_run_id",modelRun)
                    .put("runtime_generation",runtime.id).put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1)
                    .put("display_id",resource.display).put("generation",resource.generation).put("target_sha256",targetSha)
                    .put("observation_id",view.id).put("graph_sha256",view.graph.sha256).put("typed_proposal",typed)
                    .put("numeric_candidates",candidates).put("selected_numeric_candidate",winnerEvent)
                    .put("owner_literal_preserved",true).put("language_model_generated_text",false)
                    .put("numeric_model_issued_selection",true).put("grants_input_authority",false)
                    .put("external_model_used",false).put("old_llm_used",false);
            String wire=record.toString(),sha=hash(wire);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-jd-proposal-"+modelRun+".json"),wire.getBytes(StandardCharsets.UTF_8));
            pending=new Selected(winner,view,next,modelRun,sha,record,action,deadline);decisions++;run.modelRounds++;
            return pending;
        }
        private float[] features(GeneralAppObservation view,Choice c,Kind role,int count,long now)throws Exception{
            float[] x=new float[32];x[0]=1;x[3]=1;x[role==Kind.OPEN_SEARCH?4:5]=1;
            if(c.node!=null){x[8]=c.node.visible?1:0;x[9]=c.node.enabled?1:0;x[10]=c.node.editable?1:0;
                x[11]=c.node.clickable?1:0;x[12]=c.node.scrollable?1:0;}
            x[13]=view.grammar().actions.contains("back")?1:0;x[14]=x[15]=x[16]=1;
            x[17]=c.kind==Kind.TYPE_QUERY?1:0;x[18]=0;x[19]=verifiedInputs>0?1:0;x[c.kind.head]=1;
            x[24]=count>1?.5f:0;int budget=run.intent.budget.maxRounds;
            need(budget>0&&run.actions>=0&&run.actions<budget,"ORIGINAL_ACTION_BUDGET");
            x[25]=(float)(budget-run.actions)/budget;
            x[26]=(float)((double)(originalTask.taskDeadlineElapsedMillis-now)/(originalTask.taskDeadlineElapsedMillis-began));
            x[27]=c.kind==Kind.OBSERVE?0:1f/budget;x[28]=0;x[29]=1;x[30]=0;x[31]=1;
            HcsnModel.validateInput(x);return x;
        }
        private void dispatch(Selected selected)throws Exception{
            requireScope();need(pending==selected&&returned==null&&!dispatchInFlight
                    &&SystemClock.elapsedRealtime()<selected.deadline,"ONE_CURRENT_TYPED_DISPATCH");
            dispatchInFlight=true;JSONObject receipt;
            try{receipt=selected.source.dispatch(selected.action,selected.modelRunId);}
            finally{dispatchInFlight=false;}
            requireScope();requireReturned(selected,receipt);
            returned=new JSONObject(receipt.toString());returnedAt=receipt.getLong("finished_elapsed_ms");
            run.actionHistory.record(decisions,selected.source.evidence,selected.action,selected.modelRunId,receipt);
            run.readTask.accepted(selected.source.evidence,receipt,selected.action.text);
            events.put(new JSONObject().put("kind","original_dispatch_returned")
                    .put("model_run_id",selected.modelRunId).put("proposal_sha256",selected.receiptSha)
                    .put("attempt_id",receipt.getString("attempt_id")).put("receipt_sha256",hash(receipt.toString()))
                    .put("receipt",new JSONObject(receipt.toString())).put("numeric_state_committed",false));
        }
        private void requireReturned(Selected s,JSONObject receipt)throws Exception{
            need(receipt!=null&&"hepta.general-app-action-attempt.v1".equals(receipt.optString("schema"))
                    &&run.task.equals(receipt.optString("task_id"))&&owner.ownerSha256.equals(receipt.optString("owner_sha256"))
                    &&authorizationSha.equals(receipt.optString("authorization_sha256"))&&targetSha.equals(receipt.optString("target_sha256"))
                    &&resource.generation.equals(receipt.optString("generation"))&&resource.display==receipt.optInt("display_id",-1)
                    &&s.modelRunId.equals(receipt.optString("model_run_id"))&&s.receiptSha.equals(receipt.optString("model_receipt_sha256"))
                    &&s.source.id.equals(receipt.optString("observation_id"))
                    &&s.source.graph.sha256.equals(receipt.optString("source_graph_sha256"))
                    &&s.choice.node.id.equals(receipt.optString("proposed_node_id"))
                    &&s.action.action.equals(receipt.optString("action"))
                    &&Boolean.TRUE.equals(receipt.opt("accepted"))&&Boolean.TRUE.equals(receipt.opt("dispatch_attempted"))
                    &&Boolean.FALSE.equals(receipt.opt("physical_input"))&&!receipt.has("error")
                    &&"hcsn_numeric_typed_proposal".equals(receipt.optString("actor_kind"))
                    &&Boolean.TRUE.equals(receipt.opt("model_issued"))
                    &&Boolean.FALSE.equals(receipt.opt("requires_human_confirmation")),"ORIGINAL_ACCEPTED_DISPATCH_JOIN");
            need(receipt.getLong("finished_elapsed_ms")<=SystemClock.elapsedRealtime(),"RETURN_TIME");
        }
        private void requireOrigin(GeneralAppObservation source,ActionDecision action,String modelRun,boolean starting)throws Exception{
            requireScope();need(dispatchInFlight&&pending!=null&&returned==null&&pending.source==source
                    &&pending.action==action&&pending.modelRunId.equals(modelRun)&&source.run==run
                    &&action.toolChildOrigin==null&&!action.visualPoint()
                    &&(!starting||SystemClock.elapsedRealtime()<pending.deadline),"LIVE_TYPED_PROPOSAL_ORIGIN");
        }
        private void requireObservation(GeneralAppObservation view)throws Exception{
            requireScope();need(view!=null&&view.run==run&&view.graph.run==run&&!view.graph.closed
                    &&view.graph.window.display==resource.display&&Boolean.TRUE.equals(view.evidence.opt("complete"))
                    &&run.task.equals(view.evidence.optString("task_id"))&&owner.ownerSha256.equals(view.evidence.optString("owner_sha256"))
                    &&resource.generation.equals(view.evidence.optString("generation"))&&targetSha.equals(view.evidence.optString("target_sha256"))
                    &&authorizationSha.equals(view.evidence.optString("authorization_sha256"))&&PACKAGE.equals(view.evidence.optString("package"))
                    &&view.evidence.optInt("physical_input_count",-1)==0&&!view.readOnlyLogin.active,"REAL_OWNED_AX_OBSERVATION");
            GeneralAppSession.LastObservation.Snapshot latest=run.lastObservation.snapshot();
            need(latest!=null&&latest.id.equals(view.id),"NEWER_OBSERVATION_REPLACED_FRAME");view.graph.requireWindowCurrent();
        }
        private Choice choice(GeneralAppObservation view,Kind role,String id)throws Exception{
            requireObservation(view);GeneralAppObservation.Node n=(role==Kind.TYPE_QUERY?view.edits:view.clicks).get(id);
            need(n!=null&&n==view.graph.nodes.get(id)&&n.visible&&n.enabled&&!n.password&&n.window==view.graph.window.id
                    &&view.labels.labels.containsKey(id)&&n.actions.contains(role==Kind.TYPE_QUERY?2097152:16)
                    &&(role==Kind.TYPE_QUERY?n.editable:"ordinary_local_navigation".equals(view.risks.get(id))),"ACTUAL_ALLOWED_NODE");
            return new Choice(role,n);
        }
        private List<Choice> queries(GeneralAppObservation view)throws Exception{
            requireObservation(view);List<Choice> out=new ArrayList<>();
            for(GeneralAppObservation.Node n:view.edits.values())if(queryNode(n))out.add(choice(view,Kind.TYPE_QUERY,n.id));
            return out;
        }
        private List<Choice> searchButtons(GeneralAppObservation view)throws Exception{
            requireObservation(view);List<Choice> fields=queries(view);need(fields.size()==1,"UNIQUE_REAL_QUERY_EDITOR");
            GeneralAppObservation.Node field=fields.get(0).node;
            need(!field.showingHintText&&owner.query.equals(field.text),"EXACT_LITERAL_CURRENT_EDITOR");
            List<Choice> out=new ArrayList<>();
            for(GeneralAppObservation.Node n:view.clicks.values()){
                if(!searchButton(n)||!"ordinary_local_navigation".equals(view.risks.get(n.id)))continue;
                GeneralAppObservation.Node container=commonContainer(view,field,n);if(container==null)continue;
                int buttons=0;boolean onlyQuery=true;
                for(GeneralAppObservation.Node child:view.graph.nodes.values()){
                    if(!child.visible||!child.enabled||child.password||!descendant(view,child,container))continue;
                    if(searchButton(child))buttons++;
                    if((child.editable||child.clickable)&&child!=field&&child!=n
                            &&!descendant(view,child,field)&&!descendant(view,child,n))onlyQuery=false;
                }
                if(buttons==1&&onlyQuery)out.add(choice(view,Kind.SEARCH,n.id));
            }
            return out;
        }
        private boolean queryNode(GeneralAppObservation.Node n){
            return n.visible&&n.enabled&&!n.password&&n.editable&&n.actions.contains(2097152)
                    &&(ExplicitReadTaskIntent.searchLabel(n.hint)||ExplicitReadTaskIntent.searchLabel(n.description)
                    ||n.resource.toLowerCase(Locale.ROOT).matches(".*(?:search|query).*"));
        }
        private boolean searchButton(GeneralAppObservation.Node n){
            return n.visible&&n.enabled&&!n.password&&!n.editable&&n.clickable&&n.actions.contains(16)
                    &&(!n.text.isEmpty()||!n.description.isEmpty())
                    &&(n.text.isEmpty()||ExplicitReadTaskIntent.searchLabel(n.text))
                    &&(n.description.isEmpty()||ExplicitReadTaskIntent.searchLabel(n.description));
        }
        private GeneralAppObservation.Node commonContainer(GeneralAppObservation view,GeneralAppObservation.Node field,
                GeneralAppObservation.Node button){
            GeneralAppObservation.Node n=view.graph.nodes.get(field.parent);
            for(int i=0;i<512&&n!=null;i++,n=view.graph.nodes.get(n.parent))
                if(!n.parent.isEmpty()&&n.visible&&n.enabled&&!n.password&&n.window==view.graph.window.id
                        &&descendant(view,button,n))return n;
            return null;
        }
        private boolean descendant(GeneralAppObservation view,GeneralAppObservation.Node node,GeneralAppObservation.Node ancestor){
            for(int i=0;i<512&&node!=null;i++,node=view.graph.nodes.get(node.parent))if(node==ancestor)return true;
            return false;
        }
        JSONObject evidence(String error)throws Exception{
            return new JSONObject().put("schema","hepta.hcsn-jd-query-workflow.v1")
                    .put("task_id",run.task).put("owner_sha256",owner.ownerSha256).put("owner_request",new JSONObject(owner.evidence()))
                    .put("generation",resource.generation).put("display_id",resource.display).put("target_sha256",targetSha)
                    .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtimeSha)
                    .put("checkpoint_sha256",CHECKPOINT).put("edit_epoch",1)
                    .put("checkpoint_provenance","locally-authored-and-weight-edited; no upstream pretrained checkpoint")
                    .put("actual_gpu_forward_calls",forwards).put("typed_numeric_decisions",decisions)
                    .put("verified_input_effects",verifiedInputs).put("state_sha256",HcsnModel.floatHash(state))
                    .put("numeric_branch_pending",pending!=null).put("pending_branch_committed",false)
                    .put("events",events).put("result_candidate",result==null?JSONObject.NULL:result)
                    .put("status",error==null?"partial":"failed").put("goal_verified",false)
                    .put("business_success_claimed",false).put("requires_result_surface_qualification",true)
                    .put("input_permission_from_original_dispatch",true).put("main_display_input",false)
                    .put("language_model_generated_parameters",false).put("general_language_model_claimed",false)
                    .put("external_model_used",false).put("old_llm_used",false)
                    .put("error",error==null?JSONObject.NULL:error);
        }
        JSONObject writeTerminal(String error)throws Exception{
            need(!terminalWritten,"ONE_TERMINAL_RECORD");JSONObject terminal=evidence(error);
            MobiMindPrivateFiles.writeNew(new File(resource.directory,"hcsn-jd-query.json"),terminal.toString().getBytes(StandardCharsets.UTF_8));
            terminalWritten=true;return terminal;
        }
    }
    static Request create(GeneralAppSession.Run run,GeneralAppObservation view)throws Exception{return new Request(run,view);}
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        try{need(source!=null&&source.run.hcsnJdRequest!=null,"REQUEST_MISSING");
            source.run.hcsnJdRequest.requireOrigin(source,action,modelRun,true);}
        catch(RuntimeException e){throw e;}catch(Exception e){throw new IllegalStateException("HCSN_JD_ORIGIN_RETIRED",e);}
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception{
        need(source!=null&&source.run.hcsnJdRequest!=null,"REQUEST_MISSING");Request r=source.run.hcsnJdRequest;
        r.requireOrigin(source,action,modelRun,false);
        receipt.put("actor_kind","hcsn_numeric_typed_proposal").put("model_issued",true)
                .put("model_receipt_sha256",r.pending.receiptSha).put("hcsn_checkpoint_sha256",CHECKPOINT)
                .put("hcsn_edit_epoch",1).put("typed_literal_parameters",true)
                .put("language_model_generated_text",false).put("hcsn_numeric_proposal_only",true);
    }
    private static String hash(String value){return MobiMindContract.sha(value.getBytes(StandardCharsets.UTF_8));}
    private static JSONArray array(float[] values)throws Exception{JSONArray out=new JSONArray();for(float v:values)out.put((double)v);return out;}
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("HCSN_JD_"+why);}
}
