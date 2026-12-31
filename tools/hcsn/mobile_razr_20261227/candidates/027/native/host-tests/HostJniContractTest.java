package org.trillionnium.hepta.hcsn.renewal;
/** HOST-only real JNI invocation with synthetic backend; never Android or NPU proof. */
public final class HostJniContractTest {
    private static native long bootNanos();
    private static native int uid();
    private static native int live();
    private static native float[] parameters();
    private static native void mode(int value);
    private static final String STEM="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
    private static final String HEAD="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
    private static final String BIND="1111111111111111111111111111111111111111111111111111111111111111";
    private static final String TASK="\u0048\u4efb\ud83d\ude80";
    private static int assertions,receipts;
    private static float[] weights;
    private static void need(boolean value,String why){assertions++;if(!value)throw new AssertionError(why);}
    private static long elapsed(long ms){return bootNanos()/1000000L+ms;}
    private static long mono(long ms){return System.nanoTime()+ms*1000000L;}
    private static long allocate(float[] w,int expectedUid){
        return LeasedStemHtpNative.nativeAllocate("/host-fixture/native","/host-fixture/dsp",w,STEM,HEAD,BIND,
                expectedUid,TASK,"w0",elapsed(30000));
    }
    private static long create(int fixture){mode(fixture);long id=allocate(weights,uid());need(id>0,"positive retained id");return id;}
    private static void rejected(Runnable call){
        boolean rejected=false;
        try{call.run();}catch(RuntimeException expected){rejected=true;}
        need(rejected,"invalid allocation rejected");need(live()==0,"allocation failure has no owner");
    }
    private static void receipt(String name,String raw,int code){
        need(raw!=null&&raw.startsWith("{"),"real same-call JSON");
        need(raw.contains("\"code\":"+code+","),"expected code "+code);
        receipts++;
        System.out.println("{\"fixture\":\"HOST_SYNTHETIC_JNI_NOT_HARDWARE\",\"case\":\""+name+"\",\"receipt\":"+raw+"}");
    }
    private static void open(long id){receipt("jni_open",LeasedStemHtpNative.nativeOpen(id,mono(10000),elapsed(10000)),0);}
    private static void close(long id){String raw=LeasedStemHtpNative.nativeClose(id);receipt("jni_close",raw,0);need(raw.contains("\"cleanup_known\":true"),"actual cleanup metadata");}
    public static void main(String[] args)throws Exception{
        need(args.length==1,"one absolute HOST fixture library");
        System.load(args[0]);need(uid()>=10000,"production UID gate retained");
        weights=parameters();need(weights!=null&&weights.length==39368,"real compiled frozen parameter input");
        rejected(()->allocate(weights,uid()+1));
        rejected(()->allocate(new float[1],uid()));
        float[] wrong=weights.clone();wrong[0]=Float.intBitsToFloat(Float.floatToRawIntBits(wrong[0])^1);
        rejected(()->allocate(wrong,uid()));
        float[] notFinite=weights.clone();notFinite[0]=Float.NaN;rejected(()->allocate(notFinite,uid()));
        long id=create(0);open(id);long m=mono(5000),e=elapsed(5000);
        for(int event=0;event<2;event++){
            receipt("jni_same_original_event",LeasedStemHtpNative.nativeBeginEvent(id,m,e),0);
            for(int slot=0;slot<11;slot++){
                int count=slot==0?32:slot<9?64:71,rows=slot<9?64:28;
                LeasedStemHtpNative.NativeDense out=LeasedStemHtpNative.nativeDense(id,slot*2,new double[count],m);
                need(out!=null&&out.values!=null&&out.evidenceJson!=null,"actual NativeDense constructor");
                receipt("jni_dense",out.evidenceJson,0);need(out.values.length==rows,"actual values shape");
                need(out.values[0]==slot,"same-call synthetic payload transported");out.values[0]=999;
            }
        }
        close(id);close(id);need(live()==0,"closed owner released");
        id=create(0);open(id);final long owner=id;final String[] wrongThread={null};
        Thread t=new Thread(()->wrongThread[0]=LeasedStemHtpNative.nativeClose(owner));
        t.start();t.join();receipt("jni_wrong_thread_close",wrongThread[0],7);need(live()==1,"wrong thread retained owner");close(id);
        id=create(2);open(id);receipt("jni_cleanup_pending",LeasedStemHtpNative.nativeClose(id),10);
        need(live()==1,"pending owner retained");close(id);need(live()==0,"owner cleanup retry");
        id=create(0);final long unstarted=id;final String[] retired={null};
        Thread cancel=new Thread(()->retired[0]=LeasedStemHtpNative.nativeRetire(unstarted));
        cancel.start();cancel.join();receipt("jni_cross_thread_retire",retired[0],0);
        receipt("jni_retired_open_rejected",LeasedStemHtpNative.nativeOpen(id,mono(5000),elapsed(5000)),4);close(id);
        receipt("jni_unknown_id_not_clean",LeasedStemHtpNative.nativeClose(Long.MAX_VALUE),2);
        need(live()==0,"all HOST fixture owners released");
        System.out.println("{\"fixture\":\"HOST_SYNTHETIC_JNI_NOT_HARDWARE\",\"summary\":true,\"passed\":true,\"assertions\":"+assertions+",\"receipts\":"+receipts+",\"live_backends\":"+live()+",\"host_uid\":"+uid()+"}");
    }
}
