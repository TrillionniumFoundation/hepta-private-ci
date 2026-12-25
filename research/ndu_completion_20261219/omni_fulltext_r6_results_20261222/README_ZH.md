# Omni 完整 checkpoint 文本运行 R6：早期元数据门拒绝

固定源码发布 `434de42c590092439881b25943cf6370f59c5c9d`。本次 provider 唯一执行 **failed / exit 1**，实际进程区间 20.889867 秒；H 控制命令 exit 0 只表示控制调用完成。5 件工件均完整采回并核 SHA，原 provision 正常 release / exit 0、一次 release 请求。

首错是 `complete_selected_dependency_requirements`：保存的完整计划含 88 个发行包观察、77 个上下文、1,219 条 requirement、26 个 root 检查。两项错误均针对 Torch 的 `setuptools>=77.0.3`。最底层保存异常为 `ValueError: one_distribution_metadata:setuptools`；该记录不能证明 setuptools 未安装，其实际版本也没有被本次失败观察器保存。

这一新早期门在大 Torch/native wheel 流之前拒绝。本次已有 10 个固定私有 wheel 安装子进程 actual wait 0；18 项 native **版本条件**均接受，但未完成官方 native 字节闭包或 ABI 资格。没有 checkpoint 流、READY 或真实生成。保存字段 `actual_requests` / `actual_backbone_forwards` 仍为 null；另有明确的 pre-ready 神经调用 0、text 记录 0，不把未知字段改成 0。

Worker actual wait 1，install actual wait 0；两者均已由 Owner 确认 ECHILD、observed=[]。初始化观察、失败日志和收尾原件完整，source/input 首末身份一致。重试 0、训练更新 0，旧 UNKNOWN 元数据作业没有重交。

原压缩包 1,916,488 B，108 个普通成员共 13,311,747 B；本次只读解析逐成员核 SHA，并核对 outer 的 107 payload 和 worker 的 44 payload 两份 manifest。原包保留 ROG，公共文件不复制所有依赖源码。

同批独立 CPU 回归 actual 27/27，10 接受、17 预声明拒绝，child wait 0/ECHILD。这是元数据/解析器有限资格，不是本次模型运行通过。其公开四件另在 `omni_fulltext_r6_regression_results_282018167c22`。

`SUMMARY.json` 保存实际 job、时间各自范围、所有失败及缺失字段；两份 `ORIGINAL_*` manifest 是原字节副本。`EARLIEST_FAILURE.txt` 仅将 provider 的绝对 source 前缀替换为 `<owned_source>/`；精确原 RESULT 身份在 SUMMARY 中。没有重新执行候选、模型、ABI 或数学案例。
