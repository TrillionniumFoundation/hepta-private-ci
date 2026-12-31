package org.trillionnium.hepta.local;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Paths;

/** Actual configurations, producer decoder and helper; no Android/native invocation. */
public final class BackendPresentationRegression {
    private static int checks;
    private static void need(boolean ok,String label) { checks++;if(!ok)throw new AssertionError(label); }
    private static LocalRuntimeConfig raw(String path)throws Exception {
        byte[] bytes=Files.readAllBytes(Paths.get(path));
        return RuntimeConfigTransaction.decode(new RuntimeConfigTransaction.Snapshot(new File(path),true,bytes,null));
    }
    private static void gpu(LocalRuntimeConfig config) {
        need(config.hcsnConfiguration()&&!config.hcsnNpuBusinessConfiguration(),"actual GPU config");
        need(HcsnBackendPresentation.device(config).equals("Adreno GPU · 离屏 GLES"),"original GPU device text unchanged");
        need(HcsnBackendPresentation.readiness(config).equals("内置 HCSN 权重已核验 · 任务启动时核验 GPU"),"original GPU readiness unchanged");
        need(HcsnBackendPresentation.taskLabel(config).equals("HCSN · 本机 GPU 操作所选后台应用"),"original GPU task label unchanged");
        need(HcsnBackendPresentation.settingsSuffix(config).equals("\n内置 HCSN 权重编辑 1 · 仅本机 GPU · 无旧 LLM 回退。"),"original GPU settings suffix unchanged");
    }
    private static void npu(LocalRuntimeConfig config) {
        need(config.hcsnNpuBusinessConfiguration(),"actual NPU config");
        need(HcsnBackendPresentation.device(config).equals("Hexagon NPU · NotallyX 备忘录"),"selected NPU device and supported workflow");
        need(HcsnBackendPresentation.readiness(config).equals("内置 HCSN 权重已核验 · 备忘录任务启动时核验 NPU"),"NPU backend qualified only on task start");
        need(HcsnBackendPresentation.taskLabel(config).equals("HCSN · 本机 NPU · NotallyX 备忘录"),"NPU task scope");
        String suffix=HcsnBackendPresentation.settingsSuffix(config);
        need(suffix.contains("仅支持 NotallyX 备忘录"),"no other App support claim");
        need(suffix.contains("等待正在进行的运算退役与清理"),"retire and drain presentation");
        need(suffix.contains("无旧 LLM 回退"),"no retired model fallback claim");
        for(String text:new String[]{HcsnBackendPresentation.device(config),HcsnBackendPresentation.readiness(config),HcsnBackendPresentation.taskLabel(config),suffix})
            need(!text.contains("GPU")&&!text.contains("Adreno")&&!text.contains("GLES"),"no stale GPU identity in NPU text");
    }
    public static void main(String[] args)throws Exception {
        need(args.length==3,"actual final JAR and two captured config files");
        String source=new File(HcsnBackendPresentation.class.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalPath();
        need(source.equals(new File(args[0]).getCanonicalPath()),"production helper loaded from actual candidate JAR");
        Class<?> main=Class.forName("org.trillionnium.hepta.local.MainActivity",false,BackendPresentationRegression.class.getClassLoader());
        need(new File(main.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalPath().equals(source),"actual transformed MainActivity verifies without initialization");
        LocalRuntimeConfig g=raw(args[1]),n=raw(args[2]);
        gpu(g);npu(n);gpu(g);
        gpu(LocalRuntimeConfig.defaults());
        need(HcsnBackendPresentation.device(null).equals("本机推理配置待核验"),"unknown device not GPU fallback");
        need(HcsnBackendPresentation.readiness(null).equals("本机推理配置尚未就绪"),"unknown configuration no readiness claim");
        need(HcsnBackendPresentation.taskLabel(null).equals("HCSN · 本机推理配置待核验"),"unknown task backend explicit");
        need(HcsnBackendPresentation.currentTaskLabel(null).equals(HcsnBackendPresentation.taskLabel(null)),"unavailable current engine no backend fallback");
        need(HcsnBackendPresentation.settingsSuffix(null).contains("保存配置不会启动任务"),"unknown settings no Start effect");
        need(g.compute.equals("gpu")&&n.compute.equals("npu"),"configurations not mutated by presentation");
        need(g.profile==ModelProfile.HCSN_RAZR_EDIT1&&n.profile==ModelProfile.HCSN_RAZR_EDIT1_NPU,"actual selected profiles preserved");
        System.out.println("{\"passed\":true,\"checks\":"+checks+",\"actual_helper_source\":\""+source+"\",\"phone_operations\":0,\"native_operations\":0}");
    }
}
