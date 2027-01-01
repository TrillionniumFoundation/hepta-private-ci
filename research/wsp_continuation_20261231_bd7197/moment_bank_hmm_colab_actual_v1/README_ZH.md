# 正常 Colab CPU：固定 HMM 实际结果

科学子进程 exit 0、3.907269922 秒，provider succeeded，正常 collect 完成并释放 owned runtime。只派发一次科学子进程。

1,446 棵完整确定性树 × 四个固定初始联合 law，5,784 次比较；完整参考访问 174,956 节点、131,940 终端路径，11,568 个一二阶矩相等检查通过。实际从文件消费 69,408 字节 F32 权重，5,784 次双输出 head、11,568 次 F64 行点积。四个所选树 213、193、213、213 均为对应精确最优树，regret 为 0。F32 bank 与独立 V8 结果原字相同。

原 checkpoint/面板读取、随机样本、训练、native、生产采纳均为 0。完整枚举仅适用于声明的有限信息结构；本轮不比较 BP，也不证明旧 2×48 编辑预算的表达能力。

完整213成员原 ZIP 为9,464,545字节，SHA c87dbe865d7f37450961d311034fa1f5d4b505eb2ff5036bf1b61b7af412c3da，保存于 Library 证据第6版。FULL_ARCHIVE_MEMBER_MANIFEST.json 列出全部原成员。independent_result_review 只核保存数据，未重复 head、reference、DP 或 native。
