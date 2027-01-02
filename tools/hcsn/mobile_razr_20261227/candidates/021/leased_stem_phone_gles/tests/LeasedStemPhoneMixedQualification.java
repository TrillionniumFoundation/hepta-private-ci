package org.trillionnium.hepta.hcsn.renewal;
import java.lang.reflect.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;

/** HOST simulations only. The production public loaders cannot select this kernel. */
public final class LeasedStemPhoneMixedQualification {
    static int checks,events,scalars;static long denseCalls;
    static double maxState,maxFeature,maxOutput,maxPhone;
    static final double ATOL=3e-5,RTOL=3e-5;
    static byte[] modelBytes,readoutBytes,changedBytes,fixtureBytes;
    static String modelSha,corePayload,phoneSha;static double[] phoneWeights;
    static final Method privateLoad;
    static {try{privateLoad=LeasedStemPhoneGlesMixed.class.getDeclaredMethod("load",byte[].class,String.class,String.class,LeasedStemDenseKernel.Factory.class,long.class);privateLoad.setAccessible(true);}catch(Exception e){throw new ExceptionInInitializerError(e);}}
    interface Work {void run()throws Exception;}
    static void ok(boolean value,String name){if(!value)throw new AssertionError(name);checks++;}
    static Throwable reject(Work work,String name)throws Exception{
        try{work.run();}catch(RuntimeException e){checks++;return e;}
        throw new AssertionError("accepted "+name);
    }
    static String hash(byte[] raw)throws Exception{StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(raw))s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();}
    static long deadline(){return System.nanoTime()+60_000_000_000L;}
    static final class Mock implements LeasedStemDenseKernel {
        final double[][] arrays;final boolean fused;long calls,lastDeadline;int closes;String fault="";int faultAt=1;Runnable hook;
        Mock(double[][] p,boolean f){fused=f;arrays=new double[p.length][];for(int i=0;i<p.length;i++)arrays[i]=p[i].clone();}
        public String runtimeProfile(){return "HOST-ONLY-EMULATED-FP32-"+(fused?"FMA":"SEPARATE")+"-NO-GPU";}
        public String diagnostics(){return runtimeProfile()+";calls="+calls+";closes="+closes;}
        public void close(){closes++;if(fault.equals("cleanup"))throw new IllegalStateException("mock cleanup");}
        public double[] dense(int index,double[] x,long originalDeadline){
            int phase=(int)(calls%11);
            ok(index==phase*2,"original eleven parameter slots in order");
            if(phase==0)lastDeadline=originalDeadline;
            ok(lastDeadline==originalDeadline,"all eleven dense share exact original deadline");
            ok(closes==0,"no kernel use after close");
            calls++;denseCalls++;
            int rows=(index==18||index==20)?28:64,cols=index==0?32:(index==18||index==20)?71:64;
            ok(x.length==cols,"actual dense layout");
            if(calls==faultAt&&fault.equals("throw"))throw new IllegalStateException("mock dispatch failed");
            double[] y=new double[rows];
            for(int i=0;i<rows;i++){
                float sum=0;
                for(int j=0;j<cols;j++){
                    float w=(float)(index==20?phoneWeights[i*cols+j]:arrays[index][i*cols+j]),v=(float)x[j];
                    sum=fused?Math.fma(w,v,sum):(float)(sum+(float)(w*v));
                }
                y[i]=(float)(sum+((index==18||index==20)?0f:(float)arrays[index+1][i]));
            }
            if(calls==faultAt){
                if(hook!=null)hook.run();
                if(fault.equals("nan"))y[0]=Double.NaN;
                if(fault.equals("shape"))return new double[1];
                if(fault.equals("not-f32"))y[0]=.1;
                if(fault.equals("late"))while(originalDeadline-System.nanoTime()>0)Thread.yield();
            }
            return y;
        }
    }
    static final class Pair {
        final Mock kernel;final LeasedStemPhoneGlesMixed model;
        Pair(byte[] raw,boolean fused)throws Exception{
            AtomicReference<Mock> held=new AtomicReference<>();
            model=load(raw,hash(raw),(p,d)->{Mock m=new Mock(p,fused);held.set(m);return m;},deadline());
            kernel=held.get();
        }
    }
    static LeasedStemPhoneGlesMixed load(byte[] raw,String sha,LeasedStemDenseKernel.Factory f,long deadline)throws Exception{
        try{return (LeasedStemPhoneGlesMixed)privateLoad.invoke(null,raw,sha,phoneSha,f,deadline);}
        catch(InvocationTargetException e){
            Throwable c=e.getCause();if(c instanceof RuntimeException)throw (RuntimeException)c;if(c instanceof Error)throw (Error)c;throw e;
        }
    }
    static double[] doubles(ByteBuffer b,int n){double[] a=new double[n];for(int i=0;i<n;i++)a[i]=b.getDouble();return a;}
    static String text(ByteBuffer b){int n=b.getInt();ok(n>0&&n<=16384,"fixture text bound");byte[] x=new byte[n];b.get(x);return new String(x,StandardCharsets.UTF_8);}
    static double compare(double[] a,double[] b,String label){
        ok(a.length==b.length,label+" dimensions");double max=0;
        for(int i=0;i<a.length;i++){
            double e=StrictMath.abs(a[i]-b[i]);
            if(!Double.isFinite(a[i])||e>ATOL+RTOL*StrictMath.abs(b[i]))throw new AssertionError(label+"["+i+"] "+a[i]+" != "+b[i]+" tolerance "+ATOL+","+RTOL);
            max=StrictMath.max(max,e);scalars++;
        }return max;
    }
    static String sequences(boolean fused)throws Exception{
        Pair p=new Pair(modelBytes,fused);LeasedStemPhoneGlesMixed model=p.model;
        ok(model.portableCorePayloadSha256().equals(corePayload),"same portable original numeric core");
        ok(model.runtimeProfile().contains("HOST-ONLY-EMULATED"),"mock identity explicit");
        ByteBuffer b=ByteBuffer.wrap(fixtureBytes).order(ByteOrder.LITTLE_ENDIAN);byte[] magic=new byte[8];b.get(magic);
        ok(Arrays.equals(magic,"HCSNREF1".getBytes(StandardCharsets.US_ASCII)),"original fixture magic");
        int cases=b.getInt();ok(cases==6&&b.getDouble()==3e-12&&b.getDouble()==3e-12,"original F64 fixture tolerance unchanged");
        int startEvents=events,startScalars=scalars;double ms=0,mf=0,my=0,mp=0;
        for(int c=0;c<cases;c++){
            String name=text(b);int count=b.getInt();LeasedStemPhoneGlesMixed.State state=model.initial();
            for(int i=0;i<count;i++){
                double[] x=doubles(b,32);double dt=b.getDouble(),y[]=doubles(b,28),packed[]=doubles(b,316),features[]=doubles(b,71);
                long cursor=b.getLong();double physical=b.getDouble();int receipt=b.getInt();long receiptCursor=b.getLong();
                double[] before=state.packed();long calls=p.kernel.calls,d=deadline();
                LeasedStemPhoneGlesMixed.Result result=model.step(x,state,dt,d);
                ok(p.kernel.calls==calls+11&&p.kernel.lastDeadline==d,"exact eleven same-deadline dense calls");
                ok(Arrays.equals(before,state.packed()),"prior F64 state immutable");state=result.state();
                ms=StrictMath.max(ms,compare(state.packed(),packed,name+" state"));
                mf=StrictMath.max(mf,compare(result.features(),features,name+" feature"));
                my=StrictMath.max(my,compare(result.output(),y,name+" output"));
                double[] py=new double[28];for(int h=0;h<28;h++)for(int k=0;k<71;k++)py[h]+=phoneWeights[h*71+k]*features[k];
                mp=StrictMath.max(mp,compare(result.phoneOutput(),py,name+" independent phone output"));
                ok(state.cursor()==cursor&&state.receipt()==receipt&&state.receiptCursor()==receiptCursor,"exact receipt/event frontier");
                ok(Double.doubleToLongBits(state.physicalTime())==Double.doubleToLongBits(physical),"exact F64 external physical clock");
                if(i==count/2)state=model.restoreState(model.coreId(),state.cursor(),state.physicalTime(),state.receipt(),state.receiptCursor(),state.packed());
                events++;
            }
        }
        ok(!b.hasRemaining(),"fixture consumed once");
        model.close();ok(p.kernel.closes==1&&model.closed()&&model.cleanupKnown(),"owner closes one kernel");
        maxState=StrictMath.max(maxState,ms);maxFeature=StrictMath.max(maxFeature,mf);maxOutput=StrictMath.max(maxOutput,my);maxPhone=StrictMath.max(maxPhone,mp);
        return "{\"profile\":\""+(fused?"HOST_F32_FMA":"HOST_F32_SEPARATE")+"\",\"events\":"+(events-startEvents)
            +",\"scalars\":"+(scalars-startScalars)+",\"dense_calls\":"+p.kernel.calls+",\"max_state_abs_error\":"+ms
            +",\"max_feature_abs_error\":"+mf+",\"max_output_abs_error\":"+my+",\"max_phone_abs_error\":"+mp+"}";
    }
    static void identityAndState()throws Exception{
        Pair p=new Pair(modelBytes,false),ro=new Pair(readoutBytes,false),co=new Pair(changedBytes,false),fused=new Pair(modelBytes,true);
        LeasedStemF64 ref=LeasedStemF64.load(modelBytes,modelSha);
        LeasedStemPhoneGlesMixed m=p.model;
        ok(!m.coreId().equals(ref.coreId())&&!m.modelId().equals(ref.modelId()),"no F64 runtime identity reuse");
        ok(!m.coreId().equals(m.originMetadata()[2])&&!m.coreId().equals(m.originMetadata()[9]),"no upstream core identity reuse");
        ok(m.coreId().equals(ro.model.coreId())&&!m.modelId().equals(ro.model.modelId()),"readout-only same mixed core different model");
        ok(!m.coreId().equals(co.model.coreId()),"core edit changes mixed core");
        ok(!m.coreId().equals(fused.model.coreId()),"different dense runtime contracts separate cores");
        double[] x=new double[32];x[0]=1;
        LeasedStemPhoneGlesMixed.State initial=m.initial();LeasedStemPhoneGlesMixed.Result first=m.step(x,initial,0,deadline());
        ok(first.state().receipt()==1&&first.state().receiptCursor()==0&&first.state().cursor()==1,"zero elapsed receipt frontier");
        ok(Arrays.equals(Arrays.copyOfRange(initial.packed(),256,316),Arrays.copyOfRange(first.state().packed(),256,316)),"zero elapsed theta exact F64 preserve");
        ok(!Arrays.equals(Arrays.copyOfRange(initial.packed(),0,256),Arrays.copyOfRange(first.state().packed(),0,256)),"zero external elapsed still renewal step");
        LeasedStemPhoneGlesMixed.Result a=m.step(x,first.state(),.125,deadline()),b=ro.model.step(x,first.state(),.125,deadline());
        ok(Arrays.equals(a.state().packed(),b.state().packed()),"readout-only continuation exact same dynamic state");
        ok(StrictMath.abs(b.output()[0]-a.output()[0]-.125)<1e-6,"changed readout actually evaluated");
        reject(()->co.model.step(x,first.state(),.125,deadline()),"cross-core state");
        reject(()->fused.model.step(x,first.state(),.125,deadline()),"cross-dense runtime state");
        reject(()->m.restoreState(ref.coreId(),1,0,1,0,first.state().packed()),"F64 reference state label");
        reject(()->m.restoreState(m.originMetadata()[2],1,0,1,0,first.state().packed()),"upstream state label");
        double[] stored=first.state().packed();stored[0]=999;ok(first.state().packed()[0]!=999,"state defensive copy");
        double[] out=first.output();out[0]=999;ok(first.output()[0]!=999,"output defensive copy");
        double[] feats=first.features();feats[0]=999;ok(first.features()[0]!=999,"features defensive copy");
        reject(()->m.restoreState(m.coreId(),-1,0,0,-1,initial.packed()),"negative cursor");
        reject(()->m.restoreState(m.coreId(),0,Double.NaN,0,-1,initial.packed()),"nonfinite physical clock");
        reject(()->m.restoreState(m.coreId(),1,0,0,0,initial.packed()),"empty receipt frontier");
        reject(()->m.restoreState(m.coreId(),1,0,1,1,initial.packed()),"future receipt frontier");
        reject(()->m.restoreState(m.coreId(),1,0,2,0,initial.packed()),"invalid receipt");
        for(double value:new double[]{Double.NaN,-.01,1.01}){
            double[] bad=initial.packed();bad[280]=value;
            reject(()->m.restoreState(m.coreId(),0,0,0,-1,bad),"invalid F64 theta");
        }
        m.close();ro.model.close();co.model.close();fused.model.close();
        ok(p.kernel.closes==1&&ro.kernel.closes==1&&co.kernel.closes==1&&fused.kernel.closes==1,"idempoelevent close after rejection");
    }
    static void inputAndLifecycle()throws Exception{
        for(int kind=0;kind<9;kind++){
            Pair p=new Pair(modelBytes,false);double[] x=new double[32];double dt=0;
            if(kind==0)x=new double[31];
            if(kind==1)x[5]=Double.NaN;
            if(kind==2)x[5]=Double.POSITIVE_INFINITY;
            if(kind==3)x[5]=1.01;
            if(kind==4)x[0]=.5;
            if(kind==5)dt=-1;
            if(kind==6)dt=Double.NaN;
            if(kind==7)dt=Double.POSITIVE_INFINITY;
            if(kind==8)dt=1000001;
            final double[] in=x;final double elapsed=dt;
            LeasedStemPhoneGlesMixed.State state=p.model.initial();double[] before=state.packed();
            reject(()->p.model.step(in,state,elapsed,deadline()),"invalid input profile "+kind);
            ok(p.kernel.calls==0&&p.kernel.closes==1&&p.model.closed()&&p.model.cleanupKnown(),"invalid input returns no dense and retires");
            ok(Arrays.equals(before,state.packed()),"invalid input old state unchanged");
        }
        Pair exhausted=new Pair(modelBytes,false);
        LeasedStemPhoneGlesMixed.State end=exhausted.model.restoreState(exhausted.model.coreId(),Long.MAX_VALUE,0,0,-1,exhausted.model.initial().packed());
        reject(()->exhausted.model.step(new double[32],end,0,deadline()),"cursor exhausted");
        ok(exhausted.kernel.calls==0&&exhausted.model.closed(),"exhaustion before dispatch");
        for(String fault:new String[]{"throw","nan","shape","not-f32","late","cleanup"}){
            Pair p=new Pair(modelBytes,false);p.kernel.fault=fault;
            if(fault.equals("cleanup"))p.kernel.hook=p.model::requestRetirement;
            LeasedStemPhoneGlesMixed.State state=p.model.initial();double[] before=state.packed();
            long d=fault.equals("late")?System.nanoTime()+50_000_000L:deadline();
            reject(()->p.model.step(new double[32],state,.1,d),"dense "+fault);
            ok(p.kernel.calls==1&&p.kernel.closes==1&&p.model.closed(),"dense failure drained once no fallback "+fault);
            ok(p.model.cleanupKnown()!=fault.equals("cleanup"),"cleanup status truthful "+fault);
            ok(Arrays.equals(before,state.packed()),"dense failure previous state unchanged "+fault);
            reject(()->p.model.step(new double[32],state,.1,deadline()),"retired cannot restart "+fault);
            p.model.close();ok(p.kernel.closes==1,"no duplicate cleanup "+fault);
        }
        for(String fault:new String[]{"throw","nan","shape","not-f32","late"}){
            Pair p=new Pair(modelBytes,false);p.kernel.fault=fault;p.kernel.faultAt=11;
            LeasedStemPhoneGlesMixed.State state=p.model.initial();double[] before=state.packed();
            long d=fault.equals("late")?System.nanoTime()+100_000_000L:deadline();
            reject(()->p.model.step(new double[32],state,.1,d),"phone last dense "+fault);
            ok(p.kernel.calls==11&&p.kernel.closes==1&&p.model.closed()&&p.model.cleanupKnown(),"phone dense failure drains no returned stem output "+fault);
            ok(Arrays.equals(before,state.packed()),"phone failure does not adopt original state "+fault);
        }
        Pair expired=new Pair(modelBytes,false);
        reject(()->expired.model.step(new double[32],null,0,System.nanoTime()-1),"expired event");
        ok(expired.kernel.calls==0&&expired.kernel.closes==1,"expired original deadline no dispatch");
        for(int at:new int[]{1,5,10,11}){
            Pair p=new Pair(modelBytes,false);p.kernel.faultAt=at;
            p.kernel.hook=()->{Thread t=new Thread(p.model::requestRetirement);t.start();try{t.join(1000);}catch(InterruptedException e){throw new RuntimeException(e);}ok(!t.isAlive(),"retire hook joined");};
            LeasedStemPhoneGlesMixed.State s=p.model.initial();
            reject(()->p.model.step(new double[32],s,.1,deadline()),"concurrent retirement before acceptance "+at);
            ok(p.kernel.calls==at&&p.kernel.closes==1&&p.model.cleanupKnown(),"retirement waits original dense return and closes "+at);
            ok(s.cursor()==0,"no retired state returned "+at);
        }
        Pair otherThread=new Pair(modelBytes,false);AtomicReference<Throwable> wrong=new AtomicReference<>();
        Thread t=new Thread(()->{try{otherThread.model.step(new double[32],null,0,deadline());}catch(Throwable e){wrong.set(e);}});
        t.start();t.join(1000);ok(!t.isAlive()&&wrong.get() instanceof IllegalStateException,"wrong-thread step rejected");
        ok(otherThread.kernel.calls==0&&otherThread.kernel.closes==0,"wrong thread cannot free owner kernel");
        Thread c=new Thread(()->{try{otherThread.model.close();}catch(Throwable e){wrong.set(e);}});
        wrong.set(null);c.start();c.join(1000);ok(!c.isAlive()&&wrong.get() instanceof IllegalStateException,"wrong-thread close rejected");
        otherThread.model.requestRetirement();
        reject(()->otherThread.model.step(new double[32],null,0,deadline()),"idle retirement prevents new work");
        ok(otherThread.kernel.calls==0&&otherThread.kernel.closes==0,"retirement request itself never frees");
        otherThread.model.close();ok(otherThread.kernel.closes==1,"owner drains idle retired backend");
    }
    static void parser()throws Exception{
        final int[] allocations={0};
        LeasedStemDenseKernel.Factory f=(p,d)->{allocations[0]++;return new Mock(p,false);};
        reject(()->load(modelBytes,modelSha,f,System.nanoTime()-1),"expired initialization");
        reject(()->load(modelBytes,String.join("",Collections.nCopies(64,"0")),f,deadline()),"digest");
        byte[] wrong=modelBytes.clone();ByteBuffer.wrap(wrong).order(ByteOrder.LITTLE_ENDIAN).putInt(36,64);
        reject(()->load(wrong,hash(wrong),f,deadline()),"state count");
        byte[] nan=modelBytes.clone();ByteBuffer.wrap(nan).order(ByteOrder.LITTLE_ENDIAN).putDouble(nan.length-8,Double.NaN);
        reject(()->load(nan,hash(nan),f,deadline()),"nonfinite stored theta weights");
        byte[] trailing=Arrays.copyOf(modelBytes,modelBytes.length+1);
        reject(()->load(trailing,hash(trailing),f,deadline()),"trailing payload");
        byte[] truncated=Arrays.copyOf(modelBytes,modelBytes.length-8);
        reject(()->load(truncated,hash(truncated),f,deadline()),"truncated payload");
        ok(allocations[0]==0,"invalid payload never creates GPU resources");
    }
    public static void main(String[] args)throws Exception{
        modelBytes=Files.readAllBytes(Paths.get(args[0]));modelSha=args[1];corePayload=args[2];
        byte[] pw=Files.readAllBytes(Paths.get(args[7]));phoneSha=args[8];ok(pw.length==7952&&hash(pw).equals(phoneSha),"frozen phone weights");phoneWeights=new double[1988];ByteBuffer pb=ByteBuffer.wrap(pw).order(ByteOrder.LITTLE_ENDIAN);for(int z=0;z<1988;z++)phoneWeights[z]=pb.getFloat();
        fixtureBytes=Files.readAllBytes(Paths.get(args[3]));readoutBytes=Files.readAllBytes(Paths.get(args[4]));changedBytes=Files.readAllBytes(Paths.get(args[5]));
        ok(hash(modelBytes).equals(modelSha),"payload explicit hash");
        String source=LeasedStemPhoneGlesMixed.class.getProtectionDomain().getCodeSource().getLocation().toString();
        ok(source.equals("file:"+args[6]),"actual production JAR core loaded");
        parser();String one=sequences(false),two=sequences(true);identityAndState();inputAndLifecycle();
        System.out.println("{\"pass\":true,\"host_assertions\":"+checks+",\"events\":"+events+",\"numeric_scalars\":"+scalars
            +",\"dense_mock_calls\":"+denseCalls+",\"atol\":"+ATOL+",\"rtol\":"+RTOL
            +",\"profiles\":["+one+","+two+"],\"model_class_source\":\""+source+"\",\"phone_calls\":0,\"gpu_calls\":0"
            +",\"actual_gl_driver_executed\":false,\"internal_test_injection\":true,\"public_cpu_fallback_exists\":false"
            +",\"synthetic_sequences\":true,\"weights_trained\":false}");
    }
}
