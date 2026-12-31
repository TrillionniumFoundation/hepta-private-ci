package org.trillionnium.hepta.background;

/**
 * Private first-prepare scheduling custody. It is created only by the broker's
 * actual successful prepare response, then consumed by its immediately next
 * authenticated prepare_done. The copied APP_READY string is never authority.
 *
 * A claim omits only the preliminary owner sample and first physical audit of
 * prepare_done. The old fresh confirmInitializationReady, complete physical
 * after-audit, final guard, history and framework read all still execute.
 */
final class GeneralAppReadyConfirmation {
    private final Object broker,sequence,owner,controller;
    private final BrokerProtocol.Config config;
    private final BrokerProtocol.Request first;
    private final int peerPid,display;
    private final long offeredAt;
    private boolean retired,claimed;

    private GeneralAppReadyConfirmation(Object broker,BrokerProtocol.Config config,
            Object sequence,BrokerProtocol.Request first,Object owner,Object controller,
            int peerPid,int display,long now){
        this.broker=broker;this.config=config;this.sequence=sequence;this.first=first;
        this.owner=owner;this.controller=controller;this.peerPid=peerPid;this.display=display;offeredAt=now;
    }

    static GeneralAppReadyConfirmation offer(Object broker,BrokerProtocol.Config config,Object sequence,
            BrokerProtocol.Request request,Object owner,Object controller,int peerPid,int display,
            boolean preparing,String state,boolean windowRequested,boolean requestDispatched,
            boolean effectInFlight,boolean replyOk,boolean dispatched,long now)throws Exception {
        if(request==null||!"prepare".equals(request.operation))return null;
        if(!replyOk||!dispatched||!preparing||!"APP_READY".equals(state)||windowRequested||!requestDispatched||effectInFlight
                ||config==null||!config.generalAppLease||config.publicOwnGroupScope==null
                ||!(config.profileTarget instanceof ProfileTarget)||config.profileTarget.profile.userId!=10
                ||!ProfileTarget.CTRIP.equals(config.profileTarget.packageName)
                ||request.generalPermission==null||!request.generalPermission.runtimeHandoff)return null;
        need(broker!=null&&sequence!=null&&owner!=null&&controller!=null&&peerPid>0&&display>1,"LIVE_OBJECTS");
        request.generalPermission.authenticate(config);
        need(now>=request.generalPermission.started&&now<request.deadline
                &&now<request.generalPermission.preparationDeadline,"OFFER_DEADLINE");
        return new GeneralAppReadyConfirmation(broker,config,sequence,request,owner,controller,peerPid,display,now);
    }

    /** Every intervening request permanently retires this specific offer.
     * A later prepare_done then uses the unchanged ordinary implementation. */
    synchronized void beforeRequest(BrokerProtocol.Request request){
        if(request==null||!"prepare_done".equals(request.operation))retired=true;
    }

    synchronized boolean claim(Object actualBroker,BrokerProtocol.Config actualConfig,Object actualSequence,
            BrokerProtocol.Request current,Object actualOwner,Object actualController,int actualPeerPid,int actualDisplay,
            boolean preparing,String state,boolean windowRequested,boolean requestDispatched,
            boolean effectInFlight,boolean confirmationDeferred,long now)throws Exception {
        if(retired)return false;
        need(!claimed,"REPLAY");
        claimed=true;retired=true;
        need(actualBroker==broker&&actualConfig==config&&actualSequence==sequence&&actualOwner==owner
                &&actualController==controller&&actualPeerPid==peerPid&&actualDisplay==display
                &&current!=null&&current!=first&&"prepare_done".equals(current.operation)
                &&current.generalPermission!=null&&current.generalPermission.runtimeHandoff
                &&preparing&&"APP_READY".equals(state)&&!windowRequested&&!requestDispatched&&!effectInFlight
                &&!confirmationDeferred,"EXACT_NEXT_CONFIRMATION");
        GeneralAppPermissionRequest a=first.generalPermission,b=current.generalPermission;
        b.authenticate(config);
        need(!a.requestId.equals(b.requestId)&&a.generation.equals(b.generation)
                &&a.preparationId.equals(b.preparationId)&&a.ownerTask.equals(b.ownerTask)
                &&a.ownerSha256.equals(b.ownerSha256)&&a.authorizationSha256.equals(b.authorizationSha256)
                &&a.ownerGoalSha256.equals(b.ownerGoalSha256)&&a.targetSha256.equals(b.targetSha256)
                &&a.scopeSha256.equals(b.scopeSha256)&&a.started==b.started
                &&a.preparationDeadline==b.preparationDeadline&&a.runtimeHandoff==b.runtimeHandoff,
                "PREPARATION_CHANGED");
        need(now>=offeredAt&&now<current.deadline&&current.deadline<=a.preparationDeadline
                &&now<a.preparationDeadline,"CONFIRM_DEADLINE");
        return true;
    }
    private static void need(boolean condition,String code)throws BrokerProtocol.Refusal {
        if(!condition)throw new BrokerProtocol.Refusal("GENERAL_READY_CONFIRM_"+code);
    }
}
