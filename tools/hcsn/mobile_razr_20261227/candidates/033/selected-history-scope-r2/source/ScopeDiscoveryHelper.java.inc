    /** Discovery shares the original live observation, clock and read deadline.
     * It may classify selected live rows but cannot create or export an owner,
     * projected Snapshot, census, action grant or cleanup capability. The caller
     * still performs the original complete finish and TaskFence checks. */
    private static SelectedUnassignedRecents detectSelectedForScope(String raw,ProfileInstallation target,
            ProfileTaskPolicy.Snapshot live,long began,long deadline,LongSupplier clock,
            ProfileTaskPolicy.MonitorRead.Scope monitor)throws Exception{
        if(!(target instanceof ExplicitProfileTarget)||ContactsReadOnlyPlan.applies(target)||live==null)
            return SelectedUnassignedRecents.detect(raw,target,live);
        try(PublicDormantRecentRead discovery=new PublicDormantRecentRead(raw,target,live,null,null,null,
                    -1,began,deadline,clock,true,false,false,monitor,null,true);
                ProfileTaskPolicy.Recents.Observation parsed=ProfileTaskPolicy.Recents.parseObservation(raw)){
            PublicOwnGroupPhysicalFence.RecentCensus census=
                    PublicOwnGroupPhysicalFence.inspectCurrentDormantRecents(raw,parsed,discovery);
            discovery.requireFresh();
            for(PublicOwnGroupPhysicalFence.RecentRecord row:census.records.values())
                if(row.user==target.profile.userId&&row.uid==target.fullUid&&row.display==-1)
                    return SelectedUnassignedRecents.current(target,live);
            return null;
        }
    }
