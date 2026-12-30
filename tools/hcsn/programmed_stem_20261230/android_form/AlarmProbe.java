package lab.hepta.stem.fbx8d37;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import android.view.ContextThemeWrapper;
import java.io.InputStream;

/** One self-test result. No intents, Binder endpoints or arbitrary test commands. */
public final class AlarmProbe extends Instrumentation implements Runnable {
    private static final String SELF="lab.hepta.stem.fbx8d37";
    private static final String HEADER="{\"schema\":\"hepta.lab.android-form.v1\","+
        "\"authority\":\"DENY_ALL\",\"external_actions\":0,\"system_input\":false";
    private volatile String stage="package";
    private volatile LabDigits digits;
    private volatile String measured;

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        start();
    }

    @Override public void onStart() {
        Bundle report=new Bundle();
        int status=Activity.RESULT_CANCELED;
        try {
            Context self=getContext();
            if (!SELF.equals(self.getPackageName()) || !SELF.equals(getTargetContext().getPackageName()))
                throw new IllegalStateException();
            stage="fixture";
            try (InputStream in=self.getAssets().open("fixture.hmdg")) {
                digits=new LabDigits(in);
            }
            stage="ui";
            runOnMainSync(this);
            if (measured==null) throw new IllegalStateException();
            report.putString("hepta",HEADER+",\"ok\":true,"+digits.readout+","+measured+"}");
            status=Activity.RESULT_OK;
        } catch (Throwable failure) {
            report.putString("hepta",HEADER+",\"ok\":false,\"stage\":\""+stage+"\"}");
        }
        finish(status,report);
    }

    @Override public void run() {
        try {
            Context self=new ContextThemeWrapper(getTargetContext(),android.R.style.Theme_Material_Light_NoActionBar);
            measured=AlarmPanel.run(self,digits);
        } catch (Throwable failure) {
            stage="ui."+failure.getClass().getSimpleName();
        }
    }
}
