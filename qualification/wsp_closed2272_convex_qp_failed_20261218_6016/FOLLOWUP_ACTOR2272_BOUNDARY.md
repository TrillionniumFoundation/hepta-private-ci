# 原 Actor 审计的下一阶段边界（仅静态准备，未执行）

此备忘录不是当前 QP/LP 封套的一部分，也没有增加其许可或计数。只有当前唯一候选通过存储词门并固定全文件 SHA 后，才可另冻一次原 Actor 审计。

可复用原 `qualification` 实验的 `verify_closed2241.py` 及原 capture/profile/codec/Reader 合同，但不能只把2241改成2272。至少有以下语义变化需要显式实现和审阅：

1. 旧161的1387行不变；fresh128由854行变885行。原2272数组前2241行顺序保留，三个根标签替换；新增31行位于数组末尾，不能假设每个新世界的全体行仍按局部state排序连续存放。对每个world以明确的local-state→combined-row映射处理，逐项校验重复/缺失。
2. 其余125个fresh世界复用原854捕获。三个修改世界，root仍使用原已合格H，新增31行使用新 `worlds/{world}.CAPTURE31.private.npz` 的H及五个原BP4字段。每个state的原q、belief、logit、mass、bank还应核对其原FULL_FORWARD来源，不能用新目标动作当原BP4动作。
3. 全部2272个候选forward每次仅被动观察原 `tanh`。H、Belief/logit、物理mass/bank、terminal q[0,4,5]与对应原BP4字段逐字相等；Q[1,2,3]无需等于旧值。逐个实际合法比较验证相同2^-15/2^-40/2^-42规则及first-legal动作。预期5714 editable、1814 fixed比较和21改标分类必须匹配本次准备。
4. 原两law分别检查闭包边成员关系：正质量后继都必须位于此世界的冻结目标集合。不得将两law边混合为原固定law概率路径。闭包检查是已有边的成员判定，不是value DP或新策略搜索。
5. 旧161与未更换的125个fresh世界共286世界，仍可继承已经求过的目标策略精确值。原 `expected_roots.py` 的旧289行结果不能整表照搬：iid_43、iid_49、ood_51已经从终止动作改为WAIT，其旧终止价值失去继承前提。
6. 对这三个世界，已冻结的Boolean witness记录34个闭包状态的每law非负 `T_a L_l−L_l`。候选动作匹配及闭包检查通过后，可按严格DAG逆序归纳得到各原固定law根值≥`max(V_P,V_R)`，无需新value DP。该结论是精确下界，不是新策略根值的精确数值，不是允许law任意切换的回报保证。
7. 新审计协议必须分别绑定本次LOCAL QP协议、候选文件、候选freeze、完整stored证明、原31 capture/merge、旧854 capture及原完整world manifests。不能继续要求新Actor协议SHA等于LOCAL planning协议SHA；应显式导入原件并保留各自身份。原Actor仍必须满足原2530字节数字profile，而非本地5860字节solver profile。

当前阶段0新Actor、0新value/Boolean DP、0额外优化、0新世界。没有预先宣称“289根继承同一组旧精确值”，没有部署候选。
