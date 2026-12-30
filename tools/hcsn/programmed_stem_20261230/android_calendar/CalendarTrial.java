import java.io.*;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;

// One sealed lab fixture in a fresh, exclusive working directory.
// No Android services, application data, command execution, or network APIs.
public final class CalendarTrial {
    private static final int N = 11, OFFSET = 480, MAGIC = 0x48434131, STATE = 0x48435331;
    private static final int SET=1, QUERY=2, REMOVE=3, ALARM=1, CALENDAR=2;
    private static final int OP=0, KIND=1, DAY=2, CLOCK=3, START=4, END=5, DURATION=6;
    private static final String SOURCE = "eebdff55fb8fb7638abbb384ffc3c694805f2aef7b2ae17c4fde8908e2be3ea3";
    private static final String PAYLOAD = "a698eabcce0e3f288bb21f94bbbc47d4b3c44cacacc7050ffaa03c42f00864aa";
    private static final String PREFIX = "{\"schema\":\"hepta.calendar.hca1.receipt.v1\","
        + "\"authority\":\"DENY_ALL\",\"executed\":false,\"external_actions\":0,";
    private final int[][] requests = new int[N][7];
    private final byte[][] titles = new byte[N][];
    private final File dir = new File("hca-trial-v1");
    private final ArrayList<File> owned = new ArrayList<File>();
    private int reads, writes, tamper, stale;
    private String wireHash;

    private static void require(boolean ok) throws IOException {
        if (!ok) throw new IOException("invalid");
    }
    private static byte[] sha(byte[] b) throws Exception {
        return MessageDigest.getInstance("SHA-256").digest(b);
    }
    private static String hex(byte[] b) {
        String digits = "0123456789abcdef";
        StringBuilder h = new StringBuilder();
        for (byte v : b) h.append(digits.charAt((v & 255) >> 4)).append(digits.charAt(v & 15));
        return h.toString();
    }
    private static byte[] take(DataInputStream in, int n) throws IOException {
        require(n >= 0 && n <= 2048);
        byte[] b = new byte[n];
        in.readFully(b);
        return b;
    }
    private static byte[] title(DataInputStream in) throws IOException {
        int n = in.readUnsignedByte();
        require(n <= 96);
        byte[] b = take(in, n);
        String s = new String(b, "UTF-8");
        require(Arrays.equals(b, s.getBytes("UTF-8")));
        for (int i=0; i<s.length(); i++) require(!Character.isISOControl(s.charAt(i)));
        return b;
    }
    private static void validateRecord(int kind, int start, int end, byte[] b) throws IOException {
        require(start >= 15778080 && start < 68374080);
        if (kind == ALARM) require(end == -1 && b.length == 0);
        else require(kind == CALENDAR && end > start && end-start <= 1440 && b.length > 0);
    }

