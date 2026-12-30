package org.trillionnium.hepta.background;

import java.util.Map;

/** Bytecode adapter; it does not import serialized ids or replace other checks. */
final class EarlyLaunchCookieBridge {
    private EarlyLaunchCookieBridge(){}
    static void capture(ProfileOwnedTask.Platform platform,boolean dispatched,boolean accepted,boolean retiring){
        if(dispatched&&accepted&&!retiring&&platform instanceof ProfileTaskPlatform)
            ((ProfileTaskPlatform)platform).observeEarlyLaunchCookie();
    }
    static boolean firstClaim(boolean original,ProfileOwnedTask.Platform platform,
            BackgroundOwnedSingleTask.Task current,BackgroundOwnedSingleTask.Task root,Object cookie){
        return original||(platform instanceof ProfileTaskPlatform
                &&((ProfileTaskPlatform)platform).earlyLaunchCookieMatches(cookie,root,current));
    }
    static Map<String,Object> annotate(Map<String,Object> diagnostic,ProfileOwnedTask.Platform platform,
            BackgroundOwnedSingleTask.Task current,BackgroundOwnedSingleTask.Task root,Object cookie){
        if(platform instanceof ProfileTaskPlatform){
            Map<String,Object> evidence=((ProfileTaskPlatform)platform).earlyLaunchCookieEvidence(cookie,root,current);
            if(!evidence.isEmpty())diagnostic.put("early_launch_cookie_custody",evidence);
        }
        return diagnostic;
    }
}
