package org.trillionnium.hepta.background;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Read-only selected-target scope. No task, input, launch or cleanup capability.
 * A foreign physical task is exempted only after independent live TaskInfo and
 * complete Recents user/UID/component/task/parent/display facts agree. Legacy
 * unscoped Snapshot entry points retain their dedicated-user policy. */
final class ProfileTargetForeground {
    private static final Pattern ACTIVITY=Pattern.compile("ActivityRecord\\{([0-9a-f]+) u(0|[1-9][0-9]*) ([A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+) t([1-9][0-9]*)(?: f\\})?(?: isExiting)?\\}");
    private ProfileTargetForeground(){}
    private static void need(boolean ok,String code){if(!ok)throw new IllegalArgumentException(code);}
    private static int number(String value){try{return Integer.parseInt(value);}catch(NumberFormatException e){throw new IllegalArgumentException("TARGET_FOREGROUND_INTEGER",e);}}
    static String component(String value){
        need(value!=null&&value.matches("[A-Za-z0-9_.$]+/[A-Za-z0-9_.$]+"),"TARGET_FOREGROUND_COMPONENT");
        int i=value.indexOf('/');String p=value.substring(0,i),c=value.substring(i+1);return p+"/"+(c.startsWith(".")?p+c:c);
    }
    private static String pkg(String value){return component(value).split("/",2)[0];}
    private static boolean targetText(String text,ProfileInstallation target){
        return text!=null&&(Pattern.compile("(?<![A-Za-z0-9_.])"+Pattern.quote(target.packageName)+"(?=$|[^A-Za-z0-9_.])").matcher(text).find()
                ||Pattern.compile("(?<![0-9])"+target.fullUid+"(?=$|[^0-9])").matcher(text).find()
                ||Pattern.compile("(?<![A-Za-z0-9])u"+target.profile.userId+"a"+(target.fullUid%100000-10000)+"(?=$|[^A-Za-z0-9])").matcher(text).find());
    }
    static final class Activity {
        final String token,component;final int user,task;
        Activity(String token,int user,String component,int task){this.token=token;this.user=user;this.component=component(component);this.task=task;}
        String key(){return token+"|"+user+"|"+component+"|"+task;}
    }
    static List<Activity> activities(PublicOwnGroupPhysicalFence.RecentRecord row){
        String value=row.activityRecords;need(value!=null&&value.startsWith("[")&&value.endsWith("]"),"TARGET_FOREGROUND_ACTIVITY_LIST");
        if(value.contains("TaskFragment")){
            need(row.fragmentProof!=null,"TARGET_FOREGROUND_FRAGMENT_PROOF_REQUIRED");
            return row.fragmentProof.activities(row);
        }
        String body=value.substring(1,value.length()-1);List<Activity> out=new ArrayList<Activity>();Set<String> tokens=new HashSet<String>();
        if(body.isEmpty())return Collections.unmodifiableList(out);
        int position=0;Matcher scan=ACTIVITY.matcher(body);
        while(scan.find()){
            need(scan.start()==position&&out.size()<ProfileTaskPolicy.MAX_LEAVES,"TARGET_FOREGROUND_ACTIVITY_LIST");
            Activity a=new Activity(scan.group(1),number(scan.group(2)),scan.group(3),number(scan.group(4)));
            need(a.user==row.user&&a.task==row.task&&tokens.add(a.token),"TARGET_FOREGROUND_ACTIVITY_IDENTITY");out.add(a);
            position=scan.end();if(position<body.length()){need(body.startsWith(", ",position)&&position+2<body.length(),"TARGET_FOREGROUND_ACTIVITY_LIST");position+=2;}
        }
        need(!out.isEmpty()&&position==body.length(),"TARGET_FOREGROUND_ACTIVITY_LIST");return Collections.unmodifiableList(out);
    }
    /** Recents alone never grants a live-task exception. It supplies complete
     * identity facts to the separate live joins below and the history reader. */
    static boolean foreignIdentity(PublicOwnGroupPhysicalFence.RecentRecord row,ProfileInstallation target){
        if(row==null||target==null||row.user!=target.profile.userId||row.uid==target.fullUid)return false;
        if(row.uid/100000!=row.user||row.uid%100000<10000||row.uid%100000>=90000
                ||row.task<=0||row.root<=0||row.token==null||!row.token.matches("[0-9a-f]+")
                ||row.base==null||row.activity==null||"null".equals(row.base)||"null".equals(row.activity)
                ||row.affinity==null||!row.affinity.startsWith(row.uid+":")||row.affinity.length()<String.valueOf(row.uid).length()+2
                ||targetText(row.label+"\n"+row.rawBody,target))return false;
        String packageName=pkg(row.base);if(!packageName.equals(pkg(row.activity)))return false;
        for(Activity a:activities(row))if(!packageName.equals(pkg(a.component)))return false;
        return true;
    }
    static boolean foreignPhysical(PublicOwnGroupPhysicalFence.RecentRecord row,ProfileInstallation target){
        return foreignIdentity(row,target)&&(row.display==0||row.display==1)
                &&(!row.visible||row.hasTask==!activities(row).isEmpty());
    }
    static boolean foreignDormant(PublicOwnGroupPhysicalFence.RecentRecord row,ProfileInstallation target){
        return foreignIdentity(row,target)&&activities(row).isEmpty()&&(!row.visible||!row.hasTask);
    }
    static boolean matchesName(String name,PublicOwnGroupPhysicalFence.RecentRecord row){
        if(name==null)return false;
        if(!name.contains("/"))return name.equals(pkg(row.base));
        String actual=component(name);if(actual.equals(row.base)||actual.equals(row.activity))return true;
        for(Activity a:activities(row))if(a.component.equals(actual))return true;return false;
    }
    static final class Scope {
        final ProfileInstallation target;final String recentsSha;final Set<Integer> foreignPhysicalIds;
        private final java.util.Map<Integer,List<?>> physicalIdentities;
        private final java.util.Map<Integer,PublicOwnGroupPhysicalFence.RecentRecord> physicalRecords;
        private Scope(ProfileInstallation target,String sha,Set<Integer> ids,java.util.Map<Integer,List<?>> identities,
                java.util.Map<Integer,PublicOwnGroupPhysicalFence.RecentRecord> records){
            this.target=target;recentsSha=sha;foreignPhysicalIds=Collections.unmodifiableSet(ids);
            physicalIdentities=Collections.unmodifiableMap(identities);
            physicalRecords=Collections.unmodifiableMap(new java.util.LinkedHashMap<Integer,PublicOwnGroupPhysicalFence.RecentRecord>(records));
        }
        boolean exempts(ProfileInstallation current,int id){need(current!=null&&target.same(current),"TARGET_FOREGROUND_SCOPE_CHANGED");return foreignPhysicalIds.contains(id);}
        List<?> identity(int id){List<?> value=physicalIdentities.get(id);need(value!=null,"TARGET_FOREGROUND_IDENTITY_MISSING");return value;}
        // Only records joined to the complete current TaskInfo census enter this
        // map. Structural containers without a real Recents row have no record.
        PublicOwnGroupPhysicalFence.RecentRecord record(int id){return physicalRecords.get(id);}
    }
    private static List<?> identity(PublicOwnGroupPhysicalFence.RecentRecord row){
        return Collections.unmodifiableList(java.util.Arrays.asList("actual_recent_identity",row.task,row.token,row.user,row.uid,row.root,row.display,pkg(row.base)));
    }
    static Scope scope(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,String raw)throws Exception{
        need(live!=null&&target!=null&&target.profile.userId==10,"TARGET_FOREGROUND_SCOPE_REQUIRED");
        return scope(live,target,PublicOwnGroupPhysicalFence.inspectHistoryCandidates(raw));
    }
    static Scope scope(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,
            PublicOwnGroupPhysicalFence.RecentCensus census)throws Exception{
        return scope(live,target,census,null);
    }
    static Scope locationScope(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,
            PublicOwnGroupPhysicalFence.RecentCensus census,ProfileTaskFragments.LocationProjection projection)throws Exception{
        need(projection!=null,"TARGET_LOCATION_PROJECTION_REQUIRED");projection.require(live,target,census);
        return scope(live,target,census,projection);
    }
    private static Scope scope(ProfileTaskPolicy.Snapshot live,ProfileInstallation target,
            PublicOwnGroupPhysicalFence.RecentCensus census,ProfileTaskFragments.LocationProjection projection)throws Exception{
        need(live!=null&&target!=null&&target.profile.userId==10&&census!=null,"TARGET_FOREGROUND_SCOPE_REQUIRED");
        if(projection!=null)projection.require(live,target,census);
        census.requireHistoryCandidatesDetached(live.allIds);
        Set<Integer> ids=new LinkedHashSet<Integer>();
        for(ProfileTaskPolicy.Leaf leaf:live.leaves.values()){
            if(leaf.user!=target.profile.userId||leaf.display>1)continue;
            if(projection!=null&&projection.contains(leaf.id)){ids.add(leaf.id);continue;}
            PublicOwnGroupPhysicalFence.RecentRecord r=census.records.get(leaf.id);
            if(foreignPhysical(r,target)&&!activities(r).isEmpty()&&r.user==leaf.user&&r.display==leaf.display
                    &&r.root==leaf.parent&&matchesName(leaf.name,r))ids.add(leaf.id);
        }
        for(ProfileTaskPolicy.Root root:live.roots){
            if(root.user!=target.profile.userId||root.display>1)continue;
            if(projection!=null&&projection.contains(root.id)){ids.add(root.id);continue;}
            PublicOwnGroupPhysicalFence.RecentRecord r=census.records.get(root.id);
            if(r!=null){
                if(!foreignPhysical(r,target)||activities(r).isEmpty()||r.root!=root.id||r.user!=root.user||r.display!=root.display
                        ||root.activities!=activities(r).size()||!matchesName(root.base,r)||!matchesName(root.top,r))continue;
                boolean complete=true;for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())if(leaf.parent==root.id)
                    complete&=leaf.user==root.user&&ids.contains(leaf.id);
                if(complete)ids.add(root.id);
            }else{
                // RootTaskInfo may describe a structural container with no
                // Recents row/UID of its own. Do not invent one: prove that its
                // complete child arrays and activity count are exactly covered.
                boolean complete=true,base=false,top=false;int children=0,count=0;
                Set<String> tokens=new HashSet<String>();
                for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())if(leaf.parent==root.id){
                    children++;PublicOwnGroupPhysicalFence.RecentRecord child=census.records.get(leaf.id);
                    if(leaf.id==root.id||leaf.user!=root.user||leaf.display!=root.display||!ids.contains(leaf.id)||child==null){complete=false;continue;}
                    base|=matchesName(root.base,child);top|=matchesName(root.top,child);
                    for(Activity activity:activities(child)){count++;complete&=tokens.add(activity.token);}
                }
                if(complete&&children>0&&base&&top&&count==root.activities)ids.add(root.id);
            }
        }
        java.util.Map<Integer,List<?>> identities=new java.util.LinkedHashMap<Integer,List<?>>();
        java.util.Map<Integer,PublicOwnGroupPhysicalFence.RecentRecord> records=new java.util.LinkedHashMap<Integer,PublicOwnGroupPhysicalFence.RecentRecord>();
        for(int id:ids){PublicOwnGroupPhysicalFence.RecentRecord r=census.records.get(id);if(r!=null){identities.put(id,identity(r));records.put(id,r);}}
        for(ProfileTaskPolicy.Root root:live.roots)if(ids.contains(root.id)&&!identities.containsKey(root.id)){
            List<Integer> children=new ArrayList<Integer>();for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())if(leaf.parent==root.id)children.add(leaf.id);
            Collections.sort(children);List<List<?>> childIdentities=new ArrayList<List<?>>();
            for(int child:children){List<?> known=identities.get(child);need(known!=null,"TARGET_FOREGROUND_CONTAINER_IDENTITY");childIdentities.add(known);}
            identities.put(root.id,Collections.unmodifiableList(java.util.Arrays.asList("actual_structural_container",root.id,root.display,root.user,Collections.unmodifiableList(childIdentities))));
        }
        return new Scope(target,census.rawSha256,ids,identities,records);
    }
    /** Cleanup-only observation projection. An unrelated user-0 physical root
     * is omitted only when every actual RootTaskInfo child and activity is
     * covered by the same complete Recents census. No UID is invented for a
     * structural container; no row supplies task/removal/input authority. */
    static List<List<?>> retainedOutside(ProfileTaskPolicy.Snapshot live,
            PublicOwnGroupPhysicalFence.RecentCensus census,ProfileInstallation target,Set<Integer> owned,int ownedRoot){
        need(live!=null&&census!=null&&target!=null&&target.profile.userId==10
                &&owned!=null&&owned.contains(ownedRoot),"RETAINED_OUTSIDE_SCOPE");
        Set<Integer> eligible=census.unrelatedPhysicalIds(owned,target),leaves=new HashSet<Integer>(),roots=new HashSet<Integer>();
        for(ProfileTaskPolicy.Leaf leaf:live.leaves.values()){
            PublicOwnGroupPhysicalFence.RecentRecord row=census.records.get(leaf.id);
            if(leaf.user==0&&(leaf.display==0||leaf.display==1)&&!owned.contains(leaf.id)
                    &&eligible.contains(leaf.id)&&retainedPersonal(row)&&row.root==leaf.parent
                    &&row.display==leaf.display&&matchesName(leaf.name,row))leaves.add(leaf.id);
        }
        for(ProfileTaskPolicy.Root root:live.roots){
            if(root.user!=0||(root.display!=0&&root.display!=1)||owned.contains(root.id))continue;
            PublicOwnGroupPhysicalFence.RecentRecord row=census.records.get(root.id);
            if(row!=null){
                if(!eligible.contains(root.id)||!retainedPersonal(row)||row.root!=root.id||row.display!=root.display
                        ||root.activities!=activities(row).size()||!matchesName(root.base,row)||!matchesName(root.top,row))continue;
                boolean complete=true;
                for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())if(leaf.parent==root.id)
                    complete&=leaf.user==0&&leaf.display==root.display&&leaves.contains(leaf.id);
                if(complete)roots.add(root.id);
            }else{
                boolean complete=true,base=false,top=false;int children=0,count=0;Set<String> tokens=new HashSet<String>();
                for(ProfileTaskPolicy.Leaf leaf:live.leaves.values())if(leaf.parent==root.id){
                    children++;PublicOwnGroupPhysicalFence.RecentRecord child=census.records.get(leaf.id);
                    if(leaf.id==root.id||leaf.user!=0||leaf.display!=root.display||!leaves.contains(leaf.id)||child==null){complete=false;continue;}
                    base|=matchesName(root.base,child);top|=matchesName(root.top,child);
                    for(Activity a:activities(child)){count++;complete&=tokens.add(a.token);}
                }
                if(complete&&children>0&&base&&top&&count==root.activities)roots.add(root.id);
            }
        }
        List<List<?>> result=new ArrayList<List<?>>();
        for(List<?> row:live.excludingRoot(ownedRoot)){
            Object id=row.get(0);
            if(!(id instanceof Integer)||!roots.contains((Integer)id))result.add(row);
        }
        return Collections.unmodifiableList(result);
    }
    private static boolean retainedPersonal(PublicOwnGroupPhysicalFence.RecentRecord row){
        if(row==null||row.user!=0||row.uid<10000||row.uid>=90000||(row.display!=0&&row.display!=1)
                ||row.task<=0||row.root<=0||row.base==null||"null".equals(row.base)
                ||row.activity==null||"null".equals(row.activity)||row.affinity==null
                ||!row.affinity.startsWith(row.uid+":")
                ||!row.affinity.substring(String.valueOf(row.uid).length()+1).matches("[A-Za-z0-9_.$]+")
                ||row.activityRecords.contains(" f}")||row.activityRecords.contains(" isExiting"))return false;
        String name=pkg(row.base);if(!name.equals(pkg(row.activity)))return false;
        List<Activity> chain=activities(row);if(chain.isEmpty())return false;
        for(Activity a:chain)if(!name.equals(pkg(a.component)))return false;
        return true;
    }
    static void requireTargetAbsentRecents(String raw,ProfileInstallation target)throws Exception{
        need(target!=null&&target.profile.userId==10,"TARGET_FOREGROUND_SCOPE_REQUIRED");
        PublicOwnGroupPhysicalFence.RecentCensus census=PublicOwnGroupPhysicalFence.inspectRecents(raw);
        for(PublicOwnGroupPhysicalFence.RecentRecord row:census.records.values())if(row.user==target.profile.userId)
            need(foreignPhysical(row,target)||foreignDormant(row,target),"TARGET_FOREGROUND_RECENT_TARGET_OR_UNKNOWN");
        for(java.util.Map.Entry<Integer,String> h:census.hiddenLabels.entrySet())if(!census.records.containsKey(h.getKey())){
            Matcher affinity=Pattern.compile("(?:^| )A=([0-9]+):([^ }]+)").matcher(h.getValue());
            need(affinity.find(),"TARGET_FOREGROUND_HIDDEN_USER_UNKNOWN");int uid=number(affinity.group(1));
            need(!affinity.find()&&uid/100000!=target.profile.userId&&uid!=target.fullUid,"TARGET_FOREGROUND_HIDDEN_UNKNOWN");
        }
    }
}
