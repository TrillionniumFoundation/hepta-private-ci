package org.trillionnium.hepta.local;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/**
 * Recognition of the observed JD search recommendation plus a passive side note.
 * This produces a label only. Installation identity, owner grammar, current graph,
 * input policy and final target validation remain in their existing producers.
 * No node, action list, fingerprint or serialized observation is rewritten.
 */
final class GeneralAppJdHomeSupplement {
    private GeneralAppJdHomeSupplement() {}

    /** Called only at the original ambiguous-child-label return. */
    static String ambiguousLabel(GeneralAppObservation.Node region,
                                 Map<String,GeneralAppObservation.Node> live) {
        try {
            if(region==null||live==null||live.get(region.id)!=region||region.children!=2
                    ||live.size()>512||!region.text.isEmpty()||!region.description.isEmpty()
                    ||!region.hint.isEmpty()) return "";
            GeneralAppObservation.Node row=live.get(region.parent);
            GeneralAppObservation.Node bar=row==null?null:live.get(row.parent);
            if(bar==null||!"com.jingdong.app.mall:id/bwe".equals(bar.resource)) return "";
            Map<String,JSONObject> nodes=new LinkedHashMap<>();
            for(Map.Entry<String,GeneralAppObservation.Node> e:live.entrySet()) {
                GeneralAppObservation.Node n=e.getValue();
                if(n==null||!e.getKey().equals(n.id)) return "";
                JSONObject j=n.json();
                if(!j.toString().equals(n.fingerprint)||nodes.put(n.id,j)!=null) return "";
            }
            String text=twoTextLayout(nodes,nodes.get(region.id),region.window);
            return text==null?"":text;
        } catch(Exception invalid) { return ""; }
    }

    /** The legacy one-child path remains unchanged in the original parser. */
    static boolean textChildren(Map<String,JSONObject> nodes,JSONObject region,int window) {
        try {
            int count=region.getInt("children");
            return count==1||(count==2&&twoTextLayout(nodes,region,window)!=null);
        } catch(Exception invalid) { return false; }
    }

    private static String twoTextLayout(Map<String,JSONObject> nodes,
                                         JSONObject region,int window)throws Exception {
        if(nodes==null||region==null||nodes.size()==0||nodes.size()>512||window<0
                ||nodes.get(region.getString("id"))!=region||region.getInt("children")!=2)
            return null;
        Set<String> paths=new HashSet<>();
        for(Map.Entry<String,JSONObject> e:nodes.entrySet()) {
            JSONObject n=e.getValue();
            if(n==null||!e.getKey().equals(n.getString("id"))
                    ||!n.getString("id").matches("n[0-9]{1,5}")
                    ||!paths.add(n.getString("path"))||n.getInt("window")!=window
                    ||n.getBoolean("editable")||n.getBoolean("password")) return null;
        }
        JSONObject row=nodes.get(region.getString("parent"));
        JSONObject bar=row==null?null:nodes.get(row.getString("parent"));
        JSONObject root=bar==null?null:nodes.get(bar.getString("parent"));
        if(!plain(root,window)||!"android.widget.FrameLayout".equals(root.getString("class"))
                ||!plain(bar,window)||!"android.widget.RelativeLayout".equals(bar.getString("class"))
                ||!"com.jingdong.app.mall:id/bwe".equals(bar.getString("resource"))
                ||!"搜索栏".equals(bar.getString("description"))||bar.getBoolean("clickable")
                ||!bar.getString("text").isEmpty()||!bar.getString("hint").isEmpty()
                ||bar.getInt("children")!=1||!inside(root,bar)
                ||!group(row,window,4)||!group(region,window,2)
                ||child(nodes,bar,0)!=row||child(nodes,row,1)!=region) return null;
        JSONObject selectedHome=null;
        int bars=0;
        for(JSONObject n:nodes.values()) {
            if("com.jingdong.app.mall:id/bwe".equals(n.getString("resource"))) bars++;
            if("android.view.View".equals(n.getString("class"))
                    &&"首页".equals(n.getString("description"))&&n.getBoolean("selected")) {
                if(selectedHome!=null||!plain(n,window)||!n.getBoolean("clickable")
                        ||!action(n,16)||!root.getString("id").equals(n.getString("parent"))
                        ||!inside(root,n)) return null;
                selectedHome=n;
            }
        }
        if(bars!=1||selectedHome==null) return null;
        JSONObject scan=child(nodes,row,0),camera=child(nodes,row,2),search=child(nodes,row,3);
        if(!button(scan,window,"扫啊扫",0)||!button(camera,window,"拍照购",0)
                ||!button(search,window,"搜索",1)) return null;
        JSONObject searchText=child(nodes,search,0);
        if(!leaf(searchText,window)||!"搜索".equals(searchText.getString("text"))
                ||!searchText.getString("description").isEmpty()
                ||!searchText.getString("hint").isEmpty()) return null;
        JSONObject primary=child(nodes,region,0),supplement=child(nodes,region,1);
        if(!passiveText(primary,window)||!passiveText(supplement,window)
                ||!primary.getString("text").equals(primary.getString("description"))
                ||!supplement.getString("description").isEmpty()
                ||!primary.getString("hint").isEmpty()||!supplement.getString("hint").isEmpty()
                ||primary.getString("text").equals(supplement.getString("text"))
                ||!noDescendants(nodes,primary)||!noDescendants(nodes,supplement)) return null;
        JSONArray p=primary.getJSONArray("bounds"),s=supplement.getJSONArray("bounds");
        if(p.getInt(2)>s.getInt(0)||s.getInt(1)<p.getInt(1)||s.getInt(3)>p.getInt(3)
                ||region.getJSONArray("bounds").getInt(2)>camera.getJSONArray("bounds").getInt(0)
                ||region.getJSONArray("bounds").getInt(2)>search.getJSONArray("bounds").getInt(0)
                ||scan.getJSONArray("bounds").getInt(2)>region.getJSONArray("bounds").getInt(0))
            return null;
        return primary.getString("text");
    }

