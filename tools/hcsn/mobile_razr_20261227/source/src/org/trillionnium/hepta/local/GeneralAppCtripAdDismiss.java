package org.trillionnium.hepta.local;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.background.ProfileInstallation;
import org.trillionnium.hepta.background.ProfileTarget;
import org.trillionnium.hepta.background.WindowOwnership;

/** One observed, pinned Ctrip SDK advertisement layout. This derives an AX
 * navigation label only. Model selection and the ordinary complete fresh-graph,
 * owner, task, lease and one-use action claim remain required by the caller.
 * No parent click, coordinate action, consent or business proof is introduced. */
final class GeneralAppCtripAdDismiss {
    static final String RESOURCE="ctrip.android.view:id/sdk_dis_ad_close";
    static final String LABEL="关闭广告";
    static final long VERSION=1779L;
    static final String BASE_SHA="666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa";
    static final String SIGNER_SHA="8155dc0644fed517e8ef6bef9718c363d0eb3eb2c22c06455044d88268bdcf0a";
    private GeneralAppCtripAdDismiss(){}

    static Match inspect(String owner,ProfileInstallation target,String generation,
            int display,int window,int task,WindowOwnership before,WindowOwnership after,
            JSONArray windows,JSONArray nodes,String graphSha,long now){
        try{return exact(owner,target,generation,display,window,task,before,after,windows,nodes,graphSha,now);}
        catch(Exception unsupported){return null;} // no permit or input on unknown/malformed layout
    }
    private static Match exact(String owner,ProfileInstallation target,String generation,
            int display,int window,int task,WindowOwnership before,WindowOwnership after,
            JSONArray windows,JSONArray nodes,String graphSha,long now)throws Exception{
        require(target instanceof ProfileTarget&&ProfileTarget.CTRIP.equals(target.packageName)
                &&target.profile.userId==10&&target.fullUid/100000==10
                &&target.versionCode==VERSION
                &&"ctrip.android.view/ctrip.business.splash.CtripSplashActivity".equals(target.component)
                &&target.apkHashes.size()==1&&BASE_SHA.equals(target.apkHashes.get("base"))
                &&target.signerSha256.size()==1&&target.signerSha256.contains(SIGNER_SHA)
                &&GeneralAppFlightResult.Spec.parse(owner).supported());
        require(display>1&&window>=0&&task>0&&graphSha!=null&&graphSha.matches("[0-9a-f]{64}")
                &&before!=null&&after!=null&&windows!=null&&windows.length()==1&&nodes!=null&&nodes.length()==8);
        after.requireMatches(target,generation,display,window,task,now);
        require(target.sha256.equals(before.targetSha256)&&generation.equals(before.generation)
                &&before.displayId==display&&before.windowId==window&&before.taskId==task
                &&before.userId==10&&before.userSerial==target.profile.serial&&before.fullUid==target.fullUid
                &&before.parentTaskId==after.parentTaskId&&before.taskTokenId.equals(after.taskTokenId)
                &&before.observedElapsedMs<=after.observedElapsedMs&&!before.proofId.equals(after.proofId));
        GeneralAppWindowSet checked=GeneralAppWindowSet.checked(windows,display,target.packageName);
        require(checked.selectedId==window&&checked.task==task);
        Map<String,JSONObject> paths=new HashMap<>();Set<String> ids=new TreeSet<>();
        for(int i=0;i<nodes.length();i++){
            JSONObject n=nodes.getJSONObject(i);String id=n.getString("id"),path=n.getString("path");
            require(id.matches("n[1-9][0-9]*")&&ids.add(id)&&paths.put(path,n)==null
                    &&n.getInt("window")==window&&yes(n,"visible")&&yes(n,"enabled"));
            for(String field:new String[]{"editable","password","scrollable","heading","collection","focused","selected","checkable","checked","showing_hint_text"})
                require(no(n,field));
            bounds(n);
        }
        String[] p={"0","0/0","0/0/0","0/0/1","0/0/1/0","0/0/1/0/0","0/0/1/0/1","0/0/1/0/1/0"};
        String[] c={"android.widget.FrameLayout","android.widget.RelativeLayout","android.widget.ImageView",
                "androidx.viewpager.widget.ViewPager","android.widget.RelativeLayout","android.widget.ImageView",
                "android.widget.FrameLayout","android.widget.TextView"};
        int[] count={1,2,0,1,2,0,1,0};
        for(int i=0;i<p.length;i++){
            JSONObject n=paths.get(p[i]);require(n!=null&&c[i].equals(n.getString("class"))&&n.getInt("children")==count[i]);
            String parent=i==0?"":paths.get(p[i].substring(0,p[i].lastIndexOf('/'))).getString("id");
            require(parent.equals(n.getString("parent"))&&(i==1||i==2?yes(n,"clickable"):no(n,"clickable")));
            require((i==2?RESOURCE:"").equals(n.getString("resource"))
                    &&(i==7?advertisementCopy(n.getString("text")):"".equals(n.getString("text")))
                    &&(i==5?"广告素材":"").equals(n.getString("description"))&&"".equals(n.getString("hint")));
            int[] actions=i==1||i==2?new int[]{1,4,8,16,64,16908342}:
                    i==3?new int[]{1,4,8,64,16908342}:
                    i==5||i==7?new int[]{4,8,64,256,512,131072,16908342}:new int[]{4,8,64,16908342};
            exactActions(n,actions);
            if(i>0)require(contains(paths.get(p[i].substring(0,p[i].lastIndexOf('/'))),n));
        }
        JSONObject root=paths.get(p[0]),parent=paths.get(p[1]),close=paths.get(p[2]),pager=paths.get(p[3]);
        require(equalBounds(root,parent)&&bounds(close)[3]<=bounds(pager)[1]
                &&equalBounds(pager,paths.get(p[4]))&&equalBounds(pager,paths.get(p[5]))
                &&equalBounds(paths.get(p[6]),paths.get(p[7])));
        return new Match(close,target,generation,display,window,task,graphSha);
    }
    // The advertisement CTA is inert sibling content. It never names the close
    // role and is never offered as an action. Keep the independent, empty-label
    // close resource and every original layout/ownership check unchanged.
    private static boolean advertisementCopy(String text){
        return text!=null&&!text.isEmpty()&&text.length()<=256;
    }
    private static boolean yes(JSONObject n,String key)throws org.json.JSONException{return Boolean.TRUE.equals(n.get(key));}
    private static boolean no(JSONObject n,String key)throws org.json.JSONException{return Boolean.FALSE.equals(n.get(key));}
    private static int[] bounds(JSONObject n)throws org.json.JSONException{
        JSONArray b=n.getJSONArray("bounds");require(b.length()==4);
        int[] v={b.getInt(0),b.getInt(1),b.getInt(2),b.getInt(3)};
        require(v[0]>=0&&v[1]>=0&&v[2]>v[0]&&v[3]>v[1]&&v[2]<=16384&&v[3]<=16384);return v;
    }
    private static boolean contains(JSONObject a,JSONObject b)throws org.json.JSONException{
        int[] p=bounds(a),q=bounds(b);return q[0]>=p[0]&&q[1]>=p[1]&&q[2]<=p[2]&&q[3]<=p[3];
    }
    private static boolean equalBounds(JSONObject a,JSONObject b)throws org.json.JSONException{return java.util.Arrays.equals(bounds(a),bounds(b));}
    private static void exactActions(JSONObject n,int[] expected)throws org.json.JSONException{
        JSONArray a=n.getJSONArray("actions");require(a.length()==expected.length);Set<Integer> ids=new TreeSet<>();
        for(int i=0;i<a.length();i++)require(ids.add(a.getInt(i)));
        for(int id:expected)require(ids.contains(id));
    }
    private static void require(boolean value){if(!value)throw new IllegalArgumentException("CTRIP_AD_LAYOUT_NOT_EXACT");}

