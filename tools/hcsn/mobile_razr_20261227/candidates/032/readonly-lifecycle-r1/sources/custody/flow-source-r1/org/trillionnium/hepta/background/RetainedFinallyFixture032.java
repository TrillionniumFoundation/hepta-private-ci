package org.trillionnium.hepta.background;
import java.lang.reflect.*;import java.io.*;import org.json.*;
/** Only the platform census adapter is replaced for this control-flow test.
 * Actual original socket loop, request parser, proof policy, Attempt, both
 * generated finally blocks, and custody completion run from the product JAR. */
public final class RetainedFinallyFixture032 extends ExplicitUnlaunchedTestBase032 {
 static ExplicitUnlaunchedPolicyTest032.Scene current;static BackgroundDisplayBroker currentBroker;
 static android.net.LocalSocket currentSocket;static int completionCalls,cleanupCalls;
 public static ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof cleanup(BackgroundDisplayBroker broker,BrokerProtocol.RetainedCleanupRequest request)throws Exception{
  check(broker==currentBroker,"same_original_broker_adapter");cleanupCalls++;
  ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof proof=current.owner.cleanup(request,current.probe);
  android.os.SystemClock.now=current.s.clock.now;return proof;
 }
 public static void beforeComplete(BackgroundDisplayBroker broker){
  check(broker==currentBroker&&currentSocket!=null&&currentSocket.closed,"peer_closed_before_custody_completion");
  completionCalls++;
 }
 static void one(boolean failWrite)throws Exception{
  current=new ExplicitUnlaunchedPolicyTest032.Scene();completionCalls=cleanupCalls=0;
  android.os.SystemClock.now=BEGAN;
  BackgroundDisplayBroker broker=(BackgroundDisplayBroker)U.allocateInstance(BackgroundDisplayBroker.class);currentBroker=broker;
  RetainedProfileCleanupAttempt attempt=new RetainedProfileCleanupAttempt(current.s.config,android.os.SystemClock::elapsedRealtime);
  RetainedEmptyDisplayAttempt empty=new RetainedEmptyDisplayAttempt(current.s.config,android.os.SystemClock::elapsedRealtime,attempt);
  set(broker,"config",current.s.config);set(broker,"profileCustody",current.custody);set(broker,"retainedCleanupAttempt",attempt);
  set(broker,"retainedEmptyDisplayAttempt",empty);set(broker,"explicitReadOnlyUnlaunchedCleanup032",current.owner);
  ByteArrayOutputStream request=new ByteArrayOutputStream();BrokerProtocol.writeFrame(request,current.s.wire.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
  currentSocket=new android.net.LocalSocket(request.toByteArray(),failWrite);
  android.net.LocalServerSocket.next=currentSocket;android.net.LocalServerSocket.accepts=android.net.LocalServerSocket.closes=0;
  Method entry=null;for(Method m:BackgroundDisplayBroker.class.getDeclaredMethods())if(m.getName().startsWith("lambda$startRetainedCleanupServer$")&&m.getParameterCount()==0){if(entry!=null)throw new AssertionError("ambiguous retained lambda");entry=m;}
  check(entry!=null,"actual_retained_server_lambda_found");entry.setAccessible(true);
  try{entry.invoke(broker);}catch(InvocationTargetException e){Throwable t=e.getTargetException();if(t instanceof Exception)throw (Exception)t;if(t instanceof Error)throw (Error)t;throw e;}
  String mode=failWrite?"write_exception":"normal_reply";
  check(completionCalls==1,mode+"_one_finally_completion");
  check(cleanupCalls==1&&current.probe.releaseCalls==1,mode+"_one_policy_and_original_handle_effect");
  check(!current.custody.retain()&&!current.custody.known()&&Boolean.TRUE.equals(get(current.custody,"unknown")),mode+"_only_live_custody_ended");
  check(attempt.completedExplicitUnlaunchedProof032()!=null,mode+"_actual_owner_proof");
  check(android.net.LocalServerSocket.accepts==1&&android.net.LocalServerSocket.closes==1,mode+"_one_peer_no_replay");
  check(currentSocket.closed&&currentSocket.closes>=1,mode+"_peer_closed");
  if(failWrite)check(currentSocket.writeFailureObserved,mode+"_actual_frame_write_threw");
  else{
   DataInputStream in=new DataInputStream(new ByteArrayInputStream(currentSocket.written.toByteArray()));int n=in.readInt();
   check(n>0&&n<=BrokerProtocol.MAX_RESPONSE,"normal_frame_bound");byte[] bytes=new byte[n];in.readFully(bytes);check(in.read()==-1,"normal_single_frame");
   JSONObject value=new JSONObject(new String(bytes,java.nio.charset.StandardCharsets.UTF_8));
   check(ExplicitReadOnlyUnlaunchedDisplayCleanup.ATTEMPT_SCHEMA.equals(value.getString("schema"))&&value.getBoolean("current_absence_verified"),"normal_real_attempt_receipt");
  }
  for(Thread t:Thread.getAllStackTraces().keySet())if(t.getName().equals("HeptaRetainedCleanupReplyDeadline")){t.join(200);check(!t.isAlive(),mode+"_original_reply_timer_drained");}
 }
 public static void main(String[] args)throws Exception{one(false);one(true);report("actual032-retained-finally-normal-and-exception");}
}
