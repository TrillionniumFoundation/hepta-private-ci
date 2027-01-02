import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import jdk.internal.org.objectweb.asm.*;
import jdk.internal.org.objectweb.asm.tree.*;

/** Host-only exact actual032 transformation. No product source recompilation. */
public final class ApplyHiaManualOwner implements Opcodes {
    static final String P = "org/trillionnium/hepta/local/", MAIN = P + "MainActivity";
    static final String B = "Lorg/trillionnium/hepta/background/GeneralAppBudget;";
    static final String S = "L" + P + "GeneralAppPreferences$Selection;";
    static final String R = "L" + P + "HiaRuntimeTaskAdmission$Prepared;";
    static final String SESSION = P + "GeneralAppSession", BRIDGE = P + "HiaManualOwnerAdmission";
    static final String START = "(" + S + "Ljava/lang/String;L" + P +
            "GeneralAppPermissionPreparation$Start;" + B + "L" + P + "GeneralAppStartAttempt;)V";
    static void need(boolean ok, String why) { if (!ok) throw new IllegalArgumentException(why); }
    static AbstractInsnNode next(AbstractInsnNode n) {
        do { n = n.getNext(); } while (n != null && n.getOpcode() < 0);
        return n;
    }
    static String sha(byte[] raw) throws Exception {
        StringBuilder s = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(raw)) s.append(String.format("%02x", b & 255));
        return s.toString();
    }
    static void patch(MethodNode m) {
        MethodInsnNode mode = null, read = null, start = null;
        int attempts = 0, permissions = 0, assets = 0, autoStarts = 0, budgets = 0;
        for (AbstractInsnNode n : m.instructions.toArray()) if (n instanceof MethodInsnNode) {
            MethodInsnNode c = (MethodInsnNode)n;
            need(!c.owner.equals(BRIDGE), "already transformed");
            if (c.owner.equals(MAIN) && c.name.equals("generalAutomaticMode") && c.desc.equals("()Z")) {
                need(mode == null, "mode call not unique"); mode = c;
            }
            if (c.owner.equals("android/content/SharedPreferences") && c.name.equals("getString") &&
                    c.desc.equals("(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;")) {
                need(read == null, "budget string read not unique"); read = c;
            }
            if (c.owner.equals(SESSION) && c.name.equals("start") && c.desc.equals(START)) {
                need(start == null && c.getOpcode() == INVOKEVIRTUAL, "manual call not unique"); start = c;
            }
            if (c.owner.equals(P + "GeneralAppStartAttempt") && c.name.equals("fromOwnerButton")) attempts++;
            if (c.owner.equals(P + "GeneralAppPermissionPreparation$Start") && c.name.equals("fromOwnerButtonWithRuntimeHandoff")) permissions++;
            if (c.owner.equals(P + "GeneralAppStartAssetAdmission") && c.name.equals("require")) assets++;
            if (c.owner.equals(SESSION) && c.name.equals("startAutomatic")) autoStarts++;
            if (c.owner.equals(MAIN) && c.name.equals("selectedGeneralBudget") && c.desc.equals("()" + B)) budgets++;
        }
        need(mode != null && read != null && start != null && attempts == 1 && permissions == 1 &&
                assets == 1 && autoStarts == 1 && budgets == 1, "actual032 entry differs");
        need(next(mode) instanceof VarInsnNode && next(mode).getOpcode() == ISTORE &&
                next(read) instanceof VarInsnNode && next(read).getOpcode() == ASTORE, "original locals differ");
        need(((VarInsnNode)next(mode)).var == 5 && ((VarInsnNode)next(read)).var == 6, "actual032 slot bindings differ");
        int fresh = m.maxLocals;
        InsnList init = new InsnList(); init.add(new InsnNode(ACONST_NULL)); init.add(new VarInsnNode(ASTORE, fresh));
        m.instructions.insert(init);
        InsnList add = new InsnList(); LabelNode skip = new LabelNode();
        add.add(new VarInsnNode(ILOAD, 5)); add.add(new JumpInsnNode(IFNE, skip));
        add.add(new VarInsnNode(ALOAD, 1)); add.add(new VarInsnNode(ALOAD, 0));
        add.add(new MethodInsnNode(INVOKESPECIAL, MAIN, "selectedGeneralBudget", "()" + B, false));
        add.add(new VarInsnNode(ALOAD, 0)); add.add(new FieldInsnNode(GETFIELD, MAIN, "generalSelection", S));
        add.add(new MethodInsnNode(INVOKESTATIC, BRIDGE, "prepare", "(Ljava/lang/String;" + B + S + ")" + R, false));
        add.add(new VarInsnNode(ASTORE, fresh)); add.add(skip);
        m.instructions.insert(next(read), add);
        m.instructions.insertBefore(start, new VarInsnNode(ALOAD, fresh));
        start.setOpcode(INVOKESTATIC); start.owner = BRIDGE; start.name = "handoff";
        start.desc = "(L" + SESSION + ";" + START.substring(1, START.length() - 2) + R + ")V";
        start.itf = false; m.maxLocals = fresh + 1;
    }
    public static void main(String[] args) throws Exception {
        need(args.length == 5, "input.class output.class actual032.jar android.jar product-classes required");
        Path output = Path.of(args[1]); need(!Files.exists(output), "output must be new");
        byte[] raw = Files.readAllBytes(Path.of(args[0]));
        need(sha(raw).equals("685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16"), "actual032 MainActivity differs");
        URL[] urls = {Path.of(args[2]).toUri().toURL(), Path.of(args[3]).toUri().toURL(), Path.of(args[4]).toUri().toURL()};
        try (URLClassLoader hierarchy = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
            ClassReader reader = new ClassReader(raw);
            ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS) {
                @Override protected ClassLoader getClassLoader() { return hierarchy; }
            };
            final int[] modified = {0};
            reader.accept(new ClassVisitor(ASM8, writer) {
                @Override public MethodVisitor visitMethod(int access, String name, String desc, String sig, String[] exceptions) {
                    MethodVisitor target = super.visitMethod(access, name, desc, sig, exceptions);
                    if (!name.equals("beginGeneralTask") || !desc.equals("(Ljava/lang/String;Ljava/lang/String;)Z")) return target;
                    modified[0]++;
                    return new MethodNode(ASM8, access, name, desc, sig, exceptions) {
                        @Override public void visitEnd() { patch(this); accept(target); }
                    };
                }
            }, ClassReader.EXPAND_FRAMES);
            need(modified[0] == 1, "target method not unique"); Files.write(output, writer.toByteArray());
            System.out.println("{\"transformed_methods\":1,\"apk_built\":false,\"phone_calls\":0}");
        }
    }
}
