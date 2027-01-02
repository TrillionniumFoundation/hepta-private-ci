package org.trillionnium.hepta.hcsn.renewal;

/** Typed event/physical/slice accounting. These values are decoded evidence, not authority. */
final class GroupedStemReceiptLedger {
    static final int[] GROUP={0,1,1,1,2,3,3,3,4,5,5};
    static final int[] FIRST={0,1,4,5,8,9};
    static final int[] PHYSICAL_ROWS={64,192,64,192,64,56};
    static final class Physical {
        final long eventId,sequence,positiveEvents;
        final int group,rows;
        Physical(long eventId,long sequence,int group,int rows,long positiveEvents){
            this.eventId=eventId;this.sequence=sequence;this.group=group;this.rows=rows;this.positiveEvents=positiveEvents;
        }
    }
    static final class Slice {
        final long eventId,physicalSequence,admissionNanos;
        final int slot,group,offset,rows;
        final boolean physicalFresh;
        Slice(long eventId,long sequence,long admission,int slot,int group,int offset,int rows,boolean fresh){
            this.eventId=eventId;physicalSequence=sequence;admissionNanos=admission;
            this.slot=slot;this.group=group;this.offset=offset;this.rows=rows;physicalFresh=fresh;
        }
    }
    private final Physical[] groups=new Physical[6];
    private boolean affine,active;
    private long eventId,eventSequence,lastPhysical,logicalTotal,physicalTotal,positiveTotal,completed;
    private int logical,physical;
    private static void need(boolean ok,String reason){if(!ok)throw new IllegalStateException("grouped receipt: "+reason);}
    void affine(Physical value){
        need(!affine&&!active&&value!=null&&value.eventId==0&&value.sequence==1&&value.group==6&&value.rows==32&&value.positiveEvents>0&&value.positiveEvents<=128,"one real affine receipt");
        affine=true;lastPhysical=1;
    }
    void begin(long admittedEventId){
        need(affine&&!active&&admittedEventId>0&&admittedEventId>eventId,"new externally admitted event identity");
        long next=Math.addExact(eventSequence,1);
        eventId=admittedEventId;eventSequence=next;logical=physical=0;active=true;
        java.util.Arrays.fill(groups,null);
    }
    void accept(Slice slice,Physical execution){
        need(active&&slice!=null&&logical<11&&slice.eventId==eventId&&slice.slot==logical,"same ordered event slice");
        int group=GROUP[logical],rows=logical<9?64:28,offset=(logical-FIRST[group])*rows;
        boolean fresh=logical==FIRST[group];
        need(slice.group==group&&slice.rows==rows&&slice.offset==offset&&slice.physicalFresh==fresh&&slice.admissionNanos>0,"slice dimensions and freshness");
        long nextLogical=Math.addExact(logicalTotal,1),nextPhysical=physicalTotal,nextPositive=positiveTotal;
        if(fresh){
            need(execution!=null&&execution.eventId==eventId&&execution.group==group&&execution.rows==PHYSICAL_ROWS[group]
                    &&execution.sequence==Math.addExact(lastPhysical,1)&&slice.physicalSequence==execution.sequence
                    &&execution.positiveEvents>0&&execution.positiveEvents<=128&&physical==group&&groups[group]==null,
                    "new physical execution for this group");
            nextPhysical=Math.addExact(physicalTotal,1);nextPositive=Math.addExact(positiveTotal,execution.positiveEvents);
        }else need(execution==null&&groups[group]!=null&&slice.physicalSequence==groups[group].sequence,"cached slice references its one physical execution");
        if(fresh){groups[group]=execution;lastPhysical=execution.sequence;physical++;}
        logical++;logicalTotal=nextLogical;physicalTotal=nextPhysical;positiveTotal=nextPositive;
    }
    void finish(long admittedEventId){
        need(active&&admittedEventId==eventId&&logical==11&&physical==6,"all eleven slices and six executions before finish");
        long next=Math.addExact(completed,1);active=false;completed=next;
    }
    long eventId(){return eventId;}
    long eventSequence(){return eventSequence;}
    long lastPhysical(){return lastPhysical;}
    long logicalTotal(){return logicalTotal;}
    long physicalTotal(){return physicalTotal;}
    long positiveTotal(){return positiveTotal;}
    long completed(){return completed;}
    int logical(){return logical;}
    int physical(){return physical;}
    boolean active(){return active;}
}