    private void parse() throws Exception {
        // The exact 317 bytes and EOF must arrive before mkdir. No path comes from stdin.
        DataInputStream stdin = new DataInputStream(new BufferedInputStream(System.in));
        byte[] packet = take(stdin, 317);
        require(stdin.read() == -1);
        wireHash = hex(sha(packet));
        DataInputStream frame = new DataInputStream(new ByteArrayInputStream(packet));
        require(frame.readInt() == MAGIC && frame.readInt() == 277);
        byte[] payload = take(frame, 277), trailer = take(frame, 32);
        require(Arrays.equals(sha(payload), trailer) && PAYLOAD.equals(hex(trailer)));
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(payload));
        require(in.readUnsignedByte() == N && in.readUnsignedShort() == OFFSET);
        require(SOURCE.equals(hex(take(in, 32))));
        for (int i=0; i<N; i++) {
            require(in.readUnsignedByte() == i+1);
            int[] q = requests[i];
            q[OP] = in.readUnsignedByte();
            q[KIND] = in.readUnsignedByte();
            q[DAY] = in.readInt();
            q[CLOCK] = in.readShort();
            q[START] = in.readInt();
            q[END] = in.readInt();
            q[DURATION] = in.readShort();
            byte[] t = titles[i] = title(in);
            require(q[KIND] == ALARM || q[KIND] == CALENDAR);
            require(q[DAY] == -1 || (q[DAY] >= 10957 && q[DAY] < 47482));
            if (q[START] == -1) require(q[CLOCK] == -1);
            else {
                require(q[START] >= 15778080 && q[START] < 68374080);
                int local = q[START] + OFFSET;
                require(q[DAY] == local/1440 && q[CLOCK] == local%1440);
            }
            if (q[OP] == SET) {
                validateRecord(q[KIND], q[START], q[END], t);
                require(q[DURATION] == (q[KIND] == ALARM ? 0 : q[END]-q[START]));
            } else {
                require(q[END] == -1 && q[DURATION] == 0);
                if (q[OP] == QUERY) require(q[START] == -1 && t.length == 0);
                else require(q[OP] == REMOVE && (q[START] >= 0 || t.length > 0));
            }
        }
        require(in.read() == -1);
    }

    // A row contains kind, start, end, title length and bytes. Slot zero stays empty.
    // Array length minus one is the last assigned ID, even after a deletion.
    private static byte[] record(int kind, int start, int end, byte[] t) throws IOException {
        validateRecord(kind, start, end, t);
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(b);
        out.writeByte(kind);
        out.writeInt(start);
        out.writeInt(end);
        out.writeByte(t.length);
        out.write(t);
        return b.toByteArray();
    }
    private static int number(byte[] b, int i) {
        return (b[i]<<24) | ((b[i+1]&255)<<16) | ((b[i+2]&255)<<8) | (b[i+3]&255);
    }
    private static boolean match(byte[] r, int[] q, byte[] t) {
        return r != null && r[0] == q[KIND]
            && (q[DAY] < 0 || (number(r,1)+OFFSET)/1440 == q[DAY])
            && (q[START] < 0 || number(r,1) == q[START])
            && (t.length == 0 || Arrays.equals(t, Arrays.copyOfRange(r,10,r.length)));
    }
    private static boolean collides(byte[] r, int[] q) {
        if (r == null || r[0] != q[KIND]) return false;
        return r[0] == ALARM ? number(r,1) == q[START]
            : number(r,1) < q[END] && q[START] < number(r,5);
    }
    private static byte[] encode(byte[][] table) throws IOException {
        int n = 0;
        for (byte[] r : table) if (r != null) n++;
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(b);
        out.writeInt(STATE);
        out.writeByte(table.length-1);
        out.writeByte(n);
        for (int i=1; i<table.length; i++) {
            if (table[i] != null) {
                out.writeByte(i);
                out.write(table[i]);
            }
        }
        return b.toByteArray();
    }
    private static byte[][] decode(byte[] body) throws IOException {
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(body));
        require(in.readInt() == STATE);
        int serial = in.readUnsignedByte(), count = in.readUnsignedByte(), prev = 0;
        require(serial <= N && count <= serial);
        byte[][] table = new byte[serial+1][];
        for (int j=0; j<count; j++) {
            int id = in.readUnsignedByte();
            require(id > prev && id <= serial);
            prev = id;
            table[id] = record(in.readUnsignedByte(), in.readInt(), in.readInt(), title(in));
        }
        require(in.read() == -1 && Arrays.equals(body, encode(table)));
        return table;
    }

    private File save(byte[] body, byte[] trailer, boolean probe) throws Exception {
        File f = new File(dir, "s" + owned.size() + ".bin");
        require(f.createNewFile());
        owned.add(f);
        try (FileOutputStream fio = new FileOutputStream(f);
             DataOutputStream out = new DataOutputStream(fio)) {
            out.writeInt(body.length);
            out.write(body);
            out.write(trailer);
            out.flush();
            fio.getFD().sync();
        }
        if (!probe) writes++;
        return f;
    }
    private byte[][] load(File f, byte[] anchor) throws Exception {
        try (DataInputStream in = new DataInputStream(new FileInputStream(f))) {
            byte[] body = take(in, in.readInt()), trailer = take(in, 32);
            require(in.read() == -1);
            if (!Arrays.equals(sha(body), trailer)) throw new IOException("checksum");
            if (!Arrays.equals(trailer, anchor)) throw new IOException("anchor");
            byte[][] table = decode(body);
            reads++;
            return table;
        }
    }
    private void reject(File f, byte[] anchor, String why) throws Exception {
        try {
            load(f, anchor);
        } catch (IOException e) {
            if (why.equals(e.getMessage())) return;
            throw e;
        }
        throw new IOException("undetected");
    }
    private void probes(byte[] original, byte[] anchor, File old) throws Exception {
        byte[] other = original.clone();
        other[11] ^= 1; // One minute in the first alarm record, still a valid state.
        decode(other);
        reject(save(other, anchor, true), anchor, "checksum");
        tamper++;
        reject(save(other, sha(other), true), anchor, "anchor");
        tamper++;
        reject(old, anchor, "anchor");
        stale++;
    }

    private String trial() throws Exception {
        File[] journal = new File[N+1];
        byte[][] anchors = new byte[N+1][];
        byte[] initial = encode(new byte[1][]);
        anchors[0] = sha(initial);
        File head = journal[0] = save(initial, anchors[0], false);
        require(load(head, anchors[0]).length == 1);
        int depth = 0;
        StringBuilder events = new StringBuilder(), undo = new StringBuilder();
        for (int i=0; i<N; i++) {
            byte[][] table = load(head, anchors[depth]);
            int[] q = requests[i];
            byte[] t = titles[i];
            boolean conflict = false, changed = false;
            int hits = 0, target = 0;
            for (int j=1; j<table.length; j++) {
                if (q[OP] == SET && collides(table[j],q)) conflict = true;
                if (match(table[j],q,t)) { hits++; target = j; }
            }
            String outcome;
            if (q[OP] == SET) {
                if (conflict) outcome = "conflict";
                else {
                    int next = table.length;
                    table = Arrays.copyOf(table, next+1);
                    table[next] = record(q[KIND], q[START], q[END], t);
                    outcome = "added";
                    changed = true;
                }
            } else if (q[OP] == QUERY) outcome = "listed";
            else if (hits != 1) outcome = hits == 0 ? "not_found" : "ambiguous";
            else {
                table[target] = null;
                outcome = "removed";
                changed = true;
            }
            if (changed) {
                byte[] body = encode(table);
                anchors[++depth] = sha(body);
                head = journal[depth] = save(body, anchors[depth], false);
                if (depth == 1) probes(body, anchors[depth], journal[0]);
            }
            table = load(head, anchors[depth]);
            if (i != 0) events.append(',');
            events.append("{\"index\":").append(i+1)
                  .append(",\"outcome\":\"").append(outcome).append("\",\"visible_ids\":[");
            boolean first = true;
            for (int j=1; j<table.length; j++) {
                byte[] r = table[j];
                if (r == null || (q[OP] == QUERY && !match(r,q,t))) continue;
                if (!first) events.append(',');
                events.append('"').append(r[0] == ALARM ? 'A' : 'C').append(j).append('"');
                first = false;
            }
            events.append("],\"state_sha256\":\"").append(hex(sha(encode(table)))).append("\"}");
        }
        // Read the head and its exact predecessor, write a new version, reopen and compare.
        for (int i=depth; i>0; i--) {
            load(head, anchors[i]);
            byte[] prior = encode(load(journal[i-1], anchors[i-1]));
            head = save(prior, anchors[i-1], false);
            byte[] restored = encode(load(head, anchors[i-1]));
            require(Arrays.equals(prior, restored));
            if (i != depth) undo.append(',');
            undo.append('"').append(hex(sha(restored))).append('"');
        }
        require(Arrays.equals(initial, encode(load(head, anchors[0]))));
        require(tamper == 2 && stale == 1);
        return PREFIX + "\"status\":\"ok\",\"requests\":" + N
            + ",\"source_sha256\":\"" + SOURCE + "\",\"wire_sha256\":\"" + wireHash
            + "\",\"payload_sha256\":\"" + PAYLOAD + "\",\"observations\":[" + events
            + "],\"undo_count\":" + depth + ",\"restored_sha256\":[" + undo
            + "],\"verified_file_reads\":" + reads + ",\"state_files\":" + writes
            + ",\"tamper_probes\":2,\"tamper_rejected\":" + tamper
            + ",\"stale_snapshot_rejected\":" + stale + ",\"final_records\":0,";
    }

    private String run() throws Exception {
        parse();
        require(dir.mkdir()); // Never enter or remove a preexisting path.
        String result;
        try {
            result = trial();
        } finally {
            boolean clean = true;
            for (File f : owned) clean &= f.delete();
            clean &= dir.delete();
            require(clean && !dir.exists());
        }
        return result + "\"owned_files_remaining\":0,\"owned_directory_removed\":true}";
    }
    public static void main(String[] args) {
        try {
            require(args.length == 0);
            System.out.println(new CalendarTrial().run());
        } catch (Exception ignored) {
            System.out.println(PREFIX + "\"status\":\"rejected\"}");
        }
    }
}
