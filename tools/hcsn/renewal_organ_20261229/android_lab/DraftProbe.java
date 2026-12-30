package org.hepta.research.draftlab1229;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Intent;
import android.os.Bundle;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import org.json.JSONArray;
import org.json.JSONObject;

/** Only the four published synthetic entries from task_example.json are admitted. */
public final class DraftProbe extends Instrumentation {
    private static final String PIN =
            "15bf50128246c0ca8c91c495c7b2690d1e7ceca7c5afe8c1cd2e371f3925fbe4";
    private static final int OCTETS=452;
    private static final String HEX="0123456789abcdef";
    private String payload;

    private static void check(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private static String digest(byte[] data) throws Exception {
        StringBuilder sb=new StringBuilder(64);
        for (byte b : MessageDigest.getInstance("SHA-256").digest(data)) {
            sb.append(HEX.charAt((b&255)>>>4)).append(HEX.charAt(b&15));
        }
        return sb.toString();
    }

    private static String canonical(List<DraftActivity.Draft> rows) {
        StringBuilder s=new StringBuilder("[");
        for (int i=0; i<rows.size(); ++i) {
            if (i>0) s.append(',');
            DraftActivity.Draft r=rows.get(i);
            s.append("{\"method\":").append(JSONObject.quote(r.method));
            s.append(",\"parameters\":{");
            int n=0;
            for (Map.Entry<String,String> e : r.parameters.entrySet()) {
                if (n++>0) s.append(',');
                s.append(JSONObject.quote(e.getKey())).append(':').append(JSONObject.quote(e.getValue()));
            }
            s.append("},\"service\":").append(JSONObject.quote(r.service)).append('}');
        }
        return s.append(']').toString();
    }

    private static List<DraftActivity.Draft> parse(String hex) throws Exception {
        check(hex!=null && hex.length()==2*OCTETS);
        byte[] raw=new byte[OCTETS];
        for (int i=0; i<OCTETS; ++i) {
            int h=HEX.indexOf(hex.charAt(2*i));
            int l=HEX.indexOf(hex.charAt(2*i+1));
            check(h>=0 && l>=0);
            raw[i]=(byte)((h<<4)|l);
        }
        check(PIN.equals(digest(raw)));
        String text=new String(raw,StandardCharsets.UTF_8);
        JSONArray input=new JSONArray(text);
        check(input.length()==4);
        List<DraftActivity.Draft> rows=new ArrayList<DraftActivity.Draft>();
        for (int i=0; i<input.length(); ++i) {
            JSONObject obj=input.getJSONObject(i);
            check(obj.length()==3 && obj.get("service") instanceof String
                    && obj.get("method") instanceof String);
            JSONObject fields=obj.getJSONObject("parameters");
            TreeMap<String,String> values=new TreeMap<String,String>();
            Iterator<String> keys=fields.keys();
            while (keys.hasNext()) {
                String name=keys.next();
                check(fields.get(name) instanceof String);
                check(values.put(name,fields.getString(name))==null);
            }
            check(values.size()==(i==2 ? 4 : 2));
            rows.add(new DraftActivity.Draft(obj.getString("service"),obj.getString("method"),values));
        }
        check(text.equals(canonical(rows)));
        return rows;
    }

    private abstract static class Ui implements Runnable {
        volatile boolean passed;
        abstract void execute() throws Exception;
        @Override public final void run() {
            try {
                execute();
                passed=true;
            } catch (Throwable ignored) {
                passed=false;
            }
        }
    }

    private void ui(Ui step) {
        runOnMainSync(step);
        check(step.passed);
    }

    private void report(boolean ok,String message) {
        Bundle result=new Bundle();
        result.putString("proof",message);
        finish(ok ? Activity.RESULT_OK : Activity.RESULT_CANCELED,result);
    }

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        try {
            payload=args==null ? null : args.getString("payload");
            start();
        } catch (Throwable ignored) {
            report(false,"FAIL stage=payload");
        }
    }

    @Override public void onStart() {
        String stage="payload";
        String proof=null;
        DraftActivity opened=null;
        try {
            final List<DraftActivity.Draft> input=parse(payload);
            payload=null;
            stage="launch";
            Intent own=new Intent(getTargetContext(),DraftActivity.class);
            own.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS);
            opened=(DraftActivity)startActivitySync(own);
            check(opened!=null);
            final DraftActivity form=opened;
            waitForIdleSync();
            stage="prepare";
            ui(new Ui() {
                @Override void execute() throws Exception { form.prepare(); }
            });
            for (int i=0; i<input.size(); ++i) {
                final int index=i;
                stage="fill";
                ui(new Ui() {
                    @Override void execute() { form.fill(input.get(index),index); }
                });
                waitForIdleSync();
                stage="click";
                ui(new Ui() {
                    @Override void execute() { form.clickAndVerify(index); }
                });
            }
            stage="reopen";
            final List<DraftActivity.Draft> observed=new ArrayList<DraftActivity.Draft>();
            final int[] clicks=new int[1];
            ui(new Ui() {
                @Override void execute() {
                    observed.addAll(form.readBack());
                    clicks[0]=form.clickCount();
                }
            });
            stage="compare";
            check(observed.size()==input.size() && clicks[0]==input.size());
            int matched=0;
            int fields=0;
            for (int i=0; i<input.size(); ++i) {
                DraftActivity.Draft r=observed.get(i);
                check(r.same(input.get(i)));
                ++matched;
                fields+=r.parameters.size();
            }
            String hash=digest(canonical(observed).getBytes(StandardCharsets.UTF_8));
            check(PIN.equals(hash) && fields==10 && matched==4);
            proof="PASS records="+observed.size()+" fields="+fields+" clicks="+clicks[0]
                    +" reopened=1 matched="+matched+" sha256="+hash;
        } catch (Throwable ignored) {
            proof=null;
        } finally {
            payload=null;
            if (opened!=null) {
                final DraftActivity cleanup=opened;
                try {
                    ui(new Ui() {
                        @Override void execute() {
                            try {
                                cleanup.dispose();
                            } finally {
                                cleanup.finishAndRemoveTask();
                            }
                        }
                    });
                } catch (Throwable ignored) {
                    stage="cleanup";
                    proof=null;
                }
            }
        }
        report(proof!=null,proof==null ? "FAIL stage="+stage : proof);
    }
}
