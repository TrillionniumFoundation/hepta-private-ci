package org.trillionnium.hepta.local;
import java.io.File;
import java.lang.reflect.Method;
import java.lang.reflect.InvocationTargetException;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.*;
import org.trillionnium.hepta.hcsn.hia.*;
/** Actual strict identity/provider classes with synthetic HOST artifact metadata; no App or JNI call. */
public final class StrictDualLibraryIdentityQualification {
 interface Checked{void run()throws Exception;}
 static final JSONArray rows=new JSONArray();
 static final String SO="05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922";
 static final String MANIFEST="48a9ca6df5969225ec6ca889d9f3a8b6ff031c292b10345aa2617b93e1c1f653";
 static void check(boolean b){if(!b)throw new AssertionError();}
 static void pass(String id,Checked c)throws Exception{c.run();rows.put(new JSONObject().put("id",id).put("passed",true));}
 static void reject(String id,Checked c)throws Exception{try{c.run();}catch(Exception expected){rows.put(new JSONObject().put("id",id).put("passed",true));return;}throw new AssertionError(id);}
 static void current(Object x,Class<?> type)throws Exception{Method m=type.getDeclaredMethod("current",long.class);m.setAccessible(true);m.invoke(x,2000L);}
 public static void main(String[] args)throws Exception{
  File jar=new File(args[0]).getCanonicalFile();
  RetireDrainProviderQualification.dir=new File(args[1]).getCanonicalFile();
  RetireDrainProviderQualification.model=HcsnModel.read(new File(args[2]),HcsnQnnReceipts.CHECKPOINT);
  NativeBridgeHooks.reset();
  for(Class<?> c:new Class<?>[]{HiaCheckedNpuProvider.class,HiaCheckedNpuProvider.Identity.class,HcsnQnnAppProvider.class,HcsnQnnAppArtifacts.class}){
   pass("actual_jar_"+c.getSimpleName(),()->check(new File(c.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalFile().equals(jar)));
  }
  pass("strict_identity_accepts_exact_dual_pair",()->{HiaCheckedNpuProvider.Identity x=new HiaCheckedNpuProvider.Identity(SO,MANIFEST);check(x.nativeLibrarySha256.equals(SO)&&x.artifactManifestSha256.equals(MANIFEST));});
  reject("invalid_native_sha_still_rejected",()->new HiaCheckedNpuProvider.Identity("bad",MANIFEST));
  reject("invalid_manifest_sha_still_rejected",()->new HiaCheckedNpuProvider.Identity(SO,"bad"));
  RetireDrainProviderQualification.Task task=new RetireDrainProviderQualification.Task();
  HcsnQnnAppProvider p=HcsnQnnDiagnosticFactory.strictDiagnostic(task,RetireDrainProviderQualification.model,5000,RetireDrainProviderQualification.APK);
  reject("strict_provider_rejects_unverified_artifact_identity",()->p.identity());
  HcsnQnnAppArtifacts artifact=RetireDrainProviderQualification.artifacts();
  RetireDrainProviderQualification.put(artifact,"identity",new HiaCheckedNpuProvider.Identity(SO,MANIFEST));
  RetireDrainProviderQualification.put(p,"artifacts",artifact);
  pass("strict_provider_exposes_verified_dual_pair",()->check(p.identity().nativeLibrarySha256.equals(SO)&&p.identity().artifactManifestSha256.equals(MANIFEST)));
  pass("strict_provider_current_accepts_dual_pair",()->current(p,HcsnQnnAppProvider.class));
  HiaCheckedNpuProvider h=new HiaCheckedNpuProvider(task,p,()->1000L);
  pass("strict_HIA_binds_dual_pair",()->current(h,HiaCheckedNpuProvider.class));
  RetireDrainProviderQualification.put(artifact,"identity",new HiaCheckedNpuProvider.Identity("4734af3f939635e395476e3fa136944643505bee0605eaca8f90f43b8f18fb10",MANIFEST));
  reject("bound_strict_HIA_rejects_later_native_sha_change",()->current(h,HiaCheckedNpuProvider.class));
  RetireDrainProviderQualification.put(artifact,"identity",new HiaCheckedNpuProvider.Identity(SO,RetireDrainProviderQualification.repeat('d')));
  reject("bound_strict_HIA_rejects_later_manifest_change",()->current(h,HiaCheckedNpuProvider.class));
  RetireDrainProviderQualification.put(artifact,"identity",new HiaCheckedNpuProvider.Identity(SO,MANIFEST));
  pass("same_exact_pair_restored_for_host_fixture",()->current(h,HiaCheckedNpuProvider.class));
  pass("no_native_or_QNN_calls",()->check(NativeBridgeHooks.calls==0));
  System.out.println(new JSONObject().put("schema","hepta.npu018.strict-dual-library-identity-qualification.v1").put("passed",true).put("checks",rows.length()).put("records",rows)
   .put("producer_class_source",HcsnQnnAppProvider.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("synthetic_android_platform",true).put("synthetic_artifact_snapshot",true).put("APK_verification_executed",false).put("QNN_executed",false).put("phone_operations",0));
 }
}
