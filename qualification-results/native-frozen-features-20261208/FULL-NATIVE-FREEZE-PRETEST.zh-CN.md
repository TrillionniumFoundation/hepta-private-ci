# 完整原生冻结与运行原件：源码阶段，尚未执行

新训练 archive 除原8文件，还保存完整 `NATIVE-DATASET-FREEZE.json` 与 `TRAINING-RUNTIME.json`。前者含 native V3 receipt 的全部字段、原 Evaluator 签名和原签名 payload；反序列化只恢复声明，不授予权利，后续真实 writer 必须重验原 prefix/current cuts。原有 Dataset 摘要、逐源 Memory 原字节、原 ModelUpdate lease/dispatch/数值结果继续逐项关联。

运行原件记录实际当前 Rust executable 的完整 SHA、大小与进程 ID，声明实际 CPU scalar f64 逻辑执行 profile；总训练耗时包含此读取。它不宣称锁定全部动态库或物理 CPU 序列号，也不改变外部 Qwen/Python 原 identity 的限定范围。

该增量发生于首个正常神经读出层闭环执行之前，所有已有 PRETEST commit 原样保留，未重跑任何旧 forward/program。正常 cold entry 现在要求全部10原文件；它仍不取得 Artifact CURRENT、Replay、ModelUpdate 或采用权利。
