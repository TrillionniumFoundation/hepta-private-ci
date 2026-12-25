# Worker v14：已定位 4 GiB OOM

这次 H 并未完成 40 项验证。原六项 profile 用例通过并有独立闭合命令回执；随后 worker-host 编译中断。保存了完整 1380 条编译 JSONL：1174 artifact、104 build-script、102 warning，没有 build-finished。compile receipt、RESULT 和 OUTPUT_MANIFEST 三件当前均不存在，剩余 34 项不能计为运行或通过。

精确原 unit 和 60 秒时窗内的五条 systemd journal 记录确认 `UNIT_RESULT=oom-kill`，内存峰值为 4294967296 B，swap 峰值为 0。日志报告 CPU 54.426 秒、wall 53.571 秒。原外层运行器将收到的终止信号记为 cancelled=true、exit=-15、timed_out=false；该投影没有单独显示 OOM 原因。Root 未调用取消。信号发送者没有直接采集，但原 unit 的 OOM 事实已由完整 journal 确认。

所有旧源、fixture 与失败结果保留。本次当前树清单的完整 SHA 和长度与已完整读回的 v13 原件相等，transport manifest 引用那四个原分片；新编译流与所有其他原件独立保存，没有把旧六项测试拼到本轮。

下一步仅降低两条实际 Cargo 命令的并发，从 -j2 改为 -j1，继续使用原 40 项测试、默认 features 和 4 GiB 上限。历史 argv 中的 -j2 保持原字。减少 Cargo 并发不能保证单个 rustc 或 linker 一定低于上限；后继结果以实际运行判断。
