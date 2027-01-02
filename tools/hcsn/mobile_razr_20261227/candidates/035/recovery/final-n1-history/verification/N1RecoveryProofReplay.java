package org.trillionnium.hepta.background;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Map;
import java.util.TreeMap;
import org.json.JSONObject;
/** Pure HOST replay of completed original runtime contracts. No Android reads. */
public final class N1RecoveryProofReplay {
    static byte[] read(Path p)throws Exception{return Files.readAllBytes(p);}
    static JSONObject object(Path p)throws Exception{return GeneralAppContract.object(read(p));}
    public static void main(String[] args)throws Exception{
        Path actual=Paths.get(args[0]),original=Paths.get(args[1]);
        byte[] journal=read(actual.resolve("01-retired-journal.json"));
        JSONObject done=object(actual.resolve("02-continuation-RESULT.json"));
        JSONObject proof=object(actual.resolve("03-absence-proof.json"));
        byte[] originBytes=read(actual.resolve("04-never-effective-origin.json"));
        Map<String,byte[]> files=new TreeMap<String,byte[]>();
        String[] names={"RESULT.json","RESOURCE-RESULT.json","DISPLAY-CLOSE.json","BROKER-DRAIN.json",
                "broker-output-stream.txt","broker-output.txt",GeneralAppHcsnPreNativeEvidence.CLEANUP_FILE};
        String[] paths={"01-RESULT.json","02-RESOURCE-RESULT.json","05-DISPLAY-CLOSE.json","06-BROKER-DRAIN.json",
                "08-broker-output.txt","08-broker-output.txt","12-LEASED-HTP-CLEANUP.json"};
        for(int i=0;i<names.length;i++)files.put(names[i],read(original.resolve(paths[i])));
        files.put(GeneralAppHcsnPreNativeEvidence.CONFIG_FILE,read(actual.resolve("05-HCSN-RUNTIME-CONFIG.json")));
        GeneralAppContract.Lease lease=new GeneralAppContract.Lease(journal,10481);
        long started=done.getLong("checker_started_elapsed_ms"),retired=done.getLong("retirement_elapsed_ms");
        GeneralAppNeverEffectiveOrigin origin=GeneralAppNeverEffectiveOrigin.read(originBytes,lease,86,started,
                (name,max)->{byte[] bytes=files.get(name);GeneralAppContract.need(bytes!=null&&bytes.length<=max,"HOST_ORIGINAL_BOUND");return bytes.clone();});
        GeneralAppNeverEffectiveRecovery.requireRecovery(proof,lease,origin,done.getString("request_id"),86,started,retired);
        GeneralAppContract.need(GeneralAppContract.sha(journal).equals(done.getString("retired_journal_sha256"))
                &&origin.sha256.equals(done.getString("never_effective_origin_sha256")),"HOST_RECOVERY_BYTES");
        System.out.println(new JSONObject().put("schema","hepta.n1-completed-original-contract-replay.v1")
                .put("passed",true).put("task_id",lease.task).put("generation",lease.generation)
                .put("original_expiry_elapsed_ms",lease.expires).put("retirement_elapsed_ms",retired)
                .put("proof_deadline_elapsed_ms",proof.getLong("deadline_elapsed_ms")).put("phone_calls",0).toString());
    }
}
