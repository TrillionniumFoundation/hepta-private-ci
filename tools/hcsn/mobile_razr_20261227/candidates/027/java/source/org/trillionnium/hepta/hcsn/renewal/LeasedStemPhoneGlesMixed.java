package org.trillionnium.hepta.hcsn.renewal;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/**
 * Mixed numerical consumer of the original 2x64 payload.
 * The original ten dense operations plus one independent phone readout run on Adreno FP32. Normalization,
 * nonlinear recurrence, slow memory, receipt frontier and clocks remain F64.
 * Owns no Android input, model adoption, Cell lease or HIA authority.
 */
public strictfp final class LeasedStemPhoneGlesMixed implements AutoCloseable {
    public static final int INPUTS = 32, WIDTH = 64, LAYERS = 2, OUTPUTS = 28;
    public static final int MODES = 15, FEATURES = 71, STATE_VALUES = 316;
    public static final String BACKEND = "adreno-gles31-stem-plus-phone-readout-f64-state-v1";
    public static final String PHONE_HEAD_ABI = "hepta.phone-effect-support-28x71.v1";
    private static final int PHONE_DENSE_SLOT = 20;
    private final String phoneHeadSha,phoneHeadId;
    private final LeasedStemDenseKernel kernel;
    private final Thread owner = Thread.currentThread();
    private enum Life { IDLE, RUNNING, RETIRED, CLOSED }
    private final java.util.concurrent.atomic.AtomicReference<Life> life =
            new java.util.concurrent.atomic.AtomicReference<>(Life.IDLE);
    private volatile boolean cleanupKnown;
    private static final String[] ARRAY_NAMES = names();
    private final double[][] arrays;
    private final double dtMin, dtMax, eps, initialBoundary, initialReady, residualScale;
    private final boolean exactReceipt;
    private final String[] origin;
    private final String corePayloadSha, coreId, identity, runtimeProfile;

    private LeasedStemPhoneGlesMixed(double[][] values, double[] config, boolean receipt,
                          String[] metadata, String payloadCoreSha, byte[] readoutBytes,
                          LeasedStemDenseKernel dense,String phoneSha) {
        kernel = dense;
        arrays = values;
        dtMin = config[0]; dtMax = config[1]; eps = config[2];
        initialBoundary = config[3]; initialReady = config[4]; residualScale = config[5];
        exactReceipt = receipt; origin = metadata.clone(); corePayloadSha = payloadCoreSha;
        runtimeProfile = (dense instanceof LeasedStemHtpDense
                ? "htp-custom-scalar-f32-input-and-dense-f64-state-StrictMath-v1\n"
                : "gles31-f32-input-and-dense-f64-state-StrictMath-v1\n")
                + dense.runtimeProfile() + "\n" + property("java.vm.name") + "\n" + property("java.vm.version") + "\n"
                + property("java.runtime.version") + "\n" + property("os.arch");
        coreId = identity("HCSNLSG1-PHONE-RUNTIME-CORE", payloadCoreSha, runtimeProfile);
        phoneHeadSha=phoneSha;
        phoneHeadId=identity("HCSN-PHONE-EFFECT-HEAD",coreId,PHONE_HEAD_ABI,phoneSha);
        identity = identity("HCSNLSG1-PHONE-COMBINED-MODEL", coreId, metadata[6], hex(digest(readoutBytes)),phoneHeadId);
    }

    /** Explicit shared mode. The one lease serves original stem and separate phone head. */
    public static LeasedStemPhoneGlesMixed loadShared(byte[] input,String expectedSha256,
            byte[] phoneBytes,String phoneSha,Class<?> boundLegacyGpu,long originalDeadlineNanos) {
        remaining(originalDeadlineNanos);
        final double[] phone=readPhone(phoneBytes,phoneSha);
        return load(input,expectedSha256,phoneSha,new LeasedStemDenseKernel.Factory() {
            @Override public LeasedStemDenseKernel create(double[][] values,long deadline) {
                return LeasedStemPhoneAdrenoDense.shared(values,phone,deadline,boundLegacyGpu);
            }
        },originalDeadlineNanos);
    }
    /**
     * Explicit HTP path. The original App Binding retains owner before this factory
     * may allocate or open native resources; failed construction never loses it.
     */
    public static LeasedStemPhoneGlesMixed loadHtp(byte[] input,String expectedSha256,
            byte[] phoneBytes,String phoneSha,LeasedStemHtpDense owner,
            long originalOpenMonoNanos,long originalOpenElapsedMillis) {
        remaining(originalOpenMonoNanos);
        require(owner!=null&&originalOpenElapsedMillis>0,"original HTP owner and open bound required");
        final double[] phone=readPhone(phoneBytes,phoneSha);
        return load(input,expectedSha256,phoneSha,new LeasedStemDenseKernel.Factory() {
            @Override public LeasedStemDenseKernel create(double[][] values,long deadline) {
                return owner.open(values,phone,deadline,originalOpenElapsedMillis);
            }
        },originalOpenMonoNanos);
    }
    /** Explicit standalone numeric process only; no shared-mode fallback. */
    public static LeasedStemPhoneGlesMixed loadStandalone(byte[] input,String expectedSha256,
            byte[] phoneBytes,String phoneSha,long originalDeadlineNanos) {
        remaining(originalDeadlineNanos);
        final double[] phone=readPhone(phoneBytes,phoneSha);
        return load(input,expectedSha256,phoneSha,new LeasedStemDenseKernel.Factory() {
            @Override public LeasedStemDenseKernel create(double[][] values,long deadline) {
                return LeasedStemPhoneAdrenoDense.standalone(values,phone,deadline);
            }
        },originalDeadlineNanos);
    }
    private static double[] readPhone(byte[] bytes,String expectedSha) {
        require(bytes!=null&&bytes.length==28*71*4,"separate complete phone F32 readout");
        require(expectedSha!=null&&expectedSha.matches("[0-9a-f]{64}"),"explicit phone head digest");
        byte[] raw=bytes.clone();require(hex(digest(raw)).equals(expectedSha),"phone readout digest mismatch");
        ByteBuffer b=ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN);double[] result=new double[28*71];
        for(int i=0;i<result.length;i++) {
            result[i]=b.getFloat();require(finite(result[i]),"finite phone coefficient");
            int row=i/71,column=i%71;
            if(row<21||row>23||column==68||column==69)
                require(result[i]==0,"phone protected rows and receipt columns");
        }
        return result;
    }
    /** Internal seam for HOST numerical tests, not a public CPU implementation. */
    private static LeasedStemPhoneGlesMixed load(byte[] input,String expectedSha256,String phoneSha,
                                            LeasedStemDenseKernel.Factory factory,long originalDeadlineNanos) {
        remaining(originalDeadlineNanos);
        require(input != null && input.length >= 150000 && input.length <= 262144,
                "bounded complete model payload required");
        require(expectedSha256 != null && expectedSha256.matches("[0-9a-f]{64}"),
                "explicit payload SHA256 required");
        byte[] raw = input.clone();
        require(hex(digest(raw)).equals(expectedSha256), "model payload digest mismatch");
        Reader r = new Reader(raw);
        require(Arrays.equals(r.bytes(8), "HCSNLSJ1".getBytes(StandardCharsets.US_ASCII)),
                "model format");
        require(r.integer() == 1, "model format version");
        int numericStart = r.position();
        int[] dims = {INPUTS, WIDTH, LAYERS, OUTPUTS, MODES, FEATURES, STATE_VALUES};
        for (int d : dims) require(r.integer() == d, "complete 316-state profile required");
        int exact = r.integer(); require(exact == 0 || exact == 1, "receipt profile flag");
        double[] c = new double[6];
        for (int i = 0; i < c.length; i++) { c[i] = r.real(); require(finite(c[i]), "finite config"); }
        require(0 < c[0] && c[0] <= c[1] && c[2] > 0
                && c[3] >= 0 && c[3] <= 1 && c[4] >= 0 && c[4] <= 1 && c[5] > 0,
                "unsupported numeric config");
        require(r.position() - numericStart == 80, "numeric header size");
        MessageDigest coreHash = hasher();
        coreHash.update("HCSNLSJ1CORE\n".getBytes(StandardCharsets.US_ASCII));
        coreHash.update(raw, numericStart, 80);
        require(r.integer() == 10, "explicit source and reference metadata");
        String[] metadata = new String[10];
        for (int i = 0; i < metadata.length; i++) metadata[i] = r.text();
        for (int i : new int[]{0, 1, 2, 3, 8, 9})
            require(metadata[i].matches("[0-9a-f]{64}"), "source identity format");
        require(metadata[4].equals("hia-f64") || metadata[4].equals("numpy"), "source backend");
        require(metadata[5].equals("explicit-numeric32-box-v1"), "unsupported encoder");
        hashText(coreHash, metadata[5]); hashText(coreHash, metadata[7]);
        require(r.integer() == ARRAY_NAMES.length, "complete parameter array manifest");
        double[][] values = new double[ARRAY_NAMES.length][];
        byte[] readoutBytes = null;
        int f32 = 0, f64 = 0;
        for (int i = 0; i < ARRAY_NAMES.length; i++) {
            int start = r.position();
            require(r.text().equals(ARRAY_NAMES[i]), "parameter name/order");
            int dtype = r.integer(), rank = r.integer();
            int[] shape = shape(i);
            require(dtype == (i >= 19 ? 2 : 1) && rank == shape.length, "parameter dtype/rank");
            int size = 1;
            for (int d : shape) { require(r.integer() == d, "parameter dimensions"); size *= d; }
            require(r.integer() == size && r.integer() == size * (dtype == 1 ? 4 : 8),
                    "parameter byte count");
            int dataStart = r.position();
            double[] a = new double[size];
            for (int j = 0; j < size; j++) {
                a[j] = dtype == 1 ? r.single() : r.real();
                require(finite(a[j]), "finite parameter values required");
            }
            values[i] = a;
            if (i != 18) coreHash.update(raw, start, r.position() - start);
            else readoutBytes = Arrays.copyOfRange(raw, dataStart, r.position());
            if (dtype == 1) f32 += size; else f64 += size;
        }
        require(r.remaining() == 0 && f32 == 37380 && f64 == 30, "complete payload without trailing bytes");
        double sum = 0;
        for (int i = 0; i < MODES; i++) {
            require(values[19][i] > 0 && values[20][i] > 0, "positive memory rates and weights");
            sum += values[20][i];
        }
        require(StrictMath.abs(sum - 1) <= 1e-12, "normalized memory weights");
        remaining(originalDeadlineNanos);
        LeasedStemDenseKernel dense = factory.create(values,originalDeadlineNanos);
        require(dense != null, "dense backend required");
        try {
            remaining(originalDeadlineNanos);
            return new LeasedStemPhoneGlesMixed(values,c,exact != 0,metadata,
                    hex(coreHash.digest()),readoutBytes,dense,phoneSha);
        } catch(RuntimeException | Error failure) {
            try { dense.close(); } catch(RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            throw failure;
        }
    }

    public String phoneHeadId() { return phoneHeadId; }
    public String phoneHeadSha256() { return phoneHeadSha; }
    public String coreId() { return coreId; }
    public String modelId() { return identity; }
    public String runtimeProfile() { return runtimeProfile; }
    public boolean usesHtpDense() { return kernel instanceof LeasedStemHtpDense; }
    public String portableCorePayloadSha256() { return corePayloadSha; }
    public String[] originMetadata() { return origin.clone(); }

    public static final class State {
        private final String core;
        private final long cursor, receiptCursor;
        private final double physicalTime;
        private final int receipt;
        private final double[] boundary, ready, memory;
        private State(String owner, long index, double elapsed, int fact, long factIndex,
                      double[] b, double[] a, double[] m) {
            core = owner; cursor = index; physicalTime = elapsed;
            receipt = fact; receiptCursor = factIndex; boundary = b; ready = a; memory = m;
        }
        public String coreId() { return core; }
        public long cursor() { return cursor; }
        public double physicalTime() { return physicalTime; }
        public int receipt() { return receipt; }
        public long receiptCursor() { return receiptCursor; }
        public double[] packed() {
            double[] x = new double[STATE_VALUES];
            System.arraycopy(boundary, 0, x, 0, 128);
            System.arraycopy(ready, 0, x, 128, 128);
            System.arraycopy(memory, 0, x, 256, 60);
            return x;
        }
    }

    public static final class Result {
        private final double[] output, features, phoneOutput;
        private final State state;
        private Result(double[] y, double[] f, State next,double[] phone) { output = y; features = f; state = next; phoneOutput=phone; }
        public double[] output() { return output.clone(); }
        public double[] phoneOutput() { return phoneOutput.clone(); }
        public double[] features() { return features.clone(); }
        public State state() { return state; }
    }

    public State initial() {
        double[] b = new double[128], a = new double[128], m = new double[60];
        Arrays.fill(b, initialBoundary); Arrays.fill(a, initialReady); Arrays.fill(m, .5);
        return new State(coreId, 0, 0, 0, -1, b, a, m);
    }

    /** Restore only this runtime/core, never an upstream Python/HIA state ID. */
    public State restoreState(String claimedCore, long cursor, double physicalTime,
                              int receipt, long receiptCursor, double[] packed) {
        require(packed != null && packed.length == STATE_VALUES, "full state required");
        State result = new State(claimedCore, cursor, physicalTime, receipt, receiptCursor,
                Arrays.copyOfRange(packed, 0, 128), Arrays.copyOfRange(packed, 128, 256),
                Arrays.copyOfRange(packed, 256, 316));
        validate(result); return result;
    }

    private void validate(State s) {
        require(s != null && coreId.equals(s.core) && s.cursor >= 0
                && finite(s.physicalTime) && s.physicalTime >= 0,
                "state core/runtime/clock mismatch");
        require(s.receipt >= -1 && s.receipt <= 1
                && (s.receipt == 0 ? s.receiptCursor == -1 :
                    s.receiptCursor >= 0 && s.receiptCursor < s.cursor)
                && (exactReceipt || s.receipt == 0), "receipt value/frontier mismatch");
        require(s.boundary.length == 128 && s.ready.length == 128 && s.memory.length == 60,
                "state dimensions");
        for (double[] a : new double[][]{s.boundary, s.ready, s.memory})
            for (double x : a)
                require(finite(x) && x >= -1e-12 && x <= 1 + 1e-12, "invalid dynamic state");
    }

    /** Eleven dense operations share this original event deadline; no layer renews it.
     * A blocked driver must return before owner-thread cleanup can drain it.
     * Return acceptance linearizes at RUNNING -> IDLE; callers still own adoption. */
    public Result step(double[] inputs, State previous, double elapsed,long originalDeadlineNanos) {
        return stepBound(inputs,previous,elapsed,originalDeadlineNanos,0L);
    }
    /** Both values come from the original owned round/effect, never a renewed budget. */
    public Result stepOwned(double[] inputs,State previous,double elapsed,
            long originalMonoNanos,long originalElapsedMillis) {
        require(usesHtpDense()&&originalElapsedMillis>0,"explicit HTP event bounds required");
        return stepBound(inputs,previous,elapsed,originalMonoNanos,originalElapsedMillis);
    }
    private Result stepBound(double[] inputs,State previous,double elapsed,
            long originalDeadlineNanos,long originalElapsedMillis) {
        requireOwner();
        if(!life.compareAndSet(Life.IDLE,Life.RUNNING)) throw new IllegalStateException("mixed backend retired or busy");
        try {
            remaining(originalDeadlineNanos);
            if(kernel instanceof LeasedStemScopedDenseKernel) {
                require(originalElapsedMillis>0,"original elapsed event bound required");
                ((LeasedStemScopedDenseKernel)kernel).beginEvent(originalDeadlineNanos,originalElapsedMillis);
            }
            Result result = stepInternal(inputs,previous,elapsed,originalDeadlineNanos);
            remaining(originalDeadlineNanos);
            if(!life.compareAndSet(Life.RUNNING,Life.IDLE))
                throw new IllegalStateException("mixed output retired before acceptance");
            return result;
        } catch(RuntimeException | Error failure) {
            life.set(Life.RETIRED);
            try { close(); } catch(RuntimeException | Error cleanup) { failure.addSuppressed(cleanup); }
            throw failure;
        }
    }
    private Result stepInternal(double[] inputs, State previous, double elapsed,long originalDeadlineNanos) {
        State s = previous == null ? initial() : previous;
        validate(s);
        require(inputs != null && inputs.length == INPUTS, "real numeric32 input required");
        double[] x = inputs.clone();
        for (double value : x)
            require(finite(value) && StrictMath.abs(value) <= 1, "finite numeric32 in [-1,1]");
        require(!exactReceipt || x[0] == -1 || x[0] == 0 || x[0] == 1,
                "receipt coordinate must be -1,0,+1");
        require(finite(elapsed) && elapsed >= 0 && elapsed <= 1e6, "physical elapsed outside profile");
        require(s.cursor < Long.MAX_VALUE, "event cursor exhausted");
        double[] hidden = dense(0,x,originalDeadlineNanos);
        double[] boundary = new double[128], ready = new double[128];
        for (int layer = 0; layer < LAYERS; layer++) {
            double squares = 0;
            for (double h : hidden) squares += h * h;
            double norm = StrictMath.sqrt(squares / WIDTH + eps);
            require(finite(norm), "nonfinite hidden normalization");
            double[] u = new double[WIDTH];
            for (int j = 0; j < WIDTH; j++) u[j] = hidden[j] / norm;
            int k = 2 + layer * 8;
            double[] drive = dense(k,u,originalDeadlineNanos);
            double[] time = dense(k+2,u,originalDeadlineNanos);
            double[] gate = dense(k+4,u,originalDeadlineNanos);
            finiteArray(drive, "nonfinite drive");
            finiteArray(time, "nonfinite time");
            finiteArray(gate, "nonfinite gate");
            double[] mix = new double[WIDTH];
            for (int j = 0; j < WIDTH; j++) {
                double dt = dtMin + (dtMax-dtMin) / (1 + StrictMath.exp(-clip(time[j],-700,700)));
                double distance = .825 - drive[j], y = StrictMath.max(distance, 0);
                double z = StrictMath.exp(-y), gap = -StrictMath.expm1(-y);
                double call = gap*gap*((469.0/2474.0)*(2+z)
                        + (2944.0/11133.0)*(3+2*z+z*z));
                call += (640.0/3711.0)*(y*StrictMath.exp(-4*y)-gap);
                call = clip(call,0,1);
                double put = (1+3*y)*StrictMath.exp(-3*y);
                double hit = distance >= 0 ? (.625+.5*y)*z*z
                        : 1-.375*StrictMath.exp(2*StrictMath.min(distance,0));
                double lambda = .5+hit, eq = .5/(.5+hit);
                double steady = (3*call+9*put+4*eq*hit)/16;
                double db = StrictMath.exp(-.75*dt), da = StrictMath.exp(-lambda*dt);
                double absolute = StrictMath.abs(lambda-.75)*dt;
                double ratio = absolute == 0 ? 1 : -StrictMath.expm1(-absolute)/absolute;
                double g = .75*.25*hit*dt*StrictMath.exp(-StrictMath.min(lambda,.75)*dt)*ratio;
                double rb = -StrictMath.expm1(-.75*dt)*steady-g*eq;
                double ra = -StrictMath.expm1(-lambda*dt)*eq;
                int index = layer*WIDTH+j;
                double b = db*s.boundary[index]+g*s.ready[index]+rb;
                double a = da*s.ready[index]+ra;
                boundary[index] = b; ready[index] = a;
                mix[j] = 6*(b-.375)/(1+StrictMath.exp(-clip(gate[j],-700,700)));
            }
            double[] out = dense(k+6,mix,originalDeadlineNanos);
            for (int j = 0; j < WIDTH; j++) hidden[j] = hidden[j]+residualScale*out[j];
            finiteArray(hidden, "nonfinite residual hidden state");
        }
        double[] memory = new double[60];
        for (int channel = 0; channel < 4; channel++)
            for (int mode = 0; mode < MODES; mode++) {
                double amount = arrays[19][mode]*elapsed;
                double decay = StrictMath.exp(-amount), gain = -StrictMath.expm1(-amount);
                int index = channel*MODES+mode;
                memory[index] = decay*s.memory[index]+gain*boundary[WIDTH+channel];
            }
        int receipt = s.receipt;
        long receiptCursor = s.receiptCursor;
        if (exactReceipt && x[0] != 0) { receipt = (int)x[0]; receiptCursor = s.cursor; }
        double[] features = new double[FEATURES];
        System.arraycopy(hidden,0,features,0,WIDTH);
        for (int channel = 0; channel < 4; channel++) {
            double sum = 0;
            for (int mode = 0; mode < MODES; mode++) sum += memory[channel*MODES+mode]*arrays[20][mode];
            features[WIDTH+channel] = 2*(sum-.5);
        }
        features[68] = receipt;
        features[69] = exactReceipt && receipt == 0 ? 1 : 0;
        features[70] = 1;
        State next = new State(coreId,s.cursor+1,s.physicalTime+elapsed,
                receipt,receiptCursor,boundary,ready,memory);
        validate(next);
        double[] output = dense(18,features,originalDeadlineNanos);
        finiteArray(features,"nonfinite features");
        finiteArray(output,"nonfinite readout");
        double[] phoneOutput=dense(PHONE_DENSE_SLOT,features,originalDeadlineNanos);
        finiteArray(phoneOutput,"nonfinite independent phone readout");
        return new Result(output,features,next,phoneOutput);
    }

    private double[] dense(int weightIndex,double[] input,long originalDeadlineNanos) {
        remaining(originalDeadlineNanos);
        require(life.get()==Life.RUNNING,"mixed backend retired");
        double[] output = kernel.dense(weightIndex,input,originalDeadlineNanos);
        remaining(originalDeadlineNanos);
        require(life.get()==Life.RUNNING,"mixed output retired");
        require(output != null && output.length == ((weightIndex==18||weightIndex==PHONE_DENSE_SLOT)?OUTPUTS:WIDTH),
                "dense output dimensions");
        for(double x:output) require(finite(x) && x==(double)(float)x,
                "finite FP32 dense result required");
        return output;
    }
    /** May retire publication from another thread; never frees an in-flight backend. */
    public void requestRetirement() {
        for(;;) {
            Life current=life.get();
            if(current==Life.CLOSED)return;
            if(current==Life.RETIRED||life.compareAndSet(current,Life.RETIRED))break;
        }
        if(kernel instanceof LeasedStemScopedDenseKernel)
            ((LeasedStemScopedDenseKernel)kernel).requestRetirement();
    }
    public boolean retired() { Life l=life.get(); return l==Life.RETIRED||l==Life.CLOSED; }
    public boolean closed() { return life.get()==Life.CLOSED; }
    public boolean cleanupKnown() { return cleanupKnown; }
    public String kernelDiagnostics() { return kernel.diagnostics(); }
    @Override public void close() {
        requireOwner();
        if(life.get()==Life.CLOSED&&(cleanupKnown||!usesHtpDense()))return;
        life.set(Life.RETIRED);
        try { kernel.close(); cleanupKnown=true; }
        finally { life.set(Life.CLOSED); }
    }
    private void requireOwner() {
        if(Thread.currentThread()!=owner)throw new IllegalStateException("mixed backend requires original owner thread");
    }
    private static void remaining(long originalDeadlineNanos) {
        if(originalDeadlineNanos-System.nanoTime()<=0)
            throw new IllegalStateException("original mixed numeric event deadline expired");
    }
    private static void finiteArray(double[] a, String message) {
        for (double x : a) require(finite(x), message);
    }
    private static boolean finite(double x) { return !Double.isNaN(x) && !Double.isInfinite(x); }
    private static double clip(double x, double low, double high) { return StrictMath.max(low, StrictMath.min(high, x)); }
    private static void require(boolean ok, String message) { if (!ok) throw new IllegalArgumentException(message); }
    private static String property(String key) {
        String value = System.getProperty(key);
        require(value != null && !value.isEmpty() && value.length() < 256
                && value.indexOf('\n') < 0 && value.indexOf('\r') < 0, "explicit Java runtime identity");
        return key + "=" + value;
    }
    private static MessageDigest hasher() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
    private static byte[] digest(byte[] b) { return hasher().digest(b); }
    private static String identity(String... fields) {
        MessageDigest h = hasher(); for (String field : fields) hashText(h, field);
        return hex(h.digest());
    }
    private static void hashText(MessageDigest h, String s) {
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        h.update(ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(b.length).array());
        h.update(b);
    }
    private static String hex(byte[] b) {
        char[] chars = new char[b.length * 2], digits = "0123456789abcdef".toCharArray();
        for (int i = 0; i < b.length; i++) { chars[2*i] = digits[(b[i] & 255) >>> 4]; chars[2*i+1] = digits[b[i] & 15]; }
        return new String(chars);
    }
    private static String[] names() {
        String[] a = new String[21]; a[0] = "input_projection.weight"; a[1] = "input_projection.bias";
        int n = 2;
        for (int layer = 0; layer < 2; layer++)
            for (String site : new String[]{"drive","time","gate","out"}) {
                a[n++] = "blocks." + layer + "." + site + ".weight";
                a[n++] = "blocks." + layer + "." + site + ".bias";
            }
        a[18] = "readout"; a[19] = "rates"; a[20] = "memory_weights"; return a;
    }
    private static int[] shape(int i) {
        if (i == 0) return new int[]{64,32};
        if (i == 1 || (i >= 2 && i < 18 && i % 2 == 1)) return new int[]{64};
        if (i < 18) return new int[]{64,64};
        if (i == 18) return new int[]{28,71};
        return new int[]{15};
    }
    private static final class Reader {
        private final ByteBuffer b;
        Reader(byte[] raw) { b = ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN); }
        int position() { return b.position(); }
        int remaining() { return b.remaining(); }
        byte[] bytes(int n) { require(n >= 0 && n <= b.remaining(), "truncated payload"); byte[] v = new byte[n]; b.get(v); return v; }
        int integer() { require(b.remaining() >= 4, "truncated integer"); return b.getInt(); }
        double real() { require(b.remaining() >= 8, "truncated F64"); return b.getDouble(); }
        double single() { require(b.remaining() >= 4, "truncated F32"); return b.getFloat(); }
        String text() {
            int n = integer(); require(n > 0 && n <= 16384, "bounded UTF8 text");
            try { return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes(n))).toString(); }
            catch (CharacterCodingException e) { throw new IllegalArgumentException("invalid UTF8", e); }
        }
    }
}
