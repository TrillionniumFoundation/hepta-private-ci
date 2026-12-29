# Actor72 C 实际原件独立核验

本次独立只读 normal 作业 `1a2b58e47d5-d253-390ed` 实际 succeeded / exit 0，完整、耐久 stdout 982 B / stderr 0 B。858 项检查全部通过，审计不调用任何模型、actor、exp/log、native C0、评分、目标源、更新或有限差分。

## 原科学来源及实际结果

原 G `1a2b565350d-d253-387ab` 仍是 FAILED / exit 1。它已完成的原件由独立 G 只读审计 19,343 项验收。新 composed C `1a2b583302a-d253-38eca` 在该组合证据之上实际成功；二者没有混写。

C 的 35 次命名调用是：20 次固定事件 log、5 次 actor、1 次 moment log、1 次路径 CE、1 次 context CE、1 次路径 mass、5 次 floor pullback、1 次参数 bar 合并。全部 35 request/return 对和两个完整总返回，经 72 captures、2 events、74 frames、4 ACK 组保存并完整独立展开。全部原 source / executor 字节、两整 ZIP 的 SHA / EOF / CRC / 成员、正常与 child 两流、源码前后验和完整 cache/evaluation digest 已核。

保存的外部 CE 为 0.7365639201165476；两 context 为 0.7243606627238265 与 0.7493935619369615。原 actor_w 45 词、actor_b 3 词、actor_mass 24 词，共 72 个梯度词已从记录器的原 NPY 数据直接复制。没有重新 np.save，没有重算梯度；此结果尚不是有限差分资格、NDU 计算、训练更新或收益改善。其精确来源见 C_GRADIENT_WORDS.json。

## 紧凑发布范围

紧凑包包含独立核验完整源码/输入、正常请求与启动/终态/完整两流、858 项原检查、完整原文件清单、所有捕获身份/顺序账本、原梯度 NPY、完整结果与结论。它**不包含重复的大 journal、全模型 NPY、完整 C 两 ZIP 或新 28.5 MB 只读 ZIP 内容**。这些原件均保留在 ROG，由固定身份定位；紧凑包不能替代原件归档。

新只读权威原归档为 first_readback_v1.original.zip，28,537,509 B，SHA256 d7fb8197ce544a97a1f1e0c7864cf4daa71e7bbd8dfced111ff5f0edb81bc203，53 成员。独立 h_file_info 再次全 SHA 相等。按根要求另存 gzip level9 / mtime0 传输副本，14,418,437 B / 545ca2331d10c01a7ba297fda736ca54a589be72cabcb5ab9b80270e3bb96069，实际完整解压与原 ZIP 相等且 53 成员 CRC 全过。该 gzip 未转运；后续 xz 请求在 dispatch 前被取消，未启动。

原代码第一次本地 AST 发现一处未冻结的缺括号，原源和错误说明均保留；修正后 13 Python AST/compile-only 通过，才有本次唯一正常审计。这不是科学失败或科学重试。
