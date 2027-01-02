package org.trillionnium.hepta.background;
import java.util.*;import java.util.concurrent.atomic.*;import org.json.*;
/** Execute actual032 policy and custody methods with bounded raw census data.
 * These deterministic HOST samples are not phone absence evidence. */
public final class ExplicitUnlaunchedPolicyTest032 extends ExplicitUnlaunchedTestBase032 {
 interface Mutation{void run(JSONObject value,int index)throws Exception;}
 static final class Probe implements ExplicitReadOnlyUnlaunchedDisplayCleanup.Probe {
  final Setup s;final ProfileDisplayCustody custody;
  boolean retired=true,closing=true,serving,creating,effecting,cleanupFinished=true,taskAbsent=true,launchAbsent=true,platformAbsent=true,
   handleMatches=true,surfaceIdle=true,historyPresent=true,watchdogHeld=true,detachCompleted=true,frozenFramework=true,originalHandle=true;
  boolean sealed,releaseFlag,absentBefore,releaseThrows,staleBeforeRelease,lateReturn,wrongThread,pairFails,missingEntry,missingReturn;
  int display=DISPLAY,releaseCalls,samples,pairs,seals;String history=repeat('9',64);Mutation mutation;
  Probe(Setup s,ProfileDisplayCustody custody){this.s=s;this.custody=custody;}
  public ExplicitReadOnlyUnlaunchedDisplayCleanup.State state(){
   return new ExplicitReadOnlyUnlaunchedDisplayCleanup.State(new GeneralAppRetainedAbsence.State(retired,closing,serving,creating,effecting,
    cleanupFinished,taskAbsent,launchAbsent,platformAbsent,custody.unknownRetained(),handleMatches,surfaceIdle,sealed,historyPresent,display,releaseFlag),
    watchdogHeld,detachCompleted,frozenFramework,originalHandle);
  }
  public String originalHistorySha256(){return history;}
  public JSONObject sample(long deadline,boolean after)throws Exception{
   int index=samples++;long began=s.clock.now;s.clock.now+=5;boolean present=!after&&!absentBefore;
   JSONObject physical=physical();Map<Integer,String> ids=GeneralAppPhysicalObservation.recordedDeviceIdentities(physical);
   JSONObject j=new JSONObject().put("started_elapsed_ms",began).put("finished_elapsed_ms",s.clock.now).put("complete",true)
    .put("target_sha256",s.target.sha256).put("target_user_id",10).put("target_full_uid",s.target.fullUid).put("display_id",display)
    .put("installation_before_after_same",true).put("target_tasks_absent",true).put("target_recents_absent",true)
    .put("recorded_display_empty",true).put("physical_target_windows_absent",true).put("live_root_count",1).put("live_leaf_count",0)
    .put("live_sha256",repeat('1',64)).put("outside_live_sha256",repeat('2',64)).put("recents_sha256",repeat('3',64)).put("current_history_validated",true)
    .put("display_count",present?3:2).put("display_sha256",repeat(present?'4':'5',64)).put("outside_display_sha256",repeat('6',64))
    .put("include_disabled_displays",true).put("original_display_present",present)
    .put("original_display_identity_sha256",present?repeat('7',64):JSONObject.NULL)
    .put("physical",new JSONObject().put("0",ids.get(0)).put("1",ids.get(1))).put("physical_observation",physical);
   if(mutation!=null)mutation.run(j,index);return j;
  }
  public void requireCurrentHistoryPair(int first,int last,long age)throws Exception{
   if(pairFails||first!=0||last<1||last>=samples||age<0)throw new java.io.IOException("HOST_CURRENT_HISTORY_PAIR");
   pairs++;
  }
  public void releaseOriginalHandle(long sampleStarted,long deadline,ExplicitReadOnlyUnlaunchedDisplayCleanup.ApiEntry entry)throws Exception{
   if(staleBeforeRelease)s.clock.now=sampleStarted+1500;
   if(wrongThread){final Exception[] error={null};Thread t=new Thread(()->{try{entry.beforeCall();}catch(Exception e){error[0]=e;}});t.start();t.join();if(error[0]!=null)throw error[0];throw new AssertionError("cross-thread API entry admitted");}
   if(missingEntry)return;
   entry.beforeCall();releaseCalls++;releaseFlag=true;
   if(releaseThrows)throw new java.io.IOException("HOST_RELEASE_CALLBACK_LOST");
   if(missingReturn)return;
   s.clock.now=lateReturn?deadline:s.clock.now+1;entry.returned();
  }
  public void sealAfterCurrentDisplayAbsence(long deadline)throws Exception{if(s.clock.now>=deadline)throw new java.io.IOException("HOST_SEAL_DEADLINE");sealed=true;seals++;}
  public void pause(){s.clock.now++;}
 }
 static final class Scene {
  final Setup s;final ProfileDisplayCustody custody=new ProfileDisplayCustody();final ExplicitReadOnlyUnlaunchedDisplayCleanup owner;final Probe probe;
  Scene()throws Exception{s=new Setup();custody.beforeCreate();custody.unresolved();owner=new ExplicitReadOnlyUnlaunchedDisplayCleanup(s.config,custody,s.clock);probe=new Probe(s,custody);}
  ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof run()throws Exception{return owner.cleanup(s.request,probe);}
 }
 static void unchangedUnknown(Scene s,String name){check(s.custody.retain()&&s.custody.unknownRetained()&&!s.custody.known(),name);}
 static void stateRefusals()throws Exception{
  for(String field:new String[]{"retired","closing","cleanupFinished","taskAbsent","launchAbsent","platformAbsent","handleMatches","surfaceIdle","historyPresent","watchdogHeld","detachCompleted","frozenFramework","originalHandle"}){
   Scene x=new Scene();set(x.probe,field,false);reject("state_"+field,x::run);check(x.probe.releaseCalls==0,"no_release_"+field);unchangedUnknown(x,"unknown_"+field);
  }
  for(String field:new String[]{"serving","creating","effecting"}){
   Scene x=new Scene();set(x.probe,field,true);reject("state_"+field,x::run);check(x.probe.releaseCalls==0,"no_release_"+field);
  }
  for(int d:new int[]{-1,0,1}){Scene x=new Scene();x.probe.display=d;reject("no_exact_display_"+d,x::run);}
  Scene prior=new Scene();prior.probe.releaseFlag=true;reject("prior_release_cannot_repeat",prior::run);
  Scene notUnknown=new Scene();set(notUnknown.custody,"unknown",false);reject("not_quarantined",notUnknown::run);
 }
 static void requestRefusals()throws Exception{
  String[] keys={"nonce","generation","task_id","display_scope_sha256","profile_target_sha256"};
  String[] values={repeat('a',64),"22222222-2222-4222-8222-222222222232",repeat('e',32),repeat('e',64),repeat('e',64)};
  for(int i=0;i<keys.length;i++){
   Scene x=new Scene();BrokerProtocol.RetainedCleanupRequest bad=parse(new JSONObject(x.s.wire.toString()).put(keys[i],values[i]));
   reject("request_"+keys[i],()->x.owner.cleanup(bad,x.probe));check(x.probe.releaseCalls==0,"no_effect_bad_"+keys[i]);
  }
  Scene early=new Scene();early.s.clock.now=EXPIRES+2000;reject("original_business_still_in_protection",early::run);
  Scene expired=new Scene();expired.s.clock.now=expired.s.request.deadline;reject("original_cleanup_deadline",expired::run);
  Setup s=new Setup();RetainedProfileCleanupAttempt a=new RetainedProfileCleanupAttempt(s.config,s.clock);
  reject("peer_uid_mismatch",()->a.claim(s.request,UID+1));check(!a.claimed(),"bad_peer_did_not_claim");
  a.claim(s.request,UID);reject("request_claim_once",()->a.claim(s.request,UID));
  reject("general_domain_not_readonly",()->new ExplicitReadOnlyUnlaunchedDisplayCleanup(changedConfig(s,true,s.target,s.scope,ProfileIdentity.sha(NONCE)),new ProfileDisplayCustody(),s.clock));
  reject("missing_scope",()->new ExplicitReadOnlyUnlaunchedDisplayCleanup(changedConfig(s,false,s.target,null,ProfileIdentity.sha(NONCE)),new ProfileDisplayCustody(),s.clock));
  reject("missing_commitment",()->new ExplicitReadOnlyUnlaunchedDisplayCleanup(changedConfig(s,false,s.target,s.scope,null),new ProfileDisplayCustody(),s.clock));
 }
 static void censusRefusals()throws Exception{
  for(String flag:new String[]{"complete","installation_before_after_same","target_tasks_absent","target_recents_absent","recorded_display_empty","physical_target_windows_absent","current_history_validated","include_disabled_displays"}){
   Scene x=new Scene();x.probe.mutation=(j,i)->j.put(flag,false);reject("census_"+flag,x::run);check(x.probe.releaseCalls==0,"no_release_census_"+flag);
  }
  Scene foreignLive=new Scene();foreignLive.probe.mutation=(j,i)->{if(i==1)j.put("outside_live_sha256",repeat('a',64));};reject("foreign_task_changed",foreignLive::run);
  Scene foreignDisplay=new Scene();foreignDisplay.probe.mutation=(j,i)->{if(i==1)j.put("outside_display_sha256",repeat('a',64));};reject("foreign_display_changed",foreignDisplay::run);
  Scene identity=new Scene();identity.probe.mutation=(j,i)->{if(i==1)j.put("original_display_identity_sha256",repeat('a',64));};reject("same_id_rebound",identity::run);
  Scene stale=new Scene();stale.probe.mutation=(j,i)->{long t=j.getLong("started_elapsed_ms")+1500;stale.s.clock.now=t;j.put("finished_elapsed_ms",t);};reject("sample_original_1500ms",stale::run);
  Scene physical=new Scene();physical.probe.mutation=(j,i)->{if(i==1)j.getJSONObject("physical").put("0",repeat('a',64));};reject("physical_device_identity",physical::run);
  Scene history=new Scene();history.probe.pairFails=true;reject("current_history_pair_required",history::run);
  Scene target=new Scene();target.probe.mutation=(j,i)->j.put("target_sha256",repeat('a',64));reject("target_installation_binding",target::run);
  Scene after=new Scene();after.probe.mutation=(j,i)->{if(i==2)j.put("original_display_present",true).put("original_display_identity_sha256",repeat('7',64)).put("display_count",3);};
  reject("release_return_is_not_absence",after::run);check(after.probe.releaseCalls==1,"one_release_before_absence_refusal last="+names.get(names.size()-1));unchangedUnknown(after,"no_early_custody_exit");
 }
 static void callbackRefusals()throws Exception{
  for(String flag:new String[]{"releaseThrows","staleBeforeRelease","lateReturn","wrongThread","missingEntry","missingReturn"}){
   Scene x=new Scene();set(x.probe,flag,true);reject("callback_"+flag,x::run);reject("no_retry_"+flag,x::run);unchangedUnknown(x,"unknown_"+flag);
  }
 }
 static JSONObject attempt(Scene x)throws Exception{
  RetainedProfileCleanupAttempt a=new RetainedProfileCleanupAttempt(x.s.config,x.s.clock);a.claim(x.s.request,UID);
  a.runExplicitUnlaunched032(x.owner,r->x.owner.cleanup(r,x.probe));
  check(a.completedExplicitUnlaunchedProof032()!=null,"attempt_actual_owner_proof");
  reject("no_second_work",()->a.runExplicitUnlaunched032(x.owner,r->null));
  reject("no_retained_empty_followup",()->a.requireFailedRequest(RID));
  return new JSONObject(new JSONObject(a.evidence()).toString());
 }
 static void successAndProofs()throws Exception{
  Scene x=new Scene();JSONObject receipt=attempt(x);
  check(x.probe.samples==4&&x.probe.pairs==3&&x.probe.releaseCalls==1&&x.probe.seals==1,"two_before_two_after_one_original_release");
  unchangedUnknown(x,"proof_does_not_itself_end_custody");
  ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof proof=(ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof)get(x.owner,"completed");
  ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(receipt,x.s.lease(-1),x.s.request,x.s.clock.now);
  check(true,"lost_create_reply_minus_one_validates_only_observation");
  ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(receipt,x.s.lease(DISPLAY),x.s.request,x.s.clock.now);
  check(true,"known_display_matches_receipt");
  reject("journal_display_mismatch",()->ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(receipt,x.s.lease(DISPLAY+1),x.s.request,x.s.clock.now));
  BrokerProtocol.RetainedCleanupRequest equalBytes=parse(new JSONObject(x.s.wire.toString()));reject("proof_original_request_object",()->proof.requireRequest(equalBytes));
  ProfileDisplayCustody alien=new ProfileDisplayCustody();alien.beforeCreate();alien.unresolved();
  reject("alien_custody",()->alien.retainedExplicitUnlaunchedObservedAbsent032(x.owner,proof));
  reject("missing_live_proof",()->x.custody.retainedExplicitUnlaunchedObservedAbsent032(x.owner,null));
  x.custody.retainedExplicitUnlaunchedObservedAbsent032(x.owner,proof);
  check(!x.custody.retain()&&!x.custody.unknownRetained()&&!x.custody.known(),"only_live_custody_ends_old_unknown_unchanged");
  check(Boolean.TRUE.equals(get(x.custody,"unknown"))&&!Boolean.TRUE.equals(get(x.custody,"displayAbsent"))&&!Boolean.TRUE.equals(get(x.custody,"tasksClear")),"historical_fields_not_rewritten");
  reject("proof_cannot_be_applied_twice",()->x.custody.retainedExplicitUnlaunchedObservedAbsent032(x.owner,proof));
  Scene absent=new Scene();absent.probe.absentBefore=true;ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof ap=absent.run();
  check(absent.probe.releaseCalls==0&&absent.probe.samples==4,"already_absent_still_full_census_no_release");
  absent.custody.retainedExplicitUnlaunchedObservedAbsent032(absent.owner,ap);
  Scene left=new Scene(),right=new Scene();RetainedProfileCleanupAttempt ar=new RetainedProfileCleanupAttempt(left.s.config,left.s.clock);ar.claim(left.s.request,UID);
  reject("attempt_alien_owner_proof",()->ar.runExplicitUnlaunched032(left.owner,r->right.owner.cleanup(r,right.probe)));
  check(ar.completedExplicitUnlaunchedProof032()==null,"alien_proof_not_published");unchangedUnknown(left,"alien_proof_keeps_original_custody");
  for(String flag:new String[]{"business_admission_restored","business_deadline_extended","old_failure_rewritten","request_replayed"}){
   JSONObject bad=new JSONObject(receipt.toString()).put(flag,true);
   reject("receipt_"+flag,()->ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(bad,x.s.lease(-1),x.s.request,x.s.clock.now));
  }
  JSONObject incomplete=new JSONObject(receipt.toString());incomplete.getJSONObject("interval").getJSONArray("after").remove(1);
  reject("receipt_complete_after_pair_required",()->ExplicitReadOnlyUnlaunchedDisplayCleanup.requireAttempt(incomplete,x.s.lease(-1),x.s.request,x.s.clock.now));
  ProfileDisplayCustody normal=new ProfileDisplayCustody();normal.beforeCreate();normal.tasksVerified();normal.displayVerifiedAbsent();check(normal.known()&&!normal.retain(),"original_normal_cleanup_unchanged");
 }
 public static void main(String[] args)throws Exception{
  JSONObject smoke=new JSONObject("{\"text\":\"HOST JSON \\u4e2d\\u6587\",\"n\":12,\"empty\":null}");
  check(smoke.getInt("n")==12&&smoke.get("empty")==JSONObject.NULL&&new JSONObject(smoke.toString()).getString("text").endsWith("中文"),"actual_aosp_json_runtime");
  // Force verification/resolution of the new probe and four merged production classes.
  for(String n:new String[]{"BackgroundDisplayBroker","BackgroundDisplayBroker$ExplicitUnlaunchedProbe032","RetainedProfileCleanupAttempt","ProfileDisplayCustody"}){
   Class<?> c=Class.forName("org.trillionnium.hepta.background."+n);c.getDeclaredMethods();c.getDeclaredConstructors();check(true,"verify_"+n);
  }
  try{successAndProofs();stateRefusals();requestRefusals();censusRefusals();callbackRefusals();report("actual032-policy");}catch(Throwable failure){System.err.println("HOST_PROGRESS "+checks+" "+names);throw failure;}
 }
}
