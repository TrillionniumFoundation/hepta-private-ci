package org.trillionnium.hepta.local;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.trillionnium.hepta.mobi048.StrictJson;

/** Replays only original production verification against a pinned read-only collection. */
public final class Mobi048ActualArchiveReplay {
    private static void need(boolean value,String message)throws IOException {
        if(!value) throw new IOException(message);
    }
    private static String text(byte[] bytes)throws Exception {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes)).toString();
    }
    @SuppressWarnings("unchecked")
    private static Map<String,Object> object(Object value)throws IOException {
        need(value instanceof Map,"object required"); return (Map<String,Object>)value;
    }
    private static final class ReadOnlyStore implements RecoveryJournalTransaction.Store {
        private final Map<String,byte[]> present=new LinkedHashMap<String,byte[]>();
        private final Set<String> observedAbsent=new HashSet<String>();
        private final Set<String> archiveInventory=new HashSet<String>();
        private final String archivePrefix;
        int reads,pendingChecks;
        ReadOnlyStore(Map<String,Object> manifest)throws Exception {
            String tx=(String)manifest.get("transaction_id");
            need(tx!=null&&tx.matches("[0-9a-f]{32}"),"transaction ID required");
            archivePrefix="session-acknowledgements/"+tx+"/";
            need(Boolean.TRUE.equals(manifest.get("complete_archive_inventory_observed"))
                &&Boolean.TRUE.equals(manifest.get("pending_barrier_absence_observed")),
                "explicit original collection absence proof required");
            for(Object item:(List<?>)manifest.get("records")){
                Map<String,Object> row=object(item);String logical=(String)row.get("logical_name");
                need(logical!=null&&!present.containsKey(logical),"duplicate logical record");
                Path p=Paths.get((String)row.get("path"));
                byte[] raw=Files.readAllBytes(p);
                need(raw.length<=65536&&raw.length==((Number)row.get("bytes")).intValue()
                    &&RecoveryJournalTransaction.sha(raw).equals(row.get("sha256")),"collected record changed");
                present.put(logical,raw);
                if(logical.startsWith(archivePrefix))archiveInventory.add(logical);
            }
            for(Object name:(List<?>)manifest.get("observed_absent")){
                need(name instanceof String&&!present.containsKey(name)&&observedAbsent.add((String)name),
                    "ambiguous observed absence");
            }
            need(observedAbsent.size()==3
                &&observedAbsent.contains(RecoveryJournalTransaction.LATCH)
                &&observedAbsent.contains(RecoveryJournalTransaction.ACTIVE+".bak")
                &&observedAbsent.contains(RecoveryJournalTransaction.ACTIVE+".new"),
                "complete observed sidecar absence required");
            need(present.containsKey(RecoveryJournalTransaction.ACTIVE),"active bytes required");
            need(archiveInventory.size()==((Number)manifest.get("archive_file_count")).intValue(),
                "complete recorded archive inventory required");
        }
        public byte[] read(String name)throws Exception {
            reads++;
            byte[] raw=present.get(name);
            if(raw!=null)return raw.clone();
            if(observedAbsent.contains(name))return null;
            if(name.startsWith(archivePrefix)
                &&name.substring(archivePrefix.length()).matches("original-[0-9]{3}\\.bin")
                &&!archiveInventory.contains(name))return null;
            throw new IOException("unobserved read outside collected closure: "+name);
        }
        public List<String> pendingBarriers(){pendingChecks++;return Collections.emptyList();}
        public void create(String n,byte[] b){throw new UnsupportedOperationException("read-only replay");}
        public void replaceActive(byte[] a,byte[] b,String tx){throw new UnsupportedOperationException("read-only replay");}
        public void removeIfEqual(String n,byte[] b){throw new UnsupportedOperationException("read-only replay");}
        public void sync(){throw new UnsupportedOperationException("read-only replay");}
    }
    public static void main(String[] args)throws Exception {
        need(args.length==1,"one exact collection manifest");
        Map<String,Object> manifest=StrictJson.object(text(Files.readAllBytes(Paths.get(args[0]))));
        need("hepta024.readonly-original-recovery-replay-input.v1".equals(manifest.get("schema")),
            "manifest schema required");
        ReadOnlyStore store=new ReadOnlyStore(manifest);
        int uid=((Number)manifest.get("uid")).intValue();String tx=(String)manifest.get("transaction_id");
        byte[] active=store.read(RecoveryJournalTransaction.ACTIVE);
        RecoveryJournalTransaction.Proof proof=RecoveryJournalTransaction.verifyReady(store,uid,tx,active);
        Map<String,Object> alternate=StrictJson.object(text(active));
        Map<String,Object> idle=MobiMindContract.jsonObject(active);
        Mobi048RecoveryContract.idle(idle,uid,proof);
        byte[] history=store.read("session-acknowledgements/"+tx+"/HISTORICAL.json");
        need(RecoveryJournalTransaction.sha(history).equals(idle.get("historical_evidence_sha256")),
            "actual historical bytes hash differs");
        need(store.pendingChecks>0&&store.reads>0,"original verifier did not read closure");
        Path expected=Paths.get((String)manifest.get("production_jar")).toRealPath();
        for(Class<?> c:new Class<?>[]{RecoveryJournalTransaction.class,RecoveryQuiescence.class,
                Mobi048RecoveryContract.class,MobiMindContract.class,StrictJson.class}){
            Path origin=Paths.get(c.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath();
            need(expected.equals(origin),"production class shadowed: "+c.getName());
        }
        System.out.println("{\"pass\":true,\"production_verifyReady_executed\":true,"
            +"\"production_idle_predicate_executed\":true,\"production_archive_and_quiescence_chain_verified\":true,"
            +"\"original_history_bytes_hash_verified\":true,\"old_native_cleanup\":\"unknown\","
            +"\"historical_native_cleanup_verified_by_host\":false,\"phone_operations\":0,"
            +"\"production_json_parser\":\"MobiMindContract.jsonObject\","
            +"\"actual_idle_wall_number_type\":\""+idle.get("updated_wall_ms").getClass().getName()+"\","
            +"\"prior_reader_wall_number_type\":\""+alternate.get("updated_wall_ms").getClass().getName()+"\","
            +"\"store_write_methods_unavailable\":true,\"read_count\":"+store.reads
            +",\"pending_inventory_checks\":"+store.pendingChecks+"}");
    }
}
