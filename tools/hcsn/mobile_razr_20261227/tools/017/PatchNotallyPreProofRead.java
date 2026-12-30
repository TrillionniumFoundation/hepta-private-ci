import java.nio.file.*;
import java.security.*;
import java.util.*;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Build-only transform of pinned 016 bytes; no reconstructed production source. */
public final class PatchNotallyPreProofRead {
    static final String P = "org/trillionnium/hepta/local/";
    static final String O = P + "GeneralAppObservation";
    static final String RUN = "L" + P + "GeneralAppSession$Run;";
    static final String GRAPH = "L" + O + "$Graph;";
    static final String RECOVERY = "L" + O + "$GraphReadRecovery;";
    static final String CAPTURE = "(" + RUN + "ZJJZLjava/lang/String;L" + O + "$CaptureReadTiming;)L" + O + ";";
    static final String HELPER = "(" + RUN + GRAPH + "J" + RECOVERY + "ZZLjava/lang/String;)V";
    static final String PREIMAGE = "29e7115f1a8b9cc0eac3a05bf39a67d70fe1262daa81ea262008d7870a0c69db";
    static void need(boolean ok, String message) { if (!ok) throw new IllegalStateException(message); }
    static String sha(byte[] b) throws Exception {
        StringBuilder s = new StringBuilder();
        for (byte x : MessageDigest.getInstance("SHA-256").digest(b)) s.append(String.format("%02x", x & 255));
        return s.toString();
    }
    public static void main(String[] args) throws Exception {
        need(args.length == 2, "input output");
        byte[] input = Files.readAllBytes(Paths.get(args[0]));
        need(PREIMAGE.equals(sha(input)), "original class SHA mismatch");
        ClassReader reader = new ClassReader(input);
        ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
        final int[] changed = {0};
        reader.accept(new ClassVisitor(Opcodes.ASM8, writer) {
            public MethodVisitor visitMethod(int access, String name, String desc, String signature, String[] exceptions) {
                final MethodVisitor target = super.visitMethod(access, name, desc, signature, exceptions);
                if (!"captureOnce".equals(name) || !CAPTURE.equals(desc)) return target;
                need(access == (Opcodes.ACC_PRIVATE | Opcodes.ACC_STATIC), "capture method flags");
                return new MethodNode(Opcodes.ASM8, access, name, desc, signature, exceptions) {
                    public void visitEnd() {
                        super.visitEnd();
                        AbstractInsnNode insertion = null;
                        int reads = 0;
                        for (AbstractInsnNode n : instructions.toArray()) {
                            if (!(n instanceof MethodInsnNode)) continue;
                            MethodInsnNode m = (MethodInsnNode) n;
                            need(!m.owner.equals(P + "NotallyPreProofStability"), "already transformed");
                            if (m.owner.equals(O + "$Graph") && m.name.equals("readCapture")) {
                                need(m.desc.equals("(" + RUN + "J" + RECOVERY + ")" + GRAPH), "Graph descriptor");
                                reads++;
                                if (reads == 1) {
                                    AbstractInsnNode next = n.getNext();
                                    need(next instanceof VarInsnNode && next.getOpcode() == Opcodes.ASTORE
                                            && ((VarInsnNode) next).var == 12, "first graph slot");
                                    insertion = next;
                                }
                            }
                        }
                        need(reads == 3 && insertion != null, "three original complete graph reads");
                        int at = instructions.indexOf(insertion);
                        boolean timingFinally = false, graphFinally = false;
                        for (TryCatchBlockNode t : tryCatchBlocks) {
                            int start = instructions.indexOf(t.start), end = instructions.indexOf(t.end);
                            if (t.type == null && start <= at && at + 1 < end) {
                                if (end - at < 30) timingFinally = true;
                                if (end - at > 100) graphFinally = true;
                            }
                        }
                        need(timingFinally && graphFinally, "original timing and graph finally coverage");
                        InsnList extra = new InsnList();
                        extra.add(new VarInsnNode(Opcodes.ALOAD, 0));
                        extra.add(new VarInsnNode(Opcodes.ALOAD, 12));
                        extra.add(new VarInsnNode(Opcodes.LLOAD, 4));
                        extra.add(new VarInsnNode(Opcodes.ALOAD, 8));
                        extra.add(new FieldInsnNode(Opcodes.GETFIELD, O + "$CaptureReadTiming", "childRecovery", RECOVERY));
                        extra.add(new VarInsnNode(Opcodes.ILOAD, 1));
                        extra.add(new VarInsnNode(Opcodes.ILOAD, 6));
                        extra.add(new VarInsnNode(Opcodes.ALOAD, 7));
                        extra.add(new MethodInsnNode(Opcodes.INVOKESTATIC, P + "NotallyPreProofStability", "beforeFirstOwnershipRead", HELPER, false));
                        instructions.insert(insertion, extra);
                        changed[0]++;
                        accept(target);
                    }
                };
            }
        }, 0);
        need(changed[0] == 1, "one target method");
        byte[] output = writer.toByteArray();
        Files.write(Paths.get(args[1]), output, StandardOpenOption.CREATE_NEW);
        System.out.println("{\"pass\":true,\"added_instructions\":9,\"added_calls\":1,\"source_reconstructed\":false,\"input_sha256\":\"" + sha(input) + "\",\"output_sha256\":\"" + sha(output) + "\"}");
    }
}
