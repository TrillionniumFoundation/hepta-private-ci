# Kaggle 私有 GPU 封套：唯一工程资格与冻结交付

## 结论与边界

原唯一无 GPU 工程事件一次退出 0，35 项全部通过：34 组合成回执验收/拒绝、一个真实 CPU pipe 超限进程。没有 provider、认证、Torch、GPU、模型、实际科学数据读取、安装或正式 plan。合成 T4 与收集回执不能作为实际云资源证据。

真实小进程写入 65,537 字节，保留 65,536 字节前缀；按原审阅实现仅向本次拥有的进程组发送 SIGTERM，保存 exit −15、group gone=true。原 runner 将实际 PID 留在内存但没有序列化；这里明确保留这一记录缺口，不推断 PID、不伪造启动回执、不再次运行。保存了 root_start_ticks=3659653、原工具完整 stdout/exit、停止结果和实际输出原字。科学封套自己的 PID/PGID 记录合同不因此被替代。

## 消耗与持久化

原工具 chunk 6522b2，exit 0，工具 wall 0.210383775 s。原 stdout 在 fsync 后记录父 CPU 0.142466825 s、wall 0.15786482999828877 s；RESULT 记录子 CPU 0.024621999999999998 s。两者 CPU 分列，不称 5+1 秒共同 hard cap。父/子 RUSAGE maxRSS 均 15,248 KiB，不能相加为实时总峰值。四个产物共 77,908 字节：冻结协议副本、65,536 字节 stdout、空 stderr、8,687 字节 RESULT。最后 post-flush 预算门及原 exit 0 已保留。未把工具外层 wall 当科学 wall。

## 机械冻结

35 项原结果通过后，只用已审阅的 prepare_review.py/prepare_install.py 作 stdlib 字节封装。科学协议仅 status 变为 FROZEN_APPROVED_ONCE；六份私有数据原字不变，原 SOURCE_PACK 内科学源不变。七个 framework 源里仅 science entry 替换协议 SHA；其余六源不变。cloud bootstrap AST 除三个嵌入常量外不变；正式 host 六源不变，spec/map/bootstrap 仅传播新身份。旧十三个 release 只读输入 pin 完全相同。

完整差异在 ENGINEERING_TO_SCIENCE_FREEZE_DIFF.txt，独立检查在 ENGINEERING_AND_FREEZE_BYTE_CHECK.json。当前 prepared_frozen_v1/install_bundle/INSTALL_PLAN_DRAFT.json 仍为安装草案，18 个新增文件共 928,557 B；没有 create-only 安装、正式 plan 或 provider 执行。后续必须按根审阅过的精确新入口绑定当次 owner/quota/blockers，再决定实际执行，不沿用旧 Colab 快照或绕过 keyring。

## 固定范围

新 Kaggle T4 兼容 epoch 保持原三条输入、六次 full-forward、FP32 未合并 LoRA、原子权重/输入 SHA。32 GiB 是新实例容量观测合同，6 GiB 是自有组 RSS 采样阈值，3 GiB 是 Torch allocator 上限；这些不等同独占硬 cgroup 或完整 GPU driver 限额。任何科学失败或未知均按原身份保留，结果不自动生产采纳或得出经济 NDU 为正。
