# FrozenContinuation 构造、验证与原生 readback 协议

## 输入身份

输入是已验证的全可达 MP1 联合图、每状态 V* 的包含区间，以及固定 eta 的 F64 大端十六进制位串。
graph_sha256 指 JSON sort_keys/separators=(",",":")/ensure_ascii=True 的 canonical 字节摘要，不含末尾 LF；文件本身的字节 SHA256 另存 artifact manifest。
合同、objective、body、全部 Ready state_id、terminal、合法菜单和完整联合计数律均进入图身份。摘要仅作内容绑定，不作执行授权。
本参考 stricter registry 要求所有可达 Ready 的 continuation 加 terminal 恰好各一项；Native 自身可允许额外条目，本协议不会因而漏掉可达项。

## F64 转换和可核误差

对 V* 区间 [l,u] 取精确有理中点 m=(l+u)/2，转换为 f=RN-even(m) 的 F64 字值。
独立用相邻 F64 字值的两个精确有理中点核验 m 所在的舍入格；相等端点只允许 f 的尾位为偶数。
每项保存 value_bits_hex、value_hex、原始 V* 区间、m、|f-m|、邻格中点、邻字值及 tie-even 判据。
f 不必落在 [l,u] 内；当真值非 dyadic 且区间比 F64 ULP 窄时，强求包含会错误拒绝正常舍入。
可证明 |f-V*|<=max(|f-l|,|f-u|)。该精确上界与区间包围宽度、Native 运算误差和统计误差分开。
terminal 固定导出 +0.0 原字值；重新计算摘要不能使非零 terminal 通过合同。

## Native target 字节构造

域字节为 hepta.bellman-operator.frozen-joint-entropic-target.v1，无额外 NUL。
先追加 target_id：u32 大端 ASCII 字节长度和原字节；随后 reward contract 的 32 原字节、eta.to_bits 的 u64 大端、entry 数量的 u64 大端。
按 state_id 的 ASCII/BTreeMap 顺序，每项追加 state_id 的相同长度编码和 continuation 的 u64 大端 F64 位串；SHA256 得到 Native 源码定义的目标身份。
Digest32::of_bytes 使用 SHA256，StableId 受限 ASCII 且最多 128 字节；相同 framing 的 Python 计算只是兼容参考，不是 Native 构造器执行证据。
原子联合 count law 不包含于 target_digest；它通过独立 graph/model 身份绑定，不能把 target_digest 当作完整决策 provenance。

## 可执行检查门

构造后 verify_packet 按固定 source commit/Git blob、graph、eta 原字值、reward contract、全部 entry 集合/顺序、terminal、target_digest 和每项精确舍入证书完整复核。
三个 native_*_verified 字段必须保持 false；未运行的原生 readback 不得以来源声明替代。
使用导出的实际 F64 字值重新按完整联合律计算数学 T(f)，记录每状态残差 f(s)-T(f)(s) 的包含区间和统一绝对上界 rho。
如果数学 frozen-target argmax 已获认证，并且与 V* 表的认证动作相同，记录该数学行动的交叉证书；这仍不是 Native precharge gate 的运行记录。
所有重叠按固定规则保留 unresolved；没有针对平局的事后字值微扰，没有通过放松门强行取得选策结果。

## 与 Native 的待接事务

调用适配器应先核查 source/runtime 身份，再用 f64::from_bits 读取 eta 和每个 continuation，使用 StableId::new 并调用 FrozenJointEntropicTargetV1::new。
逐项 continuation_value 的 to_bits 必须与 packet 一致。实际 target_digest 需通过只读 getter 或真实 estimate 的 target_digest 核读；当前代码未提供整张 target 直接导出桥。
模型须按原子联合 count、reward_raw、next_state_id 独立核读，不能只核对边际或 rounded probability。
Host 每次决策还要绑定相同 snapshot、context、model 和 target，先完成全菜单与图证书 admission，再允许实际 charge。
即使数学 Q 有严格间隔，Native 的 F64 backup 仍需误差证书；若用误差界 E 比较，还要覆盖 owner 的 1e-12 阈值及 best+threshold 的加法舍入。
本轮 native_numeric_error_bound=None，native_precharge_gate_executed=false，native_policy_regret_certified=false；不提供虚构误差常数。

## 预定反例和诊断

原始 V3 Adaptive 的错误冻结 Text 将被新 V* 表排除；四个正确值的平局保留 unresolved。fee 与 gain 夹具分别提供严格 Emit 和严格 Text 门。
tiny 夹具示范“数学真收益为正”和“带 1e-12 阈值的 owner 选择”是不同义务；未观测的 Native 执行仍不作断言。
四个固定 bridge 负例为缺 entry、错误 eta 字值、重新摘要后的非零 terminal、错误 target_digest；必须按对应合同拒绝。
区间算子、输入图、费用和所有拒绝均固定先登记；原 Native fixture 和任何先前失败结果不会被覆盖。

## 证书的适用范围

这是有限、已闭合经验联合律的参考协议；原生构造器/模型 materialization、真实 backend、deadline/receipt 和一般 recursive NDU 均尚待接线。
共享参数或全局约束不允许逐节点独立拼接时，需要扩充状态或改变可行政策表示；本桥不能把该条件“证明成已满足”。