    private static boolean plain(JSONObject n,int window)throws Exception {
        if(n==null||n.getInt("window")!=window||!n.getBoolean("visible")||!n.getBoolean("enabled")
                ||n.getBoolean("editable")||n.getBoolean("password")||n.getBoolean("scrollable")
                ||n.getBoolean("checkable")||n.getBoolean("checked")||n.getBoolean("showing_hint_text"))
            return false;
        JSONArray b=n.getJSONArray("bounds");
        return b.length()==4&&b.getInt(0)>=0&&b.getInt(1)>=0
                &&b.getInt(2)>b.getInt(0)&&b.getInt(3)>b.getInt(1);
    }
    private static boolean group(JSONObject n,int window,int children)throws Exception {
        return plain(n,window)&&"android.view.ViewGroup".equals(n.getString("class"))
                &&n.getBoolean("clickable")&&action(n,16)&&n.getInt("children")==children
                &&empty(n,"text","description","hint","resource");
    }
    private static boolean button(JSONObject n,int window,String description,int children)throws Exception {
        return plain(n,window)&&"android.widget.Button".equals(n.getString("class"))
                &&description.equals(n.getString("description"))&&n.getBoolean("clickable")
                &&action(n,16)&&n.getInt("children")==children&&empty(n,"text","hint","resource");
    }
    private static boolean leaf(JSONObject n,int window)throws Exception {
        return plain(n,window)&&"android.widget.TextView".equals(n.getString("class"))
                &&!n.getBoolean("clickable")&&n.getInt("children")==0&&n.getString("resource").isEmpty();
    }
    private static boolean passiveText(JSONObject n,int window)throws Exception {
        if(!leaf(n,window)||n.getBoolean("heading")||n.getBoolean("collection")
                ||n.getBoolean("focused")||n.getBoolean("selected")||!validText(n.getString("text")))
            return false;
        JSONArray actions=n.getJSONArray("actions");Set<Integer> seen=new HashSet<>();
        if(actions.length()>8) return false;
        for(int i=0;i<actions.length();i++) {
            int a=actions.getInt(i);
            if(!seen.add(a)||(a!=1&&a!=4&&a!=8&&a!=64&&a!=256&&a!=512&&a!=131072&&a!=16908342))
                return false;
        }
        return true;
    }
    private static boolean validText(String s) {
        if(s.isEmpty()||s.length()>128) return false;
        for(int i=0;i<s.length();) {
            int c=s.codePointAt(i);i+=Character.charCount(c);
            if(Character.isISOControl(c)||Character.getType(c)==Character.FORMAT) return false;
        }
        return true;
    }
    private static boolean empty(JSONObject n,String... keys)throws Exception {
        for(String key:keys) if(!n.getString(key).isEmpty()) return false;
        return true;
    }
    private static boolean action(JSONObject n,int action)throws Exception {
        JSONArray a=n.getJSONArray("actions");
        for(int i=0;i<a.length();i++) if(a.getInt(i)==action) return true;
        return false;
    }
    private static JSONObject child(Map<String,JSONObject> nodes,JSONObject parent,int index)throws Exception {
        if(parent==null) return null;
        String id=parent.getString("id"),path=parent.getString("path")+"/"+index;
        JSONObject found=null;int count=0;
        for(JSONObject n:nodes.values()) if(id.equals(n.getString("parent"))) {
            count++;
            if(path.equals(n.getString("path"))) {if(found!=null)return null;found=n;}
        }
        return count==parent.getInt("children")&&found!=null&&inside(parent,found)?found:null;
    }
    private static boolean noDescendants(Map<String,JSONObject> nodes,JSONObject leaf)throws Exception {
        String prefix=leaf.getString("path")+"/",id=leaf.getString("id");
        for(JSONObject n:nodes.values())
            if(n.getString("path").startsWith(prefix)||id.equals(n.getString("parent"))) return false;
        return true;
    }
    private static boolean inside(JSONObject outer,JSONObject inner)throws Exception {
        JSONArray a=outer.getJSONArray("bounds"),b=inner.getJSONArray("bounds");
        return a.length()==4&&b.length()==4&&a.getInt(0)<=b.getInt(0)&&a.getInt(1)<=b.getInt(1)
                &&a.getInt(2)>=b.getInt(2)&&a.getInt(3)>=b.getInt(3);
    }
}
