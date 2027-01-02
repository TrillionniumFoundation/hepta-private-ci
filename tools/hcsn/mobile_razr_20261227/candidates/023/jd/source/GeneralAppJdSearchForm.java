package org.trillionnium.hepta.local;

import java.util.LinkedHashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Data-only recognition of the observed JD 103168 search header on the exact
 * qualified installation. It never selects an auxiliary control, issues input,
 * reserves a claim, renews a proof or asserts a search result.
 *
 * Callers retain the original live owned-scope, literal readback, ordinary-search
 * button policy, current-frame and one-use typed dispatch checks. For any other
 * installation the original form-control rule is unchanged.
 */
final class GeneralAppJdSearchForm {
    private static final String PACKAGE="com.jingdong.app.mall";
    private static final String TARGET="efee4bb51b28aa83273cc1d26fee90e61d25350316678345be780148a9888745";
    private static final String PREFIX="com.jd.lib.search.feature:id/";
    private static final int[] CONTAINER_ACTIONS={4,8,64,16908342};
    private static final int[] BUTTON_ACTIONS={1,4,8,16,64,256,512,131072,16908342};
    private static final int[] QUERY_ACTIONS={2,4,8,16,32,64,256,512,131072,2097152,16908342,16908372};
    private GeneralAppJdSearchForm(){}

    static boolean controlsAllowed(JSONObject observation,String queryId,String submitId,
            String literal,boolean originalOnlyQuery){
        try{
            // This adapter grants no extension outside the exact observed target.
            if(!TARGET.equals(string(observation,"target_sha256")))return originalOnlyQuery;
            return observedHeader(observation,queryId,submitId,literal);
        }catch(Exception invalid){return false;}
    }

    static boolean observedHeader(JSONObject observation,String queryId,String submitId,String literal){
        try{
            need("hepta.general-app-observation.v1".equals(string(observation,"schema")));
            need(PACKAGE.equals(string(observation,"package"))&&TARGET.equals(string(observation,"target_sha256")));
            need(bool(observation,"complete")&&number(observation,"display_id")>1
                    &&number(observation,"window_id")>0&&number(observation,"task_id_android")>0
                    &&number(observation,"physical_input_count")==0);
            need(literal!=null&&!literal.isEmpty()&&literal.length()<=80&&literal.indexOf('\0')<0
                    &&literal.indexOf('\n')<0&&literal.indexOf('\r')<0);
            need(queryId!=null&&submitId!=null&&!queryId.equals(submitId));
            Map<String,JSONObject> nodes=rows(observation);
            JSONObject query=nodes.get(queryId),submit=nodes.get(submitId);
            need(query!=null&&submit!=null);
            JSONObject group=nodes.get(string(query,"parent")),root=nodes.get(string(group,"parent"));
            need(group!=null&&root!=null&&string(group,"id").equals(string(submit,"parent")));
            need("0".equals(string(root,"path"))&&string(root,"parent").isEmpty()
                    &&"android.widget.FrameLayout".equals(string(root,"class")));
            need("0/1".equals(string(group,"path"))&&PREFIX.concat("nu").equals(string(group,"resource")));
            shape(group,"android.widget.LinearLayout","","",false,false,false,4,CONTAINER_ACTIONS);
            need(inside(root,group));

            JSONObject clear=null,photo=null;
            int descendants=0;
            for(JSONObject node:nodes.values()){
                String path=string(node,"path");
                if(path.startsWith("0/1/")){
                    descendants++;
                    need(string(node,"parent").equals(string(group,"id")));
                    if("0/1/1".equals(path))clear=node;
                    else if("0/1/2".equals(path))photo=node;
                    else need(node==query&&"0/1/0".equals(path)||node==submit&&"0/1/3".equals(path));
                }
            }
            need(descendants==4&&clear!=null&&photo!=null);
            need("0/1/0".equals(string(query,"path"))&&PREFIX.concat("oq").equals(string(query,"resource")));
            shape(query,"",literal,"搜索框,"+literal,true,true,true,0,QUERY_ACTIONS);
            need(PREFIX.concat("nw").equals(string(clear,"resource")));
            shape(clear,"android.widget.ImageView","","清除",true,false,false,0,BUTTON_ACTIONS);
            need(PREFIX.concat("ox").equals(string(photo,"resource")));
            shape(photo,"android.widget.ImageView","","拍照购",true,false,false,0,BUTTON_ACTIONS);
            need("0/1/3".equals(string(submit,"path"))&&PREFIX.concat("nv").equals(string(submit,"resource")));
            shape(submit,"android.widget.Button","搜索","",true,false,false,0,BUTTON_ACTIONS);
            JSONObject policy=observation.getJSONObject("action_policy");
            need("ordinary_local_navigation".equals(string(policy,submitId))
                    &&"ordinary_local_navigation".equals(string(policy,string(clear,"id")))
                    &&"human_confirmation_required".equals(string(policy,string(photo,"id")))
                    &&"human_confirmation_required".equals(string(policy,queryId)));
            need(offered(observation.getJSONArray("editable_nodes"),queryId)
                    &&offered(observation.getJSONArray("click_nodes"),submitId));
            for(JSONObject node:new JSONObject[]{query,clear,photo,submit})need(inside(group,node));
            need(leftToRight(query,clear)&&leftToRight(clear,photo)&&leftToRight(photo,submit));
            JSONObject auth=observation.getJSONObject("ordinary_authentication_surface_restriction");
            need("hepta.ordinary-authentication-surface-restriction.v1".equals(string(auth,"schema"))
                    &&!bool(auth,"authentication_page")&&number(auth,"profile_user_id")==10);
            for(String key:new String[]{"task_id","generation","owner_sha256","authorization_sha256","target_sha256",
                    "package","graph_sha256","window_set_sha256"})
                need(string(observation,key).equals(string(auth,key)));
            for(String key:new String[]{"display_id","window_id","task_id_android"})
                need(number(observation,key)==number(auth,key));
            return true;
        }catch(Exception invalid){return false;}
    }

