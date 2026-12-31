# Full-Z0 v1 固定资格协议

SOURCE_ONLY；原 hcsn_qvi.rs/capture.rs 不改。全部 source 在 SOURCE_FREEZE.json 冻结。没有候选运行、compiler 调用、模型 forward/backward、NDU/root/FD、provider/H 或普通 ref 写入。

## 固定输入

- 同一 AFTER.hcsnq：1526 B；1f87cab3767633a8507537cd05d489c1585b2b9bdfded8023daf748b2ee6fc42。
- 同一 INPUTS.bin：14112 B；25d780570c0b6ddf772a8341b6fec57b8953a03856bf6c26d6f122b774431268。
- 两原件来自已完成 native-head Colab v3。输入/权重正文保持私有，不进入此 Git 源包。
- 固定六顺序：dev_0000_a, dev_1494_a, dev_0000_b, dev_1494_b, teacher_input_0, teacher_input_1。
- 固定长度：80,80,80,80,16,16；四个独立原输入和六个固定案例的重复权重保持父包定义，本资格不重加权、不择样本。
- 原 capture.rs 是 lineage 和输入排列依据，保持原字。本资格直接对原 Model::forward 调用，未执行另一个历史 capture 二进制。

## 顺序与菜单

1. 一次 decode 固定模型，原 encode 回写字节必须相同；一次解析固定 packed inputs。
2. 五个 begin 前置拒绝：empty、16385 帧、首帧 NaN、中帧 +Inf、末帧 -Inf。它们是无效输入 gate，不是新有效科学输入。
3. mode=Omit 的 case0..5，然后 mode=Retain 的 case0..5。
4. 每组原 forward 一次；typed whole 一次；typed segmented 一次。
5. typed begin 后 poison 调用者输入副本并 drop；对自有 cache 逐 word 比较。
6. 分段点固定 sorted_unique[0,1,7,8,9,N/2,N-1,N]。N80 有8点，N16 有7点。
7. 每组一次 premature finish 在额外 opaque checkpoint 的副本上拒绝；源 session 不变。
8. 所有 whole/segmented 完成后检查 no-op、overrun、zero advance；保存 guards 后完整 inspection。
9. 原/whole/segmented 整个 Output 逐 word 相等；Retain 包含每步448个 f64。另核 Omit/Retain 的428 core words 相同。

## 精确成功计数

- 12 组，12 原 reference attempts/successes，704 reference successful ticks。
- 24 typed begin attempts/successes；1408 typed step attempts/successful ticks。
- 24 typed final readout attempts/successes；另12 premature finish 拒绝不做 readout。
- 总36逻辑完整路径、2112成功原step；没有额外 training/backward/gradient/NDU。
- 104 checkpoint 与104 resume：92段边界＋12早 finish 副本。
- 5个 invalid begin 前置拒绝。
- 438结构/比较检查，1,389,776逐word比较，268完整binary records，16,577,568记录字节。
- 完整菜单最后一门核上述计数；静态推导在 STATIC_MENU_BUDGET.json。失败时允许前缀计数不足，但不得标完整通过。

## 原始产物

GROUP_00.words 至 GROUP_11.words，全部 create_new，分别保留 reference Output、whole 初/末 inspection、guards 后 inspection、whole Output、每个分段 checkpoint/resume 两端 inspection、segmented guards 后 inspection、segmented Output。

每条 record 为小端 u64 的 tag、word_count、全部 words。完整 layout 见 WORD_LAYOUT_ZH.md。原始位串为证据主体，RESULT.json 不是替代原数组的摘要。

RESULT.json 保所有组成功/失败、原始首错字符串、计数、cleanup errors；FINAL.json 为磁盘收口，stdout 是更晚的 stream-final。最终 stdout 写失败不能自证成功，外层必须验证真实 exit0、完整流、EOF和所有原件。RESULT/FINAL 写入失败可以保留较早磁盘 pass，此时最新 stream-final 必须 rejected，整体不能接纳。

Rust File drop 的 close 错误不提供显式返回；本 driver 逐记录 sync_all，不宣称其等价于可观测 close 成功。正常外层 owner 必须保留其实际 close/捕获状态。此源包没有私自替换或声称正常 provider owner 已通过。

## 失败行为

所有12组仍按固定次序尝试；某组数值/检查失败则保留该组已写原始 records，记录原错并继续有限余组。typed step 错误额外尝试保存当时完整 inspection；其写失败另入 cleanup_errors，不覆盖 native 首错。原 Model::forward 失败没有可公开取出的部分步数，显式 reference_failed_partial_ticks_unknown=true，绝不把未知部分记为0。

单件/总量写前 cap、IO失败、外层截止都是拒绝；不能删除坏组、改分段、加容差、换模型或重跑择结果。预计数据量不是耗时承诺。预算耗尽也保留前缀。

## 验收边界

必须同次编译 reference 原函数和新typed函数，并在同一解释器/二进制/CPU runtime 内执行。固定编译输入可由 Root 用真实 toolchain pin 绑定，不能把历史 compiler hash 或原 native-head PASS 直接继承成本次资格。

最终接纳需要：输入/源码前后全pin一致、二进制真实build receipt、exit0、原始完整捕获、12组全部通过、精确计数和268 records全部完整，才能说此固定菜单的 full-Z0/resume 位级等价通过。正常 cloud profile、artifact运输和生产接线仍需各自真实证据。
