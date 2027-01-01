# 两个 inline 边界案例：准备完成，尚未派发

本包对同一原 Core 进行恰两例有限验证准备。query 全部 −128；中心全部 +128；半径分别为 2^55 与 2^55−1。预言分别为 route 1 与 route 0。第二例会读完全部 12×128 个距离坐标；第一例在球 0 的第 128 项以闭球等号命中。

原 ±256 提议的半径超过既有 Core 的 2^55 输入 cap，已在任何执行前静态纠正。该记录不冒称运行失败。Core 原字节、所有 profiles、0 warmup/1 repetition、300 s / 10 s / 256 MiB 均不变。

## 准入入口

Root 审核 SOURCE_FREEZE_V1.json 后，才可定义并单次调用 RUN_GATE_INLINE2_V1.js 中的 runQ16GateInline2V1(rt)。rt.files 必须提供冻结的六份输入；rt.tools 为正常工具对象，rt.load/store/notify 为当前会话保存接口。入口要求 q16_gate_inline2_v1_actual_state 不存在。已返回阶段不可重新初始派发；unknown 仅按原身份有界观察。

预先准备与关键字段核查全部在 context 时钟开始前完成。两项正常 inline artifact 登记也在 context 前；其余六 mutation 沿原预算连续完成。全部阶段成功仍只称“待原件核验”，随后由冻结 CHECK_RETAINED_INLINE2_V1.js 验证完整原始 JSON。

## 文件

- Core / workload / literal / objective / cost / REQUEST_SEQUENCE：六份冻结输入。
- RUN_GATE_INLINE2_V1.js / CHECK_RETAINED_INLINE2_V1.js：未调用的协调器及原件核对源码。
- EXECUTION_PROTOCOL_V1_ZH.md：准入、有限范围、失败停门、完整费用及 16 MiB / 512 页原件收取上限。
- RADIUS_CONTRACT_PRECHECK_V1.json：静态合同纠正历史。
- BYTE_FIXTURE_PREPARATION_V1.json：仅一次字面字节展开与 SHA 计数。
- basis / contracts：未修改的数学及已发行正常合同；不是独立 scalar checker 对 shift/循环的准入证明。

整个本包无 Core/VM/native/model 执行。140 点原 workload 的授权 capture 根路径尚未取得，两例结果将不能替代它。same-ELF 两角色只检验固定输入功能，不报告优化加速或全输入机器语义证明。全部分支/ref 写入仍由 Root 负责。
