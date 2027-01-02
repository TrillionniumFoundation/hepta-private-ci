import java.lang.reflect.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
public final class FenceGuardProbe {
    private static Class<?> type(String s) throws Exception {
        return Class.forName("org.trillionnium.hepta.background."+s,false,FenceGuardProbe.class.getClassLoader());
    }
    private static void refusal(Method method,Object receiver,Object argument,String code) throws Exception {
        try {method.invoke(receiver,new Object[]{argument});}
        catch(InvocationTargetException failure) {
            Throwable actual=failure.getCause();
            if(actual instanceof IllegalArgumentException && code.equals(actual.getMessage()))return;
            throw new IllegalStateException("UNEXPECTED_CURRENT_CONTEXT_REFUSAL",actual);
        }
        throw new IllegalStateException("MISSING_CURRENT_CONTEXT_REFUSAL");
    }
    private static Map<Integer,String> hiddenRawLabels(String raw) {
        java.util.regex.Matcher line=java.util.regex.Pattern.compile("(?m)^mHiddenTasks=(\\[.*\\])$").matcher(raw);
        if(!line.find())throw new IllegalStateException("RAW_HIDDEN_HEADER_REQUIRED");
        String value=line.group(1);
        if(line.find())throw new IllegalStateException("RAW_HIDDEN_HEADER_DUPLICATE");
        String body=value.substring(1,value.length()-1);
        Map<Integer,String> result=new LinkedHashMap<Integer,String>();
        java.util.regex.Matcher labels=java.util.regex.Pattern.compile("Task\\{[^\\s{}]+ #([1-9][0-9]*) [^{}\\r\\n]+\\}").matcher(body);
        int used=0;
        while(labels.find()) {
            if(!body.substring(used,labels.start()).equals(used==0?"":", "))throw new IllegalStateException("RAW_HIDDEN_LABEL_GAP");
            int id=Integer.parseInt(labels.group(1));
            if(result.put(id,labels.group())!=null)throw new IllegalStateException("RAW_HIDDEN_ID_DUPLICATE");
            used=labels.end();
        }
        if(used!=body.length())throw new IllegalStateException("RAW_HIDDEN_LABEL_TAIL");
        return result;
    }
    public static void main(String[] args) throws Exception {
        if(args.length!=1)throw new IllegalArgumentException("ONE_RAW_INPUT_REQUIRED");
        String raw=new String(Files.readAllBytes(Paths.get(args[0])),StandardCharsets.UTF_8);
        Method parse=type("PublicOwnGroupPhysicalFence").getDeclaredMethod("recents",String.class,Integer.TYPE,
            type("ProfileTaskPolicy$Recents$Observation"),type("PublicOwnGroupPhysicalFence$OwnedPair"),
            type("RetainedRecentIdentity"),type("PublicDormantRecentRead"),Boolean.TYPE);
        parse.setAccessible(true);Object census=parse.invoke(null,raw,10,null,null,null,null,true);
        Class<?> ct=census.getClass();Object ids=ct.getField("allIds").get(census);
        Method generic=type("ProfileTaskPolicy$Recents").getDeclaredMethod("parse",String.class);
        generic.setAccessible(true);Object parsedMembership=generic.invoke(null,raw);
        Object originalMembership=parsedMembership.getClass().getField("ids").get(parsedMembership);
        if(!(ids instanceof Set)||!(originalMembership instanceof Set))throw new IllegalStateException("ACTUAL_MEMBERSHIP_SET_REQUIRED");
        Map<?,?> originalRows=(Map<?,?>)parsedMembership.getClass().getField("rows").get(parsedMembership);
        Map<?,?> records=(Map<?,?>)ct.getField("records").get(census);
        Map<?,?> hidden=(Map<?,?>)ct.getField("hiddenLabels").get(census);
        Map<Integer,String> expectedHidden=hiddenRawLabels(raw);
        Set<Object> expectedIds=new LinkedHashSet<Object>((Set<?>)originalMembership);
        expectedIds.addAll(expectedHidden.keySet());
        Set<Object> hiddenOnly=new LinkedHashSet<Object>(expectedHidden.keySet());
        hiddenOnly.removeAll((Set<?>)originalMembership);
        boolean originalRowsMatch=originalRows.keySet().equals(originalMembership);
        boolean sameRecords=records.keySet().equals(originalMembership);
        boolean sameHidden=hidden.equals(expectedHidden);
        boolean sameIds=ids.equals(expectedIds);
        Method required=ct.getDeclaredMethod("requiresRetiredRead");required.setAccessible(true);
        boolean needsRead=(Boolean)required.invoke(census);
        Method history=ct.getDeclaredMethod("historyCandidateIds");history.setAccessible(true);
        Set<?> historyIds=(Set<?>)history.invoke(census);
        if(historyIds.size()!=1)throw new IllegalStateException("ONE_PHYSICAL_HISTORY_CANDIDATE_REQUIRED");
        Method historyJoin=ct.getDeclaredMethod("requireHistoryCandidatesDetached",Set.class);historyJoin.setAccessible(true);
        refusal(historyJoin,census,null,"PHYSICAL_HISTORY_CURRENT_CENSUS_REQUIRED");
        refusal(historyJoin,census,new HashSet<Object>(historyIds),"PHYSICAL_HISTORY_CANDIDATE_ATTACHED");
        Method resolve=ct.getDeclaredMethod("requireRetiredResolved");resolve.setAccessible(true);
        boolean refused=false;String code=null;
        try {resolve.invoke(census);} catch(Throwable e) {
            Throwable actual=e instanceof InvocationTargetException && e.getCause()!=null?e.getCause():e;
            code=actual.getMessage();refused=actual instanceof IllegalArgumentException && "PHYSICAL_RETIRED_CURRENT_JOIN_REQUIRED".equals(code);
        }
        String rawSha=(String)ct.getField("rawSha256").get(census);
        System.out.println("{\"schema\":\"hepta.fence-current-resolution-host-check.v2\","
            +"\"all_ids_equal_original_membership_plus_hidden\":"+sameIds+",\"all_id_count\":"+((Set<?>)ids).size()
            +",\"record_ids_equal_original_internal\":"+sameRecords+",\"hidden_labels_equal_raw_input\":"+sameHidden
            +",\"original_internal_rows_equal_ids\":"+originalRowsMatch
            +",\"original_internal_id_count\":"+((Set<?>)originalMembership).size()+",\"hidden_only_id_count\":"+hiddenOnly.size()
            +",\"record_count\":"+records.size()+",\"hidden_count\":"+hidden.size()
            +",\"history_candidate_count\":"+historyIds.size()
            +",\"history_null_context_refused\":true,\"history_attached_refused\":true"
            +",\"requires_retired_read\":"+needsRead+",\"unresolved_read_refused\":"+refused
            +",\"refusal_code\":\""+code+"\",\"raw_sha256\":\""+rawSha+"\","
            +"\"cleanup_or_input_authority\":false,\"phone_operations\":0}");
        if(!originalRowsMatch||!sameRecords||!sameHidden||!sameIds||!needsRead||!refused)
            throw new IllegalStateException("UNCHANGED_FINAL_GUARD_REQUIRED");
    }
}
