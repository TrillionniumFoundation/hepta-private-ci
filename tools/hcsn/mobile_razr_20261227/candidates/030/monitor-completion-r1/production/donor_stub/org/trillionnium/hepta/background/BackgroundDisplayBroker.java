package org.trillionnium.hepta.background;

/** Compile-only method donor. Never package this outer class or its constructor. */
final class BackgroundDisplayBroker {
    static final class PublicPolicyFailureAudit {
        private java.util.Map<String,Object> first,firstReadSourceLocations,firstTaskCurrentRead;
        private int completedRequestMonitorDiscards;
        private java.util.Map<String,Object> lastCompletedRequestMonitorDiscard;
        synchronized void recordCompletedRequestMonitorDiscard(java.util.Map<String,Object> evidence){
            if(evidence==null||!Boolean.TRUE.equals(evidence.get("completed_request_deadline_read_discarded")))
                throw new IllegalArgumentException("MONITOR_DISCARD_DIAGNOSTIC_NOT_COMPLETED");
            if(completedRequestMonitorDiscards<Integer.MAX_VALUE)completedRequestMonitorDiscards++;
            lastCompletedRequestMonitorDiscard=java.util.Collections.unmodifiableMap(
                    new java.util.LinkedHashMap<String,Object>(evidence));
        }
        synchronized java.util.Map<String,Object> evidence(){
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.public-policy-diagnostics.v1");
            out.put("first_failure",first);
            out.put("first_failure_source_locations",firstReadSourceLocations);
            if(firstTaskCurrentRead!=null)out.put("first_current_task_read_rejection",firstTaskCurrentRead);
            if(completedRequestMonitorDiscards>0){
                out.put("completed_request_monitor_discard_count",completedRequestMonitorDiscards);
                out.put("last_completed_request_monitor_discard",lastCompletedRequestMonitorDiscard);
            }
            out.put("diagnostics_grant_authority",false);
            out.put("provides_cleanup_proof",false);
            return java.util.Collections.unmodifiableMap(out);
        }
    }
}