    private static Map<String,JSONObject> rows(JSONObject observation)throws Exception{
        JSONArray list=observation.getJSONArray("nodes");
        need(list.length()>0&&list.length()<=512);
        Map<String,JSONObject> rows=new LinkedHashMap<>();
        Set<String> paths=new HashSet<>();
        for(int i=0;i<list.length();i++){
            JSONObject row=list.getJSONObject(i);
            String id=string(row,"id"),path=string(row,"path");
            need(id.matches("n[1-9][0-9]{0,4}")&&path.matches("0(?:/[0-9]+)*")
                    &&rows.put(id,row)==null&&paths.add(path)
                    &&number(row,"window")==number(observation,"window_id"));
        }
        for(JSONObject row:rows.values()){
            String path=string(row,"path"),parentId=string(row,"parent");
            if("0".equals(path))need(parentId.isEmpty());
            else{
                JSONObject parent=rows.get(parentId);int at=path.lastIndexOf('/');
                need(parent!=null&&at>0&&path.substring(0,at).equals(string(parent,"path")));
            }
        }
        return rows;
    }
    private static void shape(JSONObject node,String cls,String text,String description,
            boolean clickable,boolean editable,boolean focused,int children,int[] actions)throws Exception{
        need(node!=null&&string(node,"class").equals(cls)&&string(node,"text").equals(text)
                &&string(node,"description").equals(description)&&string(node,"hint").isEmpty()
                &&bool(node,"visible")&&bool(node,"enabled")&&!bool(node,"password")
                &&bool(node,"clickable")==clickable&&bool(node,"editable")==editable
                &&bool(node,"focused")==focused&&number(node,"children")==children);
        for(String key:new String[]{"showing_hint_text","scrollable","heading","collection","selected","checkable","checked"})
            need(!bool(node,key));
        JSONArray actual=node.getJSONArray("actions");need(actual.length()==actions.length);
        Set<Long> offered=new HashSet<>();
        for(int i=0;i<actual.length();i++){Object v=actual.get(i);need(v instanceof Integer||v instanceof Long);need(offered.add(((Number)v).longValue()));}
        for(int action:actions)need(offered.contains((long)action));
        bounds(node);
    }
    private static long[] bounds(JSONObject node)throws Exception{
        JSONArray a=node.getJSONArray("bounds");need(a.length()==4);long[] b=new long[4];
        for(int i=0;i<4;i++){Object v=a.get(i);need(v instanceof Integer||v instanceof Long);b[i]=((Number)v).longValue();}
        need(b[0]>=0&&b[1]>=0&&b[2]>b[0]&&b[3]>b[1]);return b;
    }
    private static boolean inside(JSONObject parent,JSONObject child)throws Exception{
        long[] a=bounds(parent),b=bounds(child);return a[0]<=b[0]&&a[1]<=b[1]&&a[2]>=b[2]&&a[3]>=b[3];
    }
    private static boolean leftToRight(JSONObject left,JSONObject right)throws Exception{
        long[] a=bounds(left),b=bounds(right);return a[2]<=b[0]&&Math.max(a[1],b[1])<Math.min(a[3],b[3]);
    }
    private static boolean offered(JSONArray list,String id)throws Exception{
        int found=0;for(int i=0;i<list.length();i++)if(id.equals(list.getString(i)))found++;return found==1;
    }
    private static String string(JSONObject o,String k)throws Exception{Object v=o.get(k);need(v instanceof String);return (String)v;}
    private static long number(JSONObject o,String k)throws Exception{Object v=o.get(k);need(v instanceof Integer||v instanceof Long);return ((Number)v).longValue();}
    private static boolean bool(JSONObject o,String k)throws Exception{Object v=o.get(k);need(v instanceof Boolean);return (Boolean)v;}
    private static void need(boolean ok){if(!ok)throw new IllegalArgumentException("JD_OBSERVED_SEARCH_HEADER_MISMATCH");}
}
