# 有限观察头到 HIA 整数 Bellman：R1

四件新源码位于 tools/hcsn/finite_observation_native_bridge_20261231/，复用原 compiler、ABI、raw validator 和 native owner。当前域为 h≤3、精确 Q16 发射概率、hazard=0、discount=1、单位分类收益、0<c≤1、无剪枝。归一化逐节点除以 Qw·S_h·M。

SOURCE_MANIFEST_R1.json 固定四件新源和十四件原依赖。完整原 head、row、(k,h)、合法动作、三组 admission workload 都进入冻结协议。retained buffer 核对不认证来源或当前权限；实际 owner 调用须另取得安装身份和已物化协议。

作者实际观察 R0 host 9/9、R1 host 10/10；输入是构造的 buffer/receipt，HIA compiler/Core VM/native/provider均0。环境重置后 R0 六份持久原件已回读且SHA一致；R1临时原日志缺失，只保留此前工具观察，未重造或重跑。详见 OBSERVED_HOST_VALIDATION_R1.json 和 CUSTODY_AFTER_RESET_R1.json。

完整域、证明和执行界见 FINITE_OBSERVATION_NATIVE_BRIDGE_REVIEW_ZH.md；两份独审及 ROOT_SOURCE_REVIEW_R1.json 列出复核范围。NATIVE_PRE_EXECUTION_PLAN_R1.json 是待执行方案，尚非已物化请求。其他runtime的526/115项native资格不转移到本桥。
