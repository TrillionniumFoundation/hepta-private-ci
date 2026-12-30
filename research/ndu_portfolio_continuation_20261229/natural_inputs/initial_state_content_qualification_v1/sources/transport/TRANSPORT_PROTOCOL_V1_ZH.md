# 初态内容梯度：54 次固定前向的运输协议 V1

本包装只调用已冻结的 24 份科学源，科学 freeze 为 aed7c763ffbbbb589bd2f47b21e57e364820daacc30a810ed628b611b2e9dcbb。原模型、训练 batch4、方向、负例、门限和所有计数不改。准备阶段只运行标准库打包、AST 与逐字哈希；不导入科学模块，不解码 Tensor，不执行模型或标量求根。

## 唯一路由和资源

已完成本任务自己的正式 Colab 环境观察和 collect/release。实际环境为 Torch 2.14.1+cpu，与科学冻结的 2.9.1+cpu 不兼容；安全观察、兼容结论、已释放生命周期三份原件进入包。不能把这次观察称为 NO_READY 或科学失败。选择已授权 ROG 后备，不修改任何正式 provider 限制，不通过多作业绕过输入或输出限制。

运行使用薄入口启动独立操作系统 driver，driver 设置单 CPU affinity、逐进程 AS16GiB；Torch 与 BLAS 线程均为 1，interop 为 1。内部科学验收 180 秒，完整科学子树监督 240 秒，H 外层 600 秒、请求 CPU100% / MemoryMax2GiB。AS 或 H 请求不构成实际整树内存证明；原始科学环境与外部实际 cgroup 证据须分别报告。

独立 supervisor 沿用已审 7348 字节 ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403；不修改其 subreaper、SIGSTOP、清理、收养和 ECHILD 算法。普通失败与超时均清理全部受管后代；未证明 complete_tree_quiescent 时拒绝结果或日志的哈希与归档。leader 退出不等同于完整进程树静止。

## 24 源、8 模型输入和 10 先决原件

SOURCE_LOCATIONS 逐件绑定 science_repo 的完整 canonical 路径。原 8 输入不重制、不换行。另 4 份已经公开的旧 content 资格/运行/公共审阅/Tensor 审阅 JSON 通过同一个私有输入通道带入；12 个 basename 与所有字节逐件冻结。科学 inputdir 只含原 8 项；4 个先决文件放单独目录，防止改变原 input schema。

原 scalar 的 6 份已完成 JSON 放在公开 source packet 中，原 scalar manifest 和上层 initial manifest 原字节都保存。只在运行时新建两层 execution manifest，把 6+4 原件路径改成当前受管目录，bytes/SHA 不变。科学入口绑定新上层 manifest SHA；前后分别核对两层 manifest、10 原件及原 8 输入，不改原 frozen declarations。

## 固定科学调用与弱信号

只执行一次 full 入口：54 次完整前向（image26 / speech28）、14 次 autograd、35 个负例、32 次 initializer 参数扰动、16 个 local 与 16 个 terminal 方向检验，0 原模型参数扰动、0 update、0 native。

弱信号不是重试条件。科学源即使最终 gate 不通过，也会在正常流程中完成全部 54 次并写完整 QUALIFICATION，再以 exit1 结束。包装保留 scientific_passed=false、原 gate、弱信号计数、所有 JSON/jsonl、stdout/stderr 和所有已产生 PT；不改阈值、不补随机种子、不裁掉负结果。强制终止时实际工作保持部分或未知，不能从缺失报告推断零工作。启动尝试后，只有可靠 supervisor leader 回执才能把 scientific_started 从 unknown 变成 true。

## 公私名单和机械归档

完整正常结果白名单为 24 个公开结果文件（另允许 FAILURE.json），104 个私有 PT；这来自本轮保存点，不能沿用旧 38 文件表。结果集合、真实计数、科学 passed、运输身份门和归档完成分别报告。未知或额外文件保留在独占目录但不自动纳入公共包。旧权重、train batch、梯度、initializer、模型输出与恢复状态始终私有。

原件完整保留。17 个固定私有阶段组 + 私有输入组 + 公共组，共 19 个原 ZIP 放 archive_originals。每个 ZIP 逐成员 SHA、CRC、成员集合核验。小于等于 4MiB 的 ZIP 按原字节复制到 artifacts；超过者保留原 ZIP，并生成不超过 2MiB 的有序 byte parts，重组 SHA 必须等于原 ZIP。不裁切 Tensor、不降低精度、不重新科学执行。96MiB 为预声明交付总字节门，实际交付文件数由原 ZIP 字节机械决定，不能伪称未观察的正式云 artifact 数量能力。分片仅服务本次已经因真实版本不兼容而选择的单个 ROG 作业，不提交额外云作业。

所有归档必须在 ECHILD 后进行。最终 manifest 同时列原 ZIP、实际交付件、成员身份、公私标记、科学结论和归档错误。包装错误不覆盖科学结果，原数据、日志、原 ZIP 和失败候选均不删除。运行前 actual 目录必须不存在；由唯一调度者审批后创建空 cwd 并按唯一 idempotency_key 启动。
