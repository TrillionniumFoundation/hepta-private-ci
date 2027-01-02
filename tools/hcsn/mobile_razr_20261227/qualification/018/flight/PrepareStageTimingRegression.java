package org.trillionnium.hepta.background;
import java.util.*;

public final class PrepareStageTimingRegression {
    static int checks;
    static void check(boolean b,String s){checks++;if(!b)throw new AssertionError(s);}
    static long n(Map<String,Object> m,String k){return ((Number)m.get(k)).longValue();}
    static List<Map<String,Object>> rows(Map<String,Object> m){return (List<Map<String,Object>>)m.get("samples");}
    public static void main(String[] args)throws Exception {
        GeneralAppPrepareStageTiming t=GeneralAppPrepareStageTiming.create();check(t!=null,"created");check(t.evidence().isEmpty(),"inactive empty");
        t.begin(false,"r",10500,1000);check(t.evidence().isEmpty(),"unselected empty");t.begin(true,null,10500,1000);check(t.evidence().isEmpty(),"bad request omitted");
        t.begin(true,"r",10500,1000);t.phase("PREPARE_GUARD",1000);t.phase("PREPARE_PHYSICAL_BASELINE",1300);t.phase("PROFILE_ROOT_PREPARE",2700);t.failure(10499);
        Map<String,Object> e=t.evidence();check(n(e,"original_request_deadline_elapsed_ms")==10500,"original deadline");check(n(e,"last_observed_elapsed_ms")==10499,"first failure frozen");check(Boolean.TRUE.equals(e.get("frozen_at_first_operation_failure")),"failure flag");check(Boolean.FALSE.equals(e.get("active_sample_pending")),"failure closes sample");check(rows(e).size()==3,"three phases");
        check(n(rows(e).get(0),"ended_elapsed_ms")-n(rows(e).get(0),"started_elapsed_ms")==300,"guard time");check(n(rows(e).get(1),"ended_elapsed_ms")-n(rows(e).get(1),"started_elapsed_ms")==1400,"physical time");
        t.finish("r",19000);t.begin(true,"different",25000,20000);t.phase("RESPONSE_FIELDS",20001);check(t.evidence().equals(e),"cleanup/later requests cannot rewrite first sample");
        check(Boolean.FALSE.equals(e.get("diagnostics_grant_authority")),"no authority");check(Boolean.FALSE.equals(e.get("changes_deadline_or_freshness")),"no deadline authority");check(!e.containsKey("request_id"),"no request identifier serialized");
        try{e.put("fake",true);throw new AssertionError("mutable map");}catch(UnsupportedOperationException ok){checks++;}
        try{rows(e).clear();throw new AssertionError("mutable rows");}catch(UnsupportedOperationException ok){checks++;}
        try{rows(e).get(0).put("fake",true);throw new AssertionError("mutable row");}catch(UnsupportedOperationException ok){checks++;}
        GeneralAppPrepareStageTiming ok=GeneralAppPrepareStageTiming.create();ok.begin(true,"good",9500,0);ok.phase("PERFORM_ENTRY",0);ok.finish("wrong",10);check(Boolean.TRUE.equals(ok.evidence().get("active_sample_pending")),"foreign request cannot finish");ok.finish("good",25);check(n(ok.evidence(),"last_observed_elapsed_ms")==25,"normal finish");check(Boolean.FALSE.equals(ok.evidence().get("frozen_at_first_operation_failure")),"normal not failure");
        GeneralAppPrepareStageTiming thread=GeneralAppPrepareStageTiming.create();thread.begin(true,"r",2000,1000);Thread other=new Thread(()->{thread.phase("WRONG_THREAD",1500);thread.failure(1501);thread.finish("r",1502);});other.start();other.join();check(rows(thread.evidence()).isEmpty(),"foreign thread cannot mutate");check(Boolean.TRUE.equals(thread.evidence().get("active_sample_pending")),"foreign thread cannot finish");thread.finish("r",1100);
        GeneralAppPrepareStageTiming back=GeneralAppPrepareStageTiming.create();back.begin(true,"r",2000,1000);back.phase("PERFORM_ENTRY",1100);back.phase("PREPARE_GUARD",1099);check(Boolean.TRUE.equals(back.evidence().get("clock_invalid")),"clock reversal recorded");check(Boolean.FALSE.equals(back.evidence().get("active_sample_pending")),"clock reversal stops diagnostics");
        GeneralAppPrepareStageTiming bounded=GeneralAppPrepareStageTiming.create();bounded.begin(true,"r",1000,0);for(int i=0;i<40;i++)bounded.phase("PREPARE_GUARD",i);bounded.finish("r",40);check(rows(bounded.evidence()).size()==24,"fixed row bound");check(n(bounded.evidence(),"omitted_completed_stages")==16,"overflow explicit");
        GeneralAppPrepareStageTiming expired=GeneralAppPrepareStageTiming.create();expired.begin(true,"r",1000,1001);expired.phase("PREPARE_GUARD",1001);expired.failure(1001);check(n(expired.evidence(),"original_request_deadline_elapsed_ms")==1000,"expired request never extended");
        System.out.println("{\"pass\":true,\"checks\":"+checks+",\"actual_jar_timing_class\":\""+GeneralAppPrepareStageTiming.class.getProtectionDomain().getCodeSource().getLocation()+"\",\"phone_calls\":0}");
    }
}
