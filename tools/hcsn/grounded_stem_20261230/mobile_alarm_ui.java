// Synthetic API 34 app, JUnit only. Never packaged or installed as an APK.
import android.app.*;
import android.content.*;
import android.os.Bundle;
import android.os.Build;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import org.json.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;
import org.robolectric.shadows.ShadowAlarmManager;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=34,manifest=Config.NONE)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
@SQLiteMode(SQLiteMode.Mode.LEGACY)
public class mobile_alarm_ui {
    // Fixed synthetic instant. No wall-clock, calendar or timezone lookup.
    static final long BASE=4102444800000L;
    static void need(boolean ok,String reason) {
        if(!ok) throw new IllegalStateException(reason);
    }
    record Entry(String tx,int epoch,int minute,boolean active) {
        Entry {
            need(tx.matches("[A-Z][A-Z0-9]{0,15}") && epoch>0 && minute>=0 && minute<1440,"entry");
        }
        String key(){ return tx+"."+epoch; }
        long trigger(){ return BASE+(long)minute*60000L; }
        public String toString(){
            return tx+"\t"+epoch+"\t"+minute+"\t"+(active?"A":"C")+"\n";
        }
    }

    public static class Clock extends Activity {
        final TreeMap<String,Entry> entries=new TreeMap<>();
        AlarmManager manager;
        AtomicFile journal;
        Context app;

        @Override public void onCreate(Bundle saved) {
            super.onCreate(saved);
            app=getApplicationContext();
            manager=app.getSystemService(AlarmManager.class);
            Path path=Path.of("alarm.tsv").toAbsolutePath();
            need(Files.isRegularFile(path,LinkOption.NOFOLLOW_LINKS),"missing private journal");
            journal=new AtomicFile(path.toFile());
            try {
                String raw=new String(journal.readFully(),StandardCharsets.US_ASCII);
                need(raw.length()<=8192,"log limit");
                if(!raw.isEmpty()) for(String line:raw.split("\n")){
                    String[] f=line.split("\t");
                    need(f.length==4 && f[3].matches("A|C"),"log shape");
                    Entry e=new Entry(f[0],Integer.parseInt(f[1]),Integer.parseInt(f[2]),f[3].equals("A"));
                    need(entries.put(e.tx(),e)==null,"duplicate transaction");
                }
                need(raw.equals(serialize()),"noncanonical log");
            } catch(IOException e){throw new IllegalStateException(e);}
        }
        String serialize(){
            StringBuilder b=new StringBuilder();
            for(Entry e:entries.values())b.append(e);
            return b.toString();
        }
        void persist() throws IOException {
            FileOutputStream f=journal.startWrite();
            try{
                f.write(serialize().getBytes(StandardCharsets.US_ASCII));
                journal.finishWrite(f);
            } catch(IOException e){journal.failWrite(f); throw e;}
        }
        PendingIntent op(Entry e) {
            Intent data=new Intent("local.demo.ring."+e.key()).setPackage(app.getPackageName());
            return PendingIntent.getBroadcast(app,0,data,PendingIntent.FLAG_IMMUTABLE);
        }
        PendingIntent show(Entry e) {
            Intent data=new Intent(app,Clock.class).setAction("local.demo.show."+e.key());
            return PendingIntent.getActivity(app,0,data,PendingIntent.FLAG_IMMUTABLE);
        }
        String action(PendingIntent p){
            return Shadows.shadowOf(p).getSavedIntent().getAction();
        }
        List<ShadowAlarmManager.ScheduledAlarm> queue(){
            return Shadows.shadowOf(manager).getScheduledAlarms();
        }
        boolean present(Entry e){
            for(var a:queue())if(action(a.operation).equals("local.demo.ring."+e.key()))return true;
            return false;
        }
        void apply(String verb,Entry e) throws IOException {
            Entry old=entries.get(e.tx());
            if(verb.equals("withdraw")){
                need(e.equals(old),"wrong active epoch");
                manager.cancel(op(e));
                need(!present(e),"still scheduled");
                entries.put(e.tx(),new Entry(e.tx(),e.epoch(),e.minute(),false));
                persist();
            }else{
                need(!present(e),"duplicate operation");
                if(verb.equals("restore")) need(e.equals(old),"uncommitted restore");
                else need(verb.equals("create") && (old==null || (!old.active() && old.epoch()<e.epoch())),
                          "unavailable transaction");
                manager.setAlarmClock(new AlarmManager.AlarmClockInfo(e.trigger(),show(e)),op(e));
                need(present(e),"missing alarm");
                if(verb.equals("create")){
                    entries.put(e.tx(),e);
                    persist();
                }
            }
        }
        JSONObject snapshot() throws JSONException {
            // Public getter first. The shadow list below is non-destructive.
            AlarmManager.AlarmClockInfo next=manager.getNextAlarmClock();
            JSONObject result=new JSONObject();
            result.put("next",next==null?JSONObject.NULL:
                       new JSONArray().put(next.getTriggerTime()).put(action(next.getShowIntent())));
            JSONArray q=new JSONArray();
            for(var s:queue()){
                AlarmManager.AlarmClockInfo info=s.getAlarmClockInfo();
                need(info!=null && s.getType()==AlarmManager.RTC_WAKEUP && s.getIntervalMs()==0,
                     "wrong alarm kind");
                need(s.getTriggerAtMs()==info.getTriggerTime(),"different trigger");
                q.put(new JSONArray().put(s.getTriggerAtMs()).put(action(s.operation)).put(action(info.getShowIntent())));
            }
            return result.put("shadow",q).put("journal",serialize());
        }
    }
    void out(String msg) {System.out.println("\nMOBILE "+msg);System.out.flush();}
    @Test public void isolated() throws Exception {
        need(Path.of("").toAbsolutePath().getFileName().toString().startsWith("mobile-alarm-") &&
             Files.isRegularFile(Path.of("owned.fixture")) && Build.VERSION.SDK_INT==34,"test environment");
        ShadowAlarmManager.setAutoSchedule(false);
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
        out("ready 34");
        for(;;) {
            String x=in.readLine();
            need(x!=null && x.length()<65,"command length");
            if(x.equals("quit"))return;
            var driver=Robolectric.buildActivity(Clock.class).setup();
            try{
                Clock a=driver.get();
                if(!x.equals("inspect")){
                    need(x.matches("(create|withdraw|restore) [A-Z][A-Z0-9]{0,15} [1-9][0-9]{0,8} [0-9]{1,4}"),
                         "fixed commands");
                    String[] f=x.split(" ");
                    Entry e=new Entry(f[1],Integer.parseInt(f[2]),Integer.parseInt(f[3]),true);
                    a.apply(f[0],e);
                }
                out(a.snapshot().toString());
            }finally{
                driver.pause().stop().destroy();
            }
        }
    }
}
