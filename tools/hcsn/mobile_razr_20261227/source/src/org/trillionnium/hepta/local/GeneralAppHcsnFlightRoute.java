package org.trillionnium.hepta.local;

import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Data-only finite routing over actual complete Ctrip evidence. A Plan never
 * grants an action, edits an offered menu, creates AX, or verifies a flight. */
final class GeneralAppHcsnFlightRoute {
    enum Role { FORM_READY, PRE_FORM, OPEN_CITY, TYPE_CITY, SELECT_CITY }
    static final class Plan {
        final Role role;final String phase,field,literal,node,label,sourceId,sourceGraph;
        private final JSONObject originalNode;
        private Plan(Role r,String p,String f,String value,JSONObject n,String l,JSONObject source)throws Exception{
            role=r;phase=p;field=f;literal=value;node=n==null?null:n.getString("id");label=l;
            originalNode=n==null?null:new JSONObject(n.toString());
            sourceId=source.getString("observation_id");sourceGraph=source.getString("graph_sha256");
        }
        String oneUseKey(){return role.name()+":"+(role==Role.PRE_FORM?phase:field);}
        JSONObject evidence()throws Exception{return new JSONObject().put("role",role.name()).put("phase",phase)
                .put("field",field).put("literal",literal).put("node_id",node==null?JSONObject.NULL:node)
                .put("node_label",label==null?JSONObject.NULL:label).put("source_observation_id",sourceId)
                .put("source_graph_sha256",sourceGraph).put("data_only",true).put("grants_action_authority",false);}
    }
    private GeneralAppHcsnFlightRoute(){}
    static Plan inspect(String owner,String pkg,int user,long version,String apk,JSONObject current,
            Set<String> clicks,Set<String> edits,Map<String,String> labels,Map<String,String> risks)throws Exception{
        GeneralAppSearchProposal.Spec spec=GeneralAppSearchProposal.Spec.parse(owner,pkg);
        if(spec==null||!"search_flights".equals(spec.tool)||!CtripFlightFields.PACKAGE.equals(pkg)||user!=10
                ||version!=GeneralAppCalendarDateTool.CTRIP_VERSION||!GeneralAppCalendarDateTool.CTRIP_APK.equals(apk))return null;
        source(spec,current);JSONArray rows=current.getJSONArray("nodes");int window=current.getInt("window_id");
        Plan dismiss=adDismiss(current,rows,clicks,edits,labels,risks);
        if(dismiss!=null)return dismiss;
        CtripFlightFields.Page page=CtripFlightFields.inspect(rows,window);
        if(CtripFlightFields.FORM.equals(page.phase)){
            FlightArrivalCityWorkflow.requireSource(current);passengers(page.form);
            String field=!spec.from.equals(page.form.from.text)?"from":!spec.to.equals(page.form.to.text)?"to":"";
            if(field.isEmpty())return new Plan(Role.FORM_READY,"form","","",null,null,current);
            CtripFlightFields.Node n="from".equals(field)?page.form.from:page.form.to;
            GeneralAppObservation.FlightFormNavigation nav=GeneralAppObservation.FlightFormNavigation.inspect(owner,pkg,user,version,apk,rows,window);
            if(!nav.offersCity(n.id))return null;
            return candidate(Role.OPEN_CITY,"form",field,"from".equals(field)?spec.from:spec.to,row(rows,n.id),
                    nav.labels.get(n.id),current,clicks,edits,labels,risks);
        }
        GeneralAppCtripQueryNavigation.Match navigation=GeneralAppCtripQueryNavigation.inspect(owner,pkg,user,version,apk,rows,window);
        if(navigation!=null)return candidate(Role.PRE_FORM,navigation.phase,"","",row(rows,navigation.nodeId),
                navigation.label,current,clicks,edits,labels,risks);
        FlightArrivalCityWorkflow.requireSource(current);
        // Build only a data projection from this exact observation's original
        // menus. append() independently cross-checks every menu with current AX.
        JSONObject prompt=new JSONObject().put("task_schema","hepta.general-app-task.v1")
                .put("owner",owner).put("package",pkg).put("observation_id",current.getString("observation_id"))
                .put("flight_progress",GeneralAppFlightResult.prompt(current.getJSONObject("flight_result")))
                .put("allowed_click",new JSONArray(clicks)).put("editable_nodes",new JSONArray(edits))
                .put("target_labels",new JSONObject(labels)).put("click_policy",new JSONObject(risks));
        GeneralAppFlightCityPickerProgress.append(prompt,current,10000);
        JSONObject picker=prompt.getJSONObject("flight_progress").optJSONObject("city_picker");if(picker==null)return null;
        boolean departure="选择出发地".equals(picker.optString("title"));
        if(!departure&&!"选择目的地".equals(picker.optString("title")))return null;
        String field=departure?"from":"to",literal=departure?spec.from:spec.to;
        if(!literal.equals(picker.optString(departure?"requested_departure":"requested_destination")))return null;
        JSONObject choice=picker.optJSONObject("current_offered_city");Role role=Role.SELECT_CITY;
        if(choice==null){choice=picker.optJSONObject("current_offered_search");role=Role.TYPE_CITY;
            if(choice==null||!literal.equals(choice.optString("text"))||!"type".equals(choice.optString("action")))return null;}
        return candidate(role,"city_picker",field,literal,row(rows,choice.getString("node_id")),choice.getString("node_label"),
                current,clicks,edits,labels,risks);
    }
    /** Data-only projection of the ordinary observation's existing, exact ad
     * close match. The role cannot manufacture or add an offered AX action. */
    private static Plan adDismiss(JSONObject current,JSONArray rows,Set<String> clicks,Set<String> edits,
            Map<String,String> labels,Map<String,String> risks)throws Exception{
        JSONObject ad=current.optJSONObject("ctrip_ad_dismiss");if(ad==null)return null;
        need("hepta.general-ctrip-ad-dismiss.v1".equals(ad.getString("schema"))
                &&"dismiss_ad".equals(ad.getString("role"))
                &&GeneralAppCtripAdDismiss.RESOURCE.equals(ad.getString("resource"))
                &&GeneralAppCtripAdDismiss.LABEL.equals(ad.getString("derived_label"))
                &&"exact_pinned_sdk_ad_parent_and_sibling_layout".equals(ad.getString("source"))
                &&ad.getLong("version_code")==GeneralAppCtripAdDismiss.VERSION,
                "ORIGINAL_AD_CLOSE_ROLE");
        for(String key:new String[]{"target_sha256","generation","display_id","window_id","task_id_android","graph_sha256"})
            need(current.get(key).equals(ad.get(key)),"ORIGINAL_AD_CLOSE_SCOPE");
        need(ad.getInt("target_uid")==current.getJSONObject("window_after").getInt("full_uid")
                &&ad.getInt("target_uid")/100000==10
                &&Boolean.TRUE.equals(ad.opt("complete_graph_equality_required"))
                &&Boolean.TRUE.equals(ad.opt("model_selection_required"))
                &&Boolean.FALSE.equals(ad.opt("automatic_dispatch"))
                &&Boolean.FALSE.equals(ad.opt("grants_action_authority"))
                &&Boolean.FALSE.equals(ad.opt("business_success_claimed")),"AD_CLOSE_IS_NOT_AUTHORITY");
        JSONObject close=row(rows,ad.getString("node_id"));
        need(ad.getString("node_path").equals(close.getString("path"))
                &&GeneralAppCtripAdDismiss.RESOURCE.equals(close.getString("resource"))
                &&"android.widget.ImageView".equals(close.getString("class"))
                &&close.getString("text").isEmpty()&&close.getString("description").isEmpty()
                &&close.getString("hint").isEmpty()&&close.getInt("children")==0,
                "ORIGINAL_AD_CLOSE_NODE");
        return candidate(Role.PRE_FORM,"dismiss_ad","","",close,GeneralAppCtripAdDismiss.LABEL,
                current,clicks,edits,labels,risks);
    }
    private static Plan candidate(Role role,String phase,String field,String literal,JSONObject n,String label,JSONObject current,
            Set<String> clicks,Set<String> edits,Map<String,String> labels,Map<String,String> risks)throws Exception{
        String id=n.getString("id");boolean type=role==Role.TYPE_CITY;
        if(!n.getBoolean("visible")||!n.getBoolean("enabled")||n.getBoolean("password")
                ||n.getInt("window")!=current.getInt("window_id")||label==null||!label.equals(labels.get(id))
                ||!(type?edits:clicks).contains(id)||!action(n,type?2097152:16)
                ||(type?!n.getBoolean("editable"):!"ordinary_local_navigation".equals(risks.get(id))))return null;
        return new Plan(role,phase,field,literal,n,label,current);
    }
    static JSONObject effect(Plan previous,String owner,String pkg,int user,long version,String apk,JSONObject current,
            Set<String> clicks,Set<String> edits,Map<String,String> labels,Map<String,String> risks)throws Exception{
        GeneralAppSearchProposal.Spec spec=GeneralAppSearchProposal.Spec.parse(owner,pkg);source(spec,current);
        JSONArray rows=current.getJSONArray("nodes");int window=current.getInt("window_id");JSONObject proof=null;
        if(previous.role==Role.TYPE_CITY){
            FlightArrivalCityWorkflow.requireSource(current);
            JSONObject title=unique(rows,CtripFlightFields.PREFIX+"city_list_main_title");
            JSONObject input=unique(rows,CtripFlightFields.PREFIX+"et_input");
            String expected="from".equals(previous.field)?"选择出发地":"选择目的地";
            if(title==null||input==null||!expected.equals(title.optString("text"))||!input.optBoolean("visible")
                    ||!input.optBoolean("enabled")||!input.optBoolean("editable")||input.optBoolean("password")
                    ||input.optBoolean("showing_hint_text")||!previous.literal.equals(input.optString("text")))return null;
            for(String key:new String[]{"path","resource","class","hint"})
                if(!previous.originalNode.getString(key).equals(input.optString(key)))return null;
            if(!action(input,2097152)||input.getInt("window")!=window)return null;
            proof=new JSONObject().put("literal_city_text_read_back",true).put("field",previous.field)
                    .put("literal",previous.literal).put("query_node_id",input.getString("id"));
        }else if(previous.role==Role.SELECT_CITY){
            FlightArrivalCityWorkflow.requireSource(current);
            CtripFlightFields.Page page=CtripFlightFields.inspect(rows,window);
            if(!CtripFlightFields.FORM.equals(page.phase)||page.form==null)return null;
            passengers(page.form);String shown="from".equals(previous.field)?page.form.from.text:page.form.to.text;
            if(!previous.literal.equals(shown))return null;
            proof=formValues(page.form).put("selected_city_read_back",true).put("field",previous.field)
                    .put("literal",previous.literal).put("date_verified",false).put("query_accepted",false);
        }else{
            Plan next=inspect(owner,pkg,user,version,apk,current,clicks,edits,labels,risks);if(next==null)return null;
            if(previous.role==Role.OPEN_CITY){
                if(!(next.role==Role.TYPE_CITY||next.role==Role.SELECT_CITY)||!previous.field.equals(next.field)
                        ||!previous.literal.equals(next.literal))return null;
                proof=new JSONObject().put("requested_city_picker_opened",true).put("actual_next_role",next.evidence());
            }else if(previous.role==Role.PRE_FORM){
                if(next.role==Role.PRE_FORM&&previous.phase.equals(next.phase))return null;
                proof=new JSONObject().put("pre_form_navigation_read_back",true).put("actual_next_role",next.evidence());
            }else return null;
        }
        return proof.put("observation_id",current.getString("observation_id")).put("graph_sha256",current.getString("graph_sha256"))
                .put("business_goal_verified",false).put("grants_action_authority",false);
    }
    static JSONObject formValues(CtripFlightFields.Form f)throws Exception{
        passengers(f);return new JSONObject().put("from",f.from.text).put("to",f.to.text).put("displayed_date",f.date.text)
                .put("adults",f.adults.text).put("children",f.children.text).put("infants",f.infants.text)
                .put("trip",f.trip.description).put("cabin",f.economy.description);
    }
    private static void passengers(CtripFlightFields.Form f){
        need(f!=null&&"1成人".equals(f.adults.text)&&"0儿童".equals(f.children.text)&&"0婴儿".equals(f.infants.text)
                &&f.trip.selected&&f.economy.selected,"FIXED_OWNER_PASSENGER_CABIN_TRIP");
    }
    private static void source(GeneralAppSearchProposal.Spec spec,JSONObject current)throws Exception{
        need(spec!=null&&current!=null&&"hepta.general-app-observation.v1".equals(current.optString("schema"))
                &&Boolean.TRUE.equals(current.opt("complete"))&&CtripFlightFields.PACKAGE.equals(current.optString("package"))
                &&current.getInt("display_id")>1&&current.getInt("physical_input_count")==0
                &&spec.ownerSha.equals(current.getString("owner_sha256")),"COMPLETE_SAME_OWNER_SOURCE");
        JSONObject result=current.getJSONObject("flight_result"),request=result.getJSONObject("request");
        need(Boolean.TRUE.equals(result.opt("supported"))&&!result.optBoolean("actual_query_accepted")
                &&spec.from.equals(request.getString("from"))&&spec.to.equals(request.getString("to"))
                &&spec.date.equals(request.getString("departure_date"))&&request.getInt("adults")==1
                &&"one_way".equals(request.getString("trip"))&&"economy".equals(request.getString("cabin"))
                &&Boolean.FALSE.equals(request.opt("booking_or_passenger_selection_authorized"))
                &&Boolean.FALSE.equals(request.opt("order_submission_authorized")),"ORIGINAL_UNSUBMITTED_REQUEST");
        for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256","package",
                "observation_id","graph_sha256","window_set_sha256","display_id","window_id","task_id_android"})
            need(current.get(key).equals(result.get(key)),"ORIGINAL_FLIGHT_RESULT_SCOPE");
    }
    private static JSONObject row(JSONArray rows,String id)throws Exception{
        JSONObject found=null;for(int i=0;i<rows.length();i++){JSONObject n=rows.getJSONObject(i);
            if(id.equals(n.getString("id"))){need(found==null,"DUPLICATE_NODE");found=n;}}
        need(found!=null,"MISSING_NODE");return found;
    }
    private static JSONObject unique(JSONArray rows,String resource)throws Exception{
        JSONObject found=null;for(int i=0;i<rows.length();i++){JSONObject n=rows.getJSONObject(i);
            if(resource.equals(n.getString("resource"))){if(found!=null)return null;found=n;}}
        return found;
    }
    private static boolean action(JSONObject n,int value)throws Exception{
        JSONArray a=n.getJSONArray("actions");for(int i=0;i<a.length();i++)if(a.getInt(i)==value)return true;return false;
    }
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("HCSN_FLIGHT_ROUTE_"+why);}
}
