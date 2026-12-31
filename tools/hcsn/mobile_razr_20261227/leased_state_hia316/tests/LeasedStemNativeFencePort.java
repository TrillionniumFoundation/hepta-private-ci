package org.trillionnium.hepta.local;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Test-only JNI port to the actual compiled x86 HIA program. Never packaged. */
final class LeasedStemNativeFencePort implements GeneralAppLeasedStemState.TensorFence {
    static { System.load(System.getProperty("hepta.hia316.host.library")); }
    static native long checkNative(byte[] bytes, int kind);
    final long[] calls = new long[6];
    int rejectKind = -1, passBeforeReject;
    long lastStatus;
    static byte[] pack(double[] values) {
        ByteBuffer b = ByteBuffer.allocate(values.length * 8).order(ByteOrder.LITTLE_ENDIAN);
        for (double value : values) b.putLong(Double.doubleToRawLongBits(value));
        return b.array();
    }
    public void require(double[] values, int kind) {
        byte[] raw = pack(values);
        // Controlled test-only input fault; the real compiled HIA must reject it.
        if (kind == rejectKind && passBeforeReject-- == 0) {
            ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN).putLong(0, 0x7ff8000000000001L);
            rejectKind = -1;
        }
        calls[kind]++;
        lastStatus = checkNative(raw, kind);
        if (lastStatus != 0)
            throw new IllegalStateException("HOST_NATIVE_HIA_REFUSED_" + kind + "_" + lastStatus);
    }
}
