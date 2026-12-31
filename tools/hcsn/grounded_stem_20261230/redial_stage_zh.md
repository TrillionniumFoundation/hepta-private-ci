# 在两个 CPU 上独立载入编辑终态

从[可逆安装](redial_install_zh.md)得到精确子代 CHILD。VM 指向 [Hepta 固定版本](https://github.com/TrillionniumFoundation/Hepta/tree/809f3523b585a33f2229db941de052cce9b35be8)。运行目录和复验目录均为尚不存在的新路径。Linux x86-64，Python 3.12 或 3.14，NumPy 2.3.5，BLAS 单线程。向进程一次传入 1 到 2,048 条前缀，每条最多 512 个消息。每条要求由 agent 消息结尾。

```sh
set -eu
umask 077
src=tools/hcsn/grounded_stem_20261230
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
(cd "$src" && sha256sum -c redial_stage.sha256)
python3 -IB "$src/redial_stage.py" "$VM" "$RUNTIME"
printf '%s\n' '[[["customer","Suggest a film."],["agent","Anything else?"]]]' | python3 -IB "$RUNTIME/$src/redial_serve.py" "$CHILD"
python3 -IB "$src/redial_stage_check.py" "$VM" "$CHILD" "$CHECK"
```

本次 92 个运行文件合计 687,557 字节。沿用 [STAR 精简集](star_stage_zh.md)，只增专属装载器、计数 HIA 的入口与经验证的程序。运行集内没有 ReDial 语料、训练统计、终态数位清单、STAR 预测答案或计分表。权重另以只读内存映射加载。先从 24 层物理网络读出固定训练字段，再独立投影 64 个地址。HIA 完成概率计算、计数合法性和零增量校验以及候选生成。调用者看到地址与两个 Q32 整数对，各自除以 2³² 得之后至少 1、至少 3 个用户轮次的估计。candidate 是用结束对话计数推导的静态候选，没有带入历史风险账本，不能据此执行操作。两个输出均为有限事件预测。没有通用自然语言生成能力。

[AI395](redial_stage_reference.json) 对原始导出的模型运行，[另一台主机](redial_stage_peer.json) 对独立还原的副本运行。64 个合成前缀覆盖全部地址，128 个固定项与 128 个候选项在两机相同。相对固定项，有 46 个地址变化。独立父进程在子进程退出后才打开旧收据，用逐整数公式复核每个候选并核对基准摘要。此项衡量终态能否直接消费，未测未见任务收益。

两个收据除既有 ACT 浮点摘要外字节相同。桌面父本先复核得 f153739b，参考机用原来的 42f2fc70。两个子代各须在上述实测集合内并与冻结的 129 项整数 ACT 结果完全相同，未知浮点摘要即拒绝。专用装载器同时检查整个 F32 摘要与布局。原 STAR 的独立装载器及其单平台检查未改动。上述条件不保证其他平台兼容。
