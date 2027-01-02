package org.trillionnium.hepta.local;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** HOST FIXTURE ONLY. Executes the actual inserted wrapper without Android. */
public final class OwnerLoopPatchHostProbe {
    public static void main(String[] args)throws Exception{
        if(args.length!=1||!args[0].equals("patched")&&!args[0].equals("unpatched"))
            throw new IllegalArgumentException("expected HOST fixture mode");
        CountDownLatch done=new CountDownLatch(1);boolean[] scope={false};
        GeneralAppSession.Operation operation=new GeneralAppSession.Operation(){
            @Override public void run(){
                try{GeneralAppHtpOwnerLoop.requireOwnerScope();scope[0]=true;}
                catch(IllegalStateException absent){scope[0]=false;}
                finally{done.countDown();}
            }
        };
        new GeneralAppSession().startHostFixture(operation);
        if(!done.await(5,TimeUnit.SECONDS)||scope[0]!=args[0].equals("patched"))
            throw new AssertionError("actual inserted worker wrapper did not control the HOST scope");
        System.out.println("{\"schema\":\"hepta.host-owner-loop-patch-fixture.v1\",\"passed\":true,"
                +"\"owner_scope_seen\":"+scope[0]+",\"host_fixture_only\":true,"
                +"\"actual_app_jar\":false,\"android_executed\":false}");
    }
}
