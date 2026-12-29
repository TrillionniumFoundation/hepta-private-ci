# u32 整数预算与真实 HIA 事件宿主

按预注册提交 `7ee5613ba061ea4658fd59164a3824a1d8780c78`，在同一解析四过程模型上完成 522 个计划。458 个原小预算方案与此前实际 HCSN 流的最优效用最大差小于 4.72×10⁻¹⁴。64 个大预算组合来自 16 个已有场景，K 取 65,537、16,777,215、2,147,483,648 和 4,294,967,295。大预算执行了真实 HIA 预算扣减。大预算效用由解析模型给出，没有额外 Torch 轨迹或新自然数据。

## 数值核验

原求解器用 48 位十进制，64 个大预算组合另以 80 位重算。后验用 108 位、闭式连续目标峰值附近的整数比较、独立 Halley 根迭代和分余数三分搜索。小预算则重算全部总量。586 个结果区间均容纳相应的独立解及所选动作的效用。最大报告遗憾上界为 2.396×10⁻³⁷ 以下，适用条件为本次精确十进制输入、固定解析方程和原十进制向外扩展模型。这个数值不约束先前浮点物理流的计算误差。

目标净收益函数最多调用 63 次，四条余数组最多累计比较 236 个不同总量，均在预定搜索工作上限内。小预算穷举复核的全部调用单独承担。7 个越界或类型错误输入均被拒绝。相邻差分不确定的合成例触发保守界，实际方案未出现未决余数组斜率。

## 宿主记录

沿用增量 26 的 events.cpp 和原 budget_guard.hia。VM 和直接 ABI 的 2,610 组纯调用各自符合预期。子进程对每个计划重开五次，执行四种晚期目标和一次截止。主路径 5,220 条消息含 2,610 次早期调用、2,088 次晚期调用、522 个截止事件，合计 4,698 次原生调用。1,108 次揭示时的余额低于初始预算，2,072 次发生实际逻辑扣减。晚期只发送目标编号。后验从压缩原始字节逐行重建余额、调用计数、拒绝状态与顺序。

早期扣费变化、测试替身少返回 1、非法事件三组的完整消息哈希均与增量 26 原控制组相同。16 个非法事件在预期位置被拒绝。替身只在独立诊断组运行。第一次后验把最后一个超支反例的后段错误地清零，导致完整行比对失败。按原存档修复对照模板后复验成功。[更正记录](REVIEW_CORRECTION.json) 保留原脚本哈希、原错误向量与重建方法。没有改变预注册、重跑 HIA 或放宽断言。

## 编译器来源

预注册 [SOURCES.json](../hcsn_cell_u32_hia_20261229/SOURCES.json) 的公开 Hepta 目录引用为 `632c7a928a762b2de842fed56f4d658ad07ff675`。本次实际使用历史原包 [11ce24d7](https://github.com/TrillionniumFoundation/Hepta/commit/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)，为满足先验同时要求的四入口文件身份和历史实现哈希。hia_agent_assembly.py、hia_core_api.py、hia_program.py、hia_program_runtime.py 在两个提交的 Git 对象和 SHA-256 逐一相同，均通过原入口检查。执行版本与目录引用需要分别记录。

时间以仓库提交元数据 UTC 为准。原实现标识 d9893c53… 在 [0833b58f](https://github.com/TrillionniumFoundation/Hepta/commit/0833b58fbced0cbeac2c45b3349ad9474f9aa81d)（2026-12-28 07:10:12）至 11ce24d7（15:17:39）的 49 个连续提交中保持一致。632c7a92（2026-12-29 08:25:01）修改 hia_program_native.py 并加入 hia_binary64_profile_dispatch.py，默认实现标识变为 9b660520…，仅比对四个入口无法发现这一变化。默认实现输入为 36 或 37 个模块和 4 个 ABI 文档，附未选用替代后端的空标记。[ORIGINS.json](ORIGINS.json) 给出来源、完整摘要和版本范围。哈希无法单独证明历史归档当次检出的唯一提交。

本次动态库的 13,720 字节、504 字节机器代码段、核心程序、实现身份和 ELF 哈希均与预注册原件一致。Python 3.12.3、g++ 15.2.0、单 CPU，峰值 RSS 40,804 KiB。求解与小预算穷举 50.147 秒，编译 0.857 秒，VM、ABI 与宿主 1.217 秒。没有训练或权重更新。HIA 在这里执行 checked u32 余额逻辑，优化器运行在 Python。未验证生产 Cell 准入、真实用户操作、跨硬件收益或跨任务 RSI。

## 复现

[原始收据](U32_HIA_RECEIPT.json) 与 [后验结果](REVIEW.json) 分开保存。MAIN 和 RESEARCH 对应提交 907b039b、b89b5429。BALANCED 指向前次整数均衡试验的 BALANCED_RECEIPT.json。后两条命令只使用 Python 标准库，最后一条读取四个公开 Hepta 原始快照核验实现身份。

```sh
p=research/hcsn_cell_u32_hia_actual_20261229
sha256sum -c "$p/SHA256SUMS"
python3 -BS tools/hcsn/cell_u32_hia_actual_20261229/review.py "$p/U32_HIA_RECEIPT.json" BALANCED MAIN RESEARCH
python3 -BS tools/hcsn/cell_u32_hia_actual_20261229/origins.py ROOT_7ABCF220 ROOT_0833B58F ROOT_11CE24D7 ROOT_632C7A92
```
