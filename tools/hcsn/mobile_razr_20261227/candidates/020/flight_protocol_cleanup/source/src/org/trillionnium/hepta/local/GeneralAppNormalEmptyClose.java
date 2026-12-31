package org.trillionnium.hepta.local;
import java.io.IOException;
import org.json.JSONObject;
import org.trillionnium.hepta.background.*;

/** Only the existing claimed, current authenticated close receipt can select the new normal parser. */
final class GeneralAppNormalEmptyClose {
 private GeneralAppNormalEmptyClose(){ }
 static void requireClosedResponse(JSONObject response,ProfileInstallation target,String generation,int display,
      String displayName,long expires,String scope,GeneralAppResource.NormalCleanupReply receipt)throws Exception{
  if(receipt==null||!response.has(GeneralAppEmptyFinalization.FIELD)){
   ReleasedUndispatchedProfileOrigin.requireClosedResponse(response,target,generation,display,displayName,expires,scope);return;
  }
  if(!receipt.isResponse(response))throw new IOException("NORMAL_EMPTY_ORIGINAL_RESPONSE_REQUIRED");
  receipt.requireUnstartedClosePhase(response);
  ReleasedUndispatchedProfileOrigin.requireNormalClosedResponse(response,target,generation,display,displayName,expires,scope);
 }
}
