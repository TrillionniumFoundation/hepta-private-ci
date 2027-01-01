package org.trillionnium.hepta.hcsn.renewal;

/** HOST state/typed-receipt tests. Synthetic receipts never qualify Android/HTP execution. */
public final class GroupedLedgerHostTests {
    private static int checks,cases;
    private static void check(boolean x){checks++;if(!x)throw new AssertionError("check "+checks);}
    private static void rejects(Runnable r){boolean rejected=false;try{r.run();}catch(IllegalStateException|ArithmeticException expected){rejected=true;}check(rejected);cases++;}
    private static GroupedStemReceiptLedger ledger(){GroupedStemReceiptLedger l=new GroupedStemReceiptLedger();l.affine(new GroupedStemReceiptLedger.Physical(0,1,6,32,1));return l;}
    private static void slot(GroupedStemReceiptLedger l,int slot){
        int g=GroupedStemReceiptLedger.GROUP[slot],rows=slot<9?64:28,offset=(slot-GroupedStemReceiptLedger.FIRST[g])*rows;
        boolean fresh=offset==0;long sequence=fresh?l.lastPhysical()+1:l.lastPhysical();
        GroupedStemReceiptLedger.Physical p=fresh?new GroupedStemReceiptLedger.Physical(l.eventId(),sequence,g,GroupedStemReceiptLedger.PHYSICAL_ROWS[g],2):null;
        l.accept(new GroupedStemReceiptLedger.Slice(l.eventId(),sequence,100,slot,g,offset,rows,fresh),p);
    }
    public static void main(String[] args){
        GroupedStemReceiptLedger l=ledger();l.begin(9001);
        for(int i=0;i<11;i++)slot(l,i);
        check(l.active()&&l.logical()==11&&l.physical()==6&&l.logicalTotal()==11&&l.physicalTotal()==6&&l.positiveTotal()==12&&l.completed()==0);
        l.finish(9001);check(!l.active()&&l.completed()==1);l.begin(9017);for(int i=0;i<11;i++)slot(l,i);l.finish(9017);
        check(l.eventId()==9017&&l.eventSequence()==2&&l.logicalTotal()==22&&l.physicalTotal()==12&&l.lastPhysical()==13&&l.completed()==2);cases++;
        final GroupedStemReceiptLedger done=l;rejects(()->done.begin(9017));rejects(()->done.begin(1));
        final GroupedStemReceiptLedger zero=ledger();rejects(()->zero.begin(0));
        final GroupedStemReceiptLedger noAffine=new GroupedStemReceiptLedger();rejects(()->noAffine.begin(9001));
        rejects(()->noAffine.affine(new GroupedStemReceiptLedger.Physical(0,1,6,31,1)));
        final GroupedStemReceiptLedger active=ledger();active.begin(9001);rejects(()->active.begin(9002));rejects(()->active.finish(9001));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9002,2,100,0,0,0,64,true),new GroupedStemReceiptLedger.Physical(9002,2,0,64,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,2,100,1,1,0,64,true),new GroupedStemReceiptLedger.Physical(9001,2,1,192,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,2,100,0,0,0,64,true),null));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,2,0,0,0,0,64,true),new GroupedStemReceiptLedger.Physical(9001,2,0,64,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,2,100,0,0,0,64,true),new GroupedStemReceiptLedger.Physical(9001,2,0,192,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,3,100,0,0,0,64,true),new GroupedStemReceiptLedger.Physical(9001,3,0,64,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,2,100,0,0,0,64,true),new GroupedStemReceiptLedger.Physical(9001,2,0,64,0)));
        check(active.logicalTotal()==0&&active.physicalTotal()==0);slot(active,0);slot(active,1);
        long seq=active.lastPhysical();
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,seq,100,2,1,64,64,false),new GroupedStemReceiptLedger.Physical(9001,seq,1,192,1)));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,seq+1,100,2,1,64,64,false),null));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,seq,100,2,1,0,64,false),null));
        rejects(()->active.accept(new GroupedStemReceiptLedger.Slice(9001,seq,100,2,1,64,64,true),null));
        check(active.logicalTotal()==2&&active.physicalTotal()==2&&active.positiveTotal()==4);
        for(int i=2;i<11;i++)slot(active,i);rejects(()->active.finish(9002));active.finish(9001);rejects(()->active.finish(9001));
        System.out.println("{\"schema\":\"hepta.grouped-receipt-ledger.host.v1\",\"passed\":true,\"cases\":"+cases+",\"assertions\":"+checks+",\"synthetic_typed_receipts\":true,\"native_calls\":0,\"actual_android_execution\":false,\"actual_htp_execution\":false}");
    }
}
