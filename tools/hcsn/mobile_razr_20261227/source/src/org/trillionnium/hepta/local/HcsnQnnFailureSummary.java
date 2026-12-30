package org.trillionnium.hepta.local;

import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnQnnReceipts;

/** Display-only account of a failed original native receipt. Never a receipt validator or admission. */
final class HcsnQnnFailureSummary {
    private HcsnQnnFailureSummary() {}
    static String describe(JSONObject receipt,String expectedSchema)throws Exception {
        if(!expectedSchema.equals(receipt.optString("schema",null))
                ||!Boolean.FALSE.equals(receipt.opt("passed")))return null;
        Object error=receipt.opt("error"),stage=receipt.opt("failure_stage");
        if(!(error instanceof String)||!((String)error).matches("[A-Za-z0-9_: .-]{1,160}"))return null;
        String stageText="not_recorded";
        if(stage!=null&&stage!=JSONObject.NULL){
            if(!(stage instanceof String)||!((String)stage).matches("[A-Za-z0-9_:-]{1,64}"))return null;
            stageText=(String)stage;
        }
        StringBuilder result=new StringBuilder("original native failure: stage=").append(stageText)
                .append(", error=").append((String)error);
        Object value=receipt.opt("signal_capabilities");
        if(value instanceof JSONObject){
            JSONObject caps=(JSONObject)value;
            Object checked=caps.opt("checked");JSONArray codes=caps.optJSONArray("raw_rc");
            String[] names={"abort","finalize","execute"};
            if(!(checked instanceof Boolean)||codes==null||codes.length()!=3)return null;
            result.append(", signal.checked=").append(checked);
            for(int i=0;i<names.length;i++){
                Object support=caps.opt(names[i]),rc=codes.get(i);
                if(!(support instanceof Boolean)||!(rc instanceof Integer||rc instanceof Long))return null;
                result.append(", signal.").append(names[i]).append('=').append(support)
                        .append("(rc=").append(((Number)rc).longValue()).append(')');
            }
        }
        if(receipt.has("last_qnn_rc"))result.append(", last_qnn_rc=")
                .append(HcsnQnnReceipts.integer(receipt,"last_qnn_rc"));
        return result.toString();
    }
}
