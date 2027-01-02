#!/usr/bin/env python3
import hashlib
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
source=ROOT/'baseline/org/trillionnium/hepta/background/ProfileTaskPolicy.java'
raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='3b072c585fd365c4e5694a6fd9c7c2c56c81e817ec74c0e33db380d7a49f9708'
text=raw.decode()
def one(old,new):
    global text
    assert text.count(old)==1,old
    text=text.replace(old,new)

one('        private boolean scopeClaimed;','''        private boolean scopeClaimed;
        private Refusal exactDeadlineFailure;
        private GeneralMonitorRequestCompletion originalCompletion;
        private Object completionOwner;
        private boolean completedRequestDiscarded;''')
one('''            need(now>=started&&now<deadline&&request>=0&&(request==0||now<request),
                    "PROFILE_MONITOR_READ_DEADLINE");''','''            try{
                need(now>=started&&now<deadline&&request>=0&&(request==0||now<request),
                        "PROFILE_MONITOR_READ_DEADLINE");
            }catch(Refusal refused){exactDeadlineFailure=refused;throw refused;}''')
one('''        Scope claimScope(ProfileInstallation target,String generation,int ownerUid,''','''        /** Preserve the actual authenticated RPC identity seen by this monitor.
         * No serialized value or zero deadline can substitute for completion. */
        void bindRequestCompletion(Object broker,GeneralMonitorRequestCompletion original){
            if(!requestBoundsCensus&&Thread.currentThread()==thread&&originalCompletion==null
                    &&original!=null&&original.binds(broker,started,requestAtStart,leaseDeadline)){
                completionOwner=broker;originalCompletion=original;
            }
        }
        boolean discardCompletedRequestDeadline(Exception failure,Object broker,
                GeneralMonitorRequestCompletion current,long now,long lease,long request,boolean retired){
            if(requestBoundsCensus||!scopeClaimed||completedRequestDiscarded||exactDeadlineFailure==null
                    ||originalCompletion==null||completionOwner!=broker||Thread.currentThread()!=thread
                    ||retired||lease!=leaseDeadline||request!=0||requestAtStart<=started||deadline!=requestAtStart
                    ||now<deadline||now<started||now>=leaseDeadline||now-started>=GENERAL_READ_MS
                    ||now<previousCheck||now-previousCheck>=GENERAL_GAP_MS)return false;
            // Scope wraps exactly this checked refusal once. A matching message,
            // a foreign refusal, or a different wrapper is never sufficient.
            if(failure!=exactDeadlineFailure&&!(failure!=null&&failure.getClass()==IllegalArgumentException.class
                    &&failure.getCause()==exactDeadlineFailure))return false;
            if(!originalCompletion.completedFor(broker,current,started,requestAtStart,leaseDeadline,now))return false;
            completedRequestDiscarded=true;return true;
        }
        Scope claimScope(ProfileInstallation target,String generation,int ownerUid,''')
one('''            row.put("deadline_refreshed",false);row.put("grants_action_or_cleanup_authority",false);''','''            if(completedRequestDiscarded){
                row.put("completed_request_deadline_read_discarded",true);
                row.put("completed_original_request",originalCompletion.evidence());
                row.put("discarded_read_updates_last_successful_check",false);
                row.put("discarded_partial_read_used_as_policy",false);
            }
            row.put("deadline_refreshed",false);row.put("grants_action_or_cleanup_authority",false);''')
out=ROOT/'candidate/org/trillionnium/hepta/background/ProfileTaskPolicy.java'
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(text)
print(str(out),len(text.encode()),hashlib.sha256(text.encode()).hexdigest())
