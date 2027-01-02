package org.trillionnium.hepta.local;
/** Presentation only. Never edits a terminal receipt or changes task outcome. */
final class GeneralAppRecoveredPresentation {
    private GeneralAppRecoveredPresentation() {}
    static final String CURRENT_VERIFIED = "原后台会话资源和模型已完成当前状态核验，可开始新任务；已有应用历史保留。";
    static final String PREVIOUS_UNKNOWN = "本次任务退出尚未确认，原始记录保留，请先点击停止核验模型，再使用通用任务清理。";
    static String originalForCurrentRecovery(String original, String current) {
        if (!CURRENT_VERIFIED.equals(current) || original == null) return original;
        if (original.equals(PREVIOUS_UNKNOWN) || original.startsWith(PREVIOUS_UNKNOWN + "\n")) {
            return "原任务执行记录已保留。" + original.substring(PREVIOUS_UNKNOWN.length());
        }
        return original;
    }
}