    static final class Match {
        final String nodeId,nodePath,graphSha,generation,targetSha,apkSetSha;
        final int display,window,task,uid;
        private Match(JSONObject close,ProfileInstallation target,String generation,int display,int window,int task,String graphSha)throws org.json.JSONException{
            nodeId=close.getString("id");nodePath=close.getString("path");this.graphSha=graphSha;
            this.generation=generation;targetSha=target.sha256;apkSetSha=target.apkSetSha256;
            this.display=display;this.window=window;this.task=task;uid=target.fullUid;
        }
        boolean isClick(String id,String action){return nodeId.equals(id)&&"click".equals(action);}
        GeneralAppActionPolicy.Verdict policy(String id,String action,GeneralAppActionPolicy.Verdict ordinary){
            return isClick(id,action)&&ordinary==GeneralAppActionPolicy.Verdict.CONFIRM
                    ?GeneralAppActionPolicy.Verdict.ALLOW:ordinary;
        }
        String label(String id,String ordinary){return nodeId.equals(id)?LABEL:ordinary;}
        boolean same(Match other){return other!=null&&nodeId.equals(other.nodeId)&&nodePath.equals(other.nodePath)
                &&graphSha.equals(other.graphSha)&&generation.equals(other.generation)&&targetSha.equals(other.targetSha)
                &&display==other.display&&window==other.window&&task==other.task&&uid==other.uid;}
        JSONObject evidence()throws org.json.JSONException{
            return new JSONObject().put("schema","hepta.general-ctrip-ad-dismiss.v1")
                    .put("role","dismiss_ad").put("node_id",nodeId).put("node_path",nodePath)
                    .put("resource",RESOURCE).put("derived_label",LABEL).put("source","exact_pinned_sdk_ad_parent_and_sibling_layout")
                    .put("target_sha256",targetSha).put("apk_set_sha256",apkSetSha).put("version_code",VERSION)
                    .put("generation",generation).put("display_id",display).put("window_id",window)
                    .put("task_id_android",task).put("target_uid",uid).put("graph_sha256",graphSha)
                    .put("complete_graph_equality_required",true).put("model_selection_required",true)
                    .put("automatic_dispatch",false).put("grants_action_authority",false)
                    .put("business_success_claimed",false);
        }
    }
}
