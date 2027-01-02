package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;
import java.util.Base64;

/** New HOST r4 probe. No replacement product classes or Android transport. */
public final class HiaScalarProbeR4 {
    private HiaScalarProbeR4() { }
    private static String base64(String value) {
        return Base64.getEncoder().encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }
    public static void main(String[] args) throws Exception {
        try {
            HiaScalarInterpreter.need(args.length >= 3, "probe requires Core, ceiling and request count");
            HiaScalarInterpreter.Result result = HiaScalarInterpreter.evaluate(
                    Files.readAllBytes(Paths.get(args[0])), Arrays.copyOfRange(args,3,args.length));
            String budget = "-".equals(args[1]) ? null : HiaInitialBudgetPolicy.select(result,args[1]);
            Integer requestIndex = null;
            String request = null;
            if (!"-".equals(args[2])) {
                int count = Integer.parseInt(args[2]);
                requestIndex = HiaRequestIndexPolicy.select(result,count);
                String[] fixture = {
                    "在所选应用读取当前页的标题；只允许打开应用、等待、结束任务。",
                    "在所选应用读取当前页的日期；只允许打开应用、等待、结束任务。"
                };
                HiaScalarInterpreter.need(count <= fixture.length, "HOST fixture has only two original literal rows");
                request = base64(fixture[requestIndex.intValue()]);
            }
            System.out.println("{\"passed\":true,\"value\":\""+result.unsignedDecimal()+
                    "\",\"width\":"+result.width+",\"steps\":"+result.steps+
                    ",\"core_sha256\":\""+result.coreSha256+"\",\"execution_kind\":\""+result.executionKind+
                    "\",\"budget_id\":"+(budget==null?"null":"\""+budget+"\"")+
                    ",\"request_index\":"+(requestIndex==null?"null":requestIndex.toString())+
                    ",\"selected_request_fixture_base64\":"+(request==null?"null":"\""+request+"\"")+
                    ",\"product_consumer_executed\":false,\"native_execution\":false,\"phone_calls\":0}");
        } catch (IllegalArgumentException failure) {
            System.out.println("{\"passed\":false,\"error_utf8_base64\":\""+base64(failure.toString())+
                    "\",\"product_consumer_executed\":false,\"native_execution\":false,\"phone_calls\":0}");
            System.exit(65);
        }
    }
}
