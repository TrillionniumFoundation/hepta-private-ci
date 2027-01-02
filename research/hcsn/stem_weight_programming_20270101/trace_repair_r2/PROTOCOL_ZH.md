# 实际失败到有限整数权重修复

## 固定输入与范围

基线：TrillionniumFoundation/hepta-private-ci，ff7a0dc462821bdfc168728f29168cc189846fab。
只新增 object_tasks/trace_repair 四份源，不修改原模型、求解器、Session、应用评估器或阈值。
开发者见过旧试验整体结果，旧 TRACE 不能再称盲留出。新组合任务由独立作者持有。

开发选择预先固定为 phase=trial、layout=default、case=drop_once、arm=parent_native、proposal_ordinal=1。
只用父失败，旧 child/direct 不作为目标标签。原 TRACE SHA-256 为
474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3。
已发布归档 research/hcsn/stem_weight_programming_20270101/xcalc_session/evidence_attempt1.tar.gz
的 Git blob 为 5624fb412f3acf1552f6004c2cab8ed2816829f3。
投影记录原行79–84，分别为owner_start、前观察、owner_observe、dispatch、后观察、owner_feedback；
各行摘要包含原LF。失败投影SHA为cf6af3ab4da6c63f9481d011fd604bf9aedc1b7f80f9cf90aeb7ffad4c31b45e。
先于候选生成的外部合同SHA为242d3761e42e9bf2cad6d4eb785e9ae055a70a101cc245d7f440ad5e382d03fa。

## 目标、保护与求解

状态顺序为armed,pending,done,failed。父在(1,1,0,0),no_effect上转到(0,0,0,1)、发stop。
外部合同要求同一输入转到(1,0,0,0)、只发observe；确认未派发后保持活跃并重新观察。
该目标不是从失败唯一推出的偏好或权限，不要求当场再点，也不宣称完成。

编辑列从父权重实际first-match active动态得到，不输入规则名、列号、参数位置或预期diff。
守卫、偏置、初始状态、结构维度和40字节几何头全部固定。其余143输入的父一步转移全部保护，
即使保护输入命中编辑列也进入约束；共享列不相容须拒绝。
调用既有repair.propose：更新系数枚举{-1,0,1}并最小化可行值的|candidate-parent|，输出取0/1交集。
first-match至多激活一列使约束按坐标分离，给出声明域内最小entrywise L1。
这是真实有限约束优化，没有梯度训练/SGD，不能称为没有任何优化。
预算10个变化坐标、L1≤14来自单列n+o与2n+o容量，没有固定成预期四个差分。
无活动列、保护冲突、预算不足、类型或身份错误拒绝；父文件和对象保持不变。

## 证据及采用边界

投影绑定完整日志、父、session、proposal、节点、数值头坐标、dispatch、复制回执、时钟和后继revision。
NO_EFFECT要求明确suppression=true和dispatched=false，且前后像素、PRIMARY一致。
仅画面不变不能证明无作用。已知widget map与11glyph校准范围保持；摘要一致性不是owner认证。
候选只供fresh_session_only；不迁移旧pending、proposal或checkpoint，不替换旧模型身份。
总attempts、新鲜度、防重复派发、revalidation和真实权限仍由原Session负责。
本流水线不启动应用、显示器或手机。
143一步保护只对相同状态且非编辑输入成立；进入修复输入会改变后续状态，不能外推所有长任务无退化。

## 冻结与验证

先固定父、失败投影、目标合同，再做公开开发单元检查。开发检查包括一般目标、列置换、幂等、
无匹配规则、保护冲突、预算、错身份、布尔/整数混用、错派发/反馈与过期拒绝，不计正式留出成绩。
SOURCE_LOCK冻结新源与旧依赖；build在create-only目录复验失败证据、调用一次旧solver并存父子字节、
差分、调用数、输入摘要和源前后身份。随后冻结候选精确字节交独立检查器。
独立作者直接解释数值JSON、枚举单列存储域核对真实最小L1，不导入本候选/solver，不固定四个索引。
正式组合协议另冻；失败保留，不根据独立结果重选权重。应用仅在根批准具体协议后执行一次。

## 已有方法复用

repair.py的基线Git blob为99e4769411566814ccf13effd4024dedc68a1ab5。
kl_minimax_f32选择率/发射区间的KL最坏端点F32；safe_binary_blend选择二元概率保留约束下binary64。
它们变量域与整数恢复不同，不代替本solver，也不重复实现。context_owner不替代原Cell/Session。
Temporal V2 R2的Q61完整状态、shadow/真实量化区别、严格动作身份原则有参考价值，tau信用不等于恢复信用。
其既有2806检查及零生产采用不计本轮新增实验。
本轮只闭合实际失败记录→外部纠错合同→最小受保护候选的有限链条，未解决未知目标自主发现、
开放语义归因、全模态知识、自动授权或开放式RSI。
