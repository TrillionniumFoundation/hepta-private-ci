package org.trillionnium.hepta.local;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
/** HOST only. The expected budget is NOT passed to this probe. Read the actual
 * budget object returned by the unchanged 032 GeneralAppTaskIntent consumer. */
public final class HiaBudgetConsumerProbe {
    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args[0]);
        String owner = new String(Files.readAllBytes(dir.resolve("OWNER.txt")), StandardCharsets.UTF_8);
        HiaBoundOwnerAdmission.Prepared prepared = HiaBoundOwnerAdmission.prepare(
            Files.readAllBytes(dir.resolve("program.hia")),
            Files.readAllBytes(dir.resolve("core.json")),
            Files.readAllBytes(dir.resolve("program.o")), owner);
        System.out.println("{\"passed\":true,\"budget_id\":\"" + prepared.intent.budget.id
            + "\",\"ttl_ms\":" + prepared.intent.budget.ttlMs
            + ",\"max_rounds\":" + prepared.intent.budget.maxRounds
            + ",\"intent_sha256\":\"" + prepared.intent.sha256
            + "\",\"owner_sha256\":\"" + prepared.intent.ownerSha256
            + "\",\"authorization_sha256\":\"" + prepared.authorization.sha256
            + "\",\"consumer\":\"hepta.general-app-intent.v2\",\"phone_calls\":0,\"handoffs\":0}");
    }
}
