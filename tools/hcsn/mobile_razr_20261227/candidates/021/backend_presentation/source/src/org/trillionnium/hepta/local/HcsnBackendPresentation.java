package org.trillionnium.hepta.local;

/** Display text for the selected configuration. No settings write or model call. */
final class HcsnBackendPresentation {
    private HcsnBackendPresentation() {}

    private static boolean npu(LocalRuntimeConfig config) {
        return config != null && config.hcsnNpuBusinessConfiguration();
    }

    private static boolean gpu(LocalRuntimeConfig config) {
        return config != null && !npu(config) && config.hcsnConfiguration();
    }

    static String device(LocalRuntimeConfig config) {
        if (npu(config)) return "Hexagon NPU · NotallyX 备忘录";
        if (gpu(config)) return "Adreno GPU · 离屏 GLES";
        return "本机推理配置待核验";
    }

    static String readiness(LocalRuntimeConfig config) {
        if (npu(config)) return "内置 HCSN 权重已核验 · 备忘录任务启动时核验 NPU";
        if (gpu(config)) return "内置 HCSN 权重已核验 · 任务启动时核验 GPU";
        return "本机推理配置尚未就绪";
    }

    static String taskLabel(LocalRuntimeConfig config) {
        if (npu(config)) return "HCSN · 本机 NPU · NotallyX 备忘录";
        if (gpu(config)) return "HCSN · 本机 GPU 操作所选后台应用";
        return "HCSN · 本机推理配置待核验";
    }

    static String settingsSuffix(LocalRuntimeConfig config) {
        if (npu(config)) return "\n内置 HCSN 权重编辑 1 · 本机 NPU · 仅支持 NotallyX 备忘录。取消后等待正在进行的运算退役与清理；无旧 LLM 回退。";
        if (gpu(config)) return "\n内置 HCSN 权重编辑 1 · 仅本机 GPU · 无旧 LLM 回退。";
        return "\n本机推理配置尚未就绪；保存配置不会启动任务。";
    }

    static String currentTaskLabel(LocalModelEngine engine) {
        try {
            return taskLabel(engine == null ? null : engine.configuration());
        } catch (Exception unavailable) {
            return taskLabel(null);
        }
    }
}
