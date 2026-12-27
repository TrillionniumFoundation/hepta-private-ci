# Cell system audit and HIA progress — 2026-12-26

> 本页保留初次冻结结果。后续生产接缝、Colab 实验、NDU 推导和固定 ELF 全输入证明见 [2026-12-27 持续研究入口](../cell_system_continuation_20261227/README.md)；当前开放项见该目录 BLOCKERS.json。

Hepta 有建设持久状态、可分化 cell system 的实质基础。建议保留执行与恢复骨架，以一个共同契约、两个计算模板、七个功能谱系推进，接通模型、反馈、候选、独立评价和采用。当前证据尚未证明多代 RSI 或全面优于现有 agent。

## 阅读顺序

| 文件 | 内容 |
|---|---|
| [SOURCE_AUDIT.zh-CN.md](SOURCE_AUDIT.zh-CN.md) | 主线/分支实现、真实执行、产品接缝、覆盖边界、精确 SHA |
| [RESEARCH_AND_PLAN.zh-CN.md](RESEARCH_AND_PLAN.zh-CN.md) | 三个核心问题、七类 HIA 计划、神经科学与 agent 基线 |
| [RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md](RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md) | 失败分解、有限候选上界、下一轮预注册消融 |
| [SELECTION_VALIDITY.md](SELECTION_VALIDITY.md) | 跨候选/序贯证明与真实零假设模拟 |
| [HIA RUN.md](../../tools/cells/hia_plasticity_q32_20261226/RUN.md) | 源码、Core、ELF、463+10,000 次资格和失败记录 |
| [BLOCKERS.json](BLOCKERS.json) | 有界已闭合项与开放系统缺口 |

## 范围

基线 `26eb2d635916be55600fdd1c47cc4d07d24e2805`：20,586 个路径全树清点，深入审查 cell/types/neuron/plasticity、Agentd、worker、文档与数值资格；检索 10 个分支前缀的 126 个引用，保留 26 份重点分支来源 manifest。

未逐行审完全部文件或数千条分支历史。本地 2,129 个 research blob 未全部补读，未运行完整 Rust workspace。交付前又复核 main `d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4` 新增的 11 个 WSP 文件；已有角色/provider/worker/QA 路径不变。

## 本轮实际结果

- **QA：** 拒绝非法测量，保留合法有符号效用、分数测量和大整数。12 项测试通过：[qa_validation.json](evidence/qa_validation.json)。
- **HIA：** signed Q32 multiply 与顺序三乘后 clamp；真实 ELF 的 337 个冻结返回、126 个独立 trap、10,000 个额外返回全部通过。生产 Rust generator 尚未切换。
- **历史复算：** 七职责确有 HIA 执行，但 chosen=parent=1116、never-read=1120。E/F 覆盖与选择失配、25 条允许路径上界已复算，保留失败标准。
- **研究：** 共同 stem、七类开发计划、条件成立时跨候选/时间统一错误界，以及多重选择和反复观察的真实统计模拟。

Core 接纳与原生重发射一致性通过；独立机器码精化为 `unsupported`。远端 full-workload 评测超时且没有 measurements；成功的执行结果来自独立加载同一份核对 SHA 后的 ELF。全部失败记录保留。

canonical provider、真实输入与 trust、角色执行绑定、全局信用、未来预测、完整成本下的长期净收益和多代优势仍需验收。本次代码不自动批准模型或结构升级。

## 复算

在仓库根目录：

```sh
python3 -B -m unittest discover -s qa/meta-network-scale -p test_scale_matrix.py -v
python3 research/cell_system_audit_20261226/retrospective/recompute.py --check
```

统计环境与字节一致性见 `statistics/REPRODUCIBILITY.json`；原生命令见 HIA RUN.md。统计模拟、历史复算和原生数值资格是三个不同证据层。

日期以 America/New_York 的 2026-12-26 标记；部分回执是同一时间区间的 2026-12-27 UTC。
