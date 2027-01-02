package org.trillionnium.hepta.background;

/** Monotonic lifecycle gate shared by normal cleanup, watchdog, main and shutdown hook. */
final class ProfileDisplayCustody {
    private boolean attempted,tasksClear,displayAbsent,unknown,retainedObservedAbsent,generalObservedAbsent,partialPrepareObservedAbsent,unlaunchedDisplayObservedAbsent;
    synchronized void beforeCreate(){attempted=true;}
    synchronized void tasksVerified(){if(!unknown)tasksClear=true;}
    synchronized boolean mayRelease(){return tasksClear&&!unknown;}
    synchronized boolean normalCleanupAllowed(){return attempted&&!unknown&&!displayAbsent;}
    synchronized void unresolved(){unknown=true;}
    synchronized void displayVerifiedAbsent(){
        if(!tasksClear||unknown)throw new IllegalStateException("PROFILE_CUSTODY_NOT_RELEASEABLE");
        displayAbsent=true;
    }
    synchronized void retainedObservedAbsent(ProfileOwnedTask original){
        if(!attempted||!unknown||original==null||!original.retainedAbsenceVerified())
            throw new IllegalStateException("PROFILE_RETAINED_FINAL_PROOF_MISSING");
        retainedObservedAbsent=true;
    }
    synchronized void retainedCleanupObservedAbsent(ProfileOwnedTask original,ProfileOwnedTask.RetainedCleanupProof proof){
        if(!attempted||!unknown||original==null||!original.ownsRetainedCleanupProof(proof))
            throw new IllegalStateException("PROFILE_RETAINED_CLEANUP_PROOF_MISSING");
        // Unknown is the immutable business result. This only ends live custody
        // after a distinct cleanup interval has proved current absence.
        retainedObservedAbsent=true;
    }
    synchronized void retainedContactsObservedAbsent(ContactsReadOnlyGroup original,ContactsReadOnlyGroup.RetainedCleanupProof proof){
        if(!attempted||!unknown||original==null||!original.ownsRetainedCleanupProof(proof))
            throw new IllegalStateException("CONTACTS_RETAINED_ORIGINAL_CUSTODY_PROOF_MISSING");
        // End only live custody. The original unknown/business result remains.
        retainedObservedAbsent=true;
    }
    synchronized void retainedEmptyDisplayObservedAbsent(ProfileOwnedTask original,ProfileOwnedTask.RetainedEmptyDisplayProof proof){
        if(!attempted||!unknown||original==null||!original.ownsRetainedEmptyDisplayProof(proof))
            throw new IllegalStateException("RETAINED_EMPTY_FINAL_PROOF_MISSING");
        retainedObservedAbsent=true;
    }
    synchronized boolean retain(){if(explicitUnlaunchedObservedAbsent032)return false;return attempted&&!displayAbsent&&!retainedObservedAbsent&&!generalObservedAbsent&&!partialPrepareObservedAbsent&&!unlaunchedDisplayObservedAbsent;}
    synchronized boolean unknownRetained(){if(explicitUnlaunchedObservedAbsent032)return false;return attempted&&unknown&&!displayAbsent&&!retainedObservedAbsent&&!generalObservedAbsent&&!partialPrepareObservedAbsent&&!unlaunchedDisplayObservedAbsent;}
    synchronized void retainedGeneralObservedAbsent(GeneralAppRetainedAbsence original,GeneralAppRetainedAbsence.Proof proof){
        if(!unknownRetained()||original==null||!original.owns(this,proof))
            throw new IllegalStateException("GENERAL_ABSENCE_ORIGINAL_CUSTODY_PROOF_MISSING");
        // Only live custody ends. unknown/tasksClear/displayAbsent and every
        // historical normal-cleanup result remain unchanged.
        generalObservedAbsent=true;
    }
    synchronized void retainedPartialPrepareObservedAbsent(ProfileOwnedTask original,ProfileOwnedTask.PartialPrepareProof proof){
        if(!unknownRetained()||original==null||!original.ownsPartialPrepareProof(proof))
            throw new IllegalStateException("PARTIAL_PREPARE_ORIGINAL_CUSTODY_PROOF_MISSING");
        // End live custody only. Every historical normal-cleanup field remains unchanged.
        partialPrepareObservedAbsent=true;
    }
    synchronized void retainedUnlaunchedDisplayObservedAbsent(GeneralAppUnlaunchedDisplayCleanup original,
            GeneralAppUnlaunchedDisplayCleanup.Proof proof){
        if(!unknownRetained()||original==null||!original.owns(this,proof))
            throw new IllegalStateException("UNLAUNCHED_CLEANUP_ORIGINAL_CUSTODY_PROOF_MISSING");
        // End live custody only; failed business/history remain UNKNOWN.
        unlaunchedDisplayObservedAbsent=true;
    }
    synchronized boolean known(){return (tasksClear&&displayAbsent&&!unknown)||retainedObservedAbsent;}

    private boolean explicitUnlaunchedObservedAbsent032;
    synchronized void retainedExplicitUnlaunchedObservedAbsent032(ExplicitReadOnlyUnlaunchedDisplayCleanup original,
            ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof proof){
        if(!unknownRetained()||original==null||!original.owns(this,proof))
            throw new IllegalStateException("EXPLICIT_UNLAUNCHED_CLEANUP_ORIGINAL_CUSTODY_PROOF_MISSING");
        // Only live custody ends. Historical unknown/tasksClear/displayAbsent stay unchanged.
        explicitUnlaunchedObservedAbsent032=true;
    }

}
