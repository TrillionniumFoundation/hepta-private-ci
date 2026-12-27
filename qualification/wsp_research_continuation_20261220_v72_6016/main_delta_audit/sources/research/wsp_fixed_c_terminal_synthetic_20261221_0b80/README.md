# 固定 C 终点风险控制：合成资格

唯一冻结事件 40/40 检查通过：20 个终点问题中 15 个精确最优、5 个精确不可行，均与独立全策略/两表根混合枚举一致。6 个抽象路径、2 个 incomplete 和12个明确拒绝也全部符合冻结合同。完整报告见本目录 `Hepta_FixedC_Terminal_Synthetic_Qualification_20261221_0b80_ZH.md`。

## 边界

本阶段没有实际305世界、Actor、Bellman maxDP、Checkpoint编辑、训练或云请求。固定 C 原停止路径子问题增加终点控制容量，不等价于旧196权重编辑。原 Colab UNKNOWN job未被重试、清理或改写。实际世界控制器/封存/资源准备仍在继续，尚未授权科学执行。

## 完整证据

- [Hepta_FixedC_Terminal_Synthetic_Qualification_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-319c050dfb948191aeef8af8c8b1571d_8da960a3c0b48191a74898256d846263&account_id=personal)：877785 B，SHA `0ec35a6384c20e265bb72c075367a815dedee6f6081079061ec42052be607f80`。55成员，含原字输入、全部输出、先前v1/v2审阅副本和仅元数据的实际305接口准备。
- [Hepta_FixedC_Terminal_Synthetic_Qualification_20261221_0b80_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-5f0c8b2f58548191bc99e875d6327eb9_8da960a3c0b48191a74898256d846263&account_id=personal)。

协议 SHA `450265aa808a061c38338f2d6a38e823eec3910dd742c72cf9a442b78a3e5a1b`；RESULT SHA `af684c36c71993bb27241c848358b7f4a3e9fc42f17ad91418723a82a036f970`。所有输入和源码身份见 `source/QUALIFICATION_PROTOCOL_FROZEN.json`。

Git保留了精确输入生成器，但较长的原字 `SYNTHETIC_INPUTS.json` 在完整归档中。输入构造脚本只产生这些合成字节，不运行优化器；已有原输入SHA为 `5505b67f9a7e09cc11fa7cef91e5f9ca0447b48749d693788c1892f90b85fe66`。

完整重现需先核封套、源码和输入身份。原事件的 `output_once` 独占护栏保留，不在原目录重复执行；任何额外科学重现须记录为新的独立事件，不能覆盖原结果或沿用一次授权。

## 实际成本

28次主求解、108个eta、26次独立枚举、85个确定策略、2066个pair-eta检查。Python内部CPU至结果写入前0.118474354s；外部Bash完整real0.243s、user0.148s、sys0.038s。完整记录与测量边界见 `EXECUTION_RECEIPT.json`，输出99374 B。

本目录是冻结研究证据，没有修改产品Rust或运行时实现；因此没有修改已冻结源码来执行工作区格式化，也没有触发无关Rust构建或重复科学测试。
