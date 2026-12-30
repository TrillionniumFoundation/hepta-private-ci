package lab.offline;

import org.junit.Assert;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.shadows.ShadowLooper;
import java.io.*;
import java.nio.charset.StandardCharsets;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=35,manifest=Config.NONE)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public final class ReadTest {
    static void send(String payload) {
        System.out.println("@VIEW "+payload);System.out.flush();
    }
    @Test public void interact() throws Exception {
        Assert.assertEquals(35,RuntimeEnvironment.getApiLevel());
        try(ActivityController<ReadActivity> holder=Robolectric.buildActivity(ReadActivity.class).setup()) {
            ReadActivity app=holder.get();
            BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
            send("READY");
            for(int n=0;n<=532;n++) {
                String mode=in.readLine();
                if("EXIT".equals(mode))return;
                Assert.assertTrue(mode.matches("stable|move|late|missing|duplicate|disabled|wrong_listener|discord|coherent_error"));
                app.start(mode);
                send(app.observe(false));
                for(int step=0;step<=32;step++) {
                    String a=in.readLine();
                    if("END".equals(a)) {
                        Assert.assertTrue(app.observe(false).startsWith("T,1,Time tools,"));
                        send("RESET "+app.callbacks);
                        break;
                    }
                    Assert.assertTrue(step<32);
                    if("READ".equals(a)) {send(app.observe(true));continue;}
                    Assert.assertTrue(a.matches("[0-9]{1,3} [0-9]{1,3}"));
                    String[] xy=a.split(" ");
                    int prev=app.callbacks;
                    app.touch(Integer.parseInt(xy[0]),Integer.parseInt(xy[1]));
                    ShadowLooper.runUiThreadTasks();
                    Assert.assertEquals(prev+1,app.callbacks);
                    app.settled();
                    send(app.observe(false));
                }
            }
            Assert.fail("too many cases");
        }
    }
}
