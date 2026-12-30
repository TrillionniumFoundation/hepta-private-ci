# 四模态 NDU joint core：执行前源码协议 V1

本协议只冻结 core 供独立审查，不授权执行模型、native、训练或质量评测。当前仅可AST解析、核原文件身份、逐字审读。执行资格将另建入口和RUN_FREEZE，保留本次候选，不能先运行再补门。

## 来源与适用范围

原FourRegistry/FourContract/FunctionalJoint及其32项来源按 e2ad1fbe360902723407a87f3f4cf3bccf8a83cb230b930decb67842d824129d 冻结，本文不改这些文件。JointForward fd5521cb…、JointOwner 1e329e08…与原budget_types 4a308ee9…保持同名义类型。应用包名为four_modal_ndu_joint_v1，放置于research/ndu_portfolio_continuation_20261229/natural_inputs/；使用与原functional资格相同的sys.path导入顺序，不复制成不同类身份。

qualified_tail_codec.py是宏资格tail_codec.py的逐字副本，SHA0217ca6517df7004b62c6edc40d19a72ff2092b3172a476cf815147f3316a0b3。它只处理元信息和区间，未导入独立数学参考。后续执行仍须实际宏核通过全部39有效/24拒绝、85 Fraction/87 Decimal策略与full_capacity数值门。仅有源码审查不算资格通过。

NativeIdentity显式列binary字节数/SHA、最终source-freeze SHA、真实QUALIFICATION SHA与NATIVE_OUTPUT_SEAL SHA。未来RUN_FREEZE须从实际通过原件填写这些值；core不使用占位binary，不自行选择其它可执行文件。NativeRunner.solve只在JointForward已准入的setup回调内使用。该Python host属于可信控制层；DENY_ALL不会授予native输出任何执行权，也不声称Python API是OS安全隔离。

## 源码阶段的固定审查项目

1. portfolio.py的四BIND须对应实际registry generation、实际四请求support、resource digest、法定动作、完整进度坐标/余额及所有边费用。不得采用数学fixture的numerical_only来源。
2. 完整图固定37层/2478状态/7844服务边/2415TAIL/最大宽81；delta=1、M4、R.02与原十进制tick费用、holding256margin不变。编写源码阶段不调用新native或非线性参考来选参数。
3. service是controller+model共2tickets；WAIT只1ticket。TAIL必须持久为固定等待模式并把每个剩余WAIT实际提交。所有模型phase/报价/余额都与原adapter核对。
4. deadline后unfinished模型与controller一起cleanup，再单独close；close费在close提交时才算已付。终端损失仍与宏图内的偏好+stops+close定义相同，不能把cleanup当作提前结束服务期限。
5. 所有原表STATE/ACTION/TAIL、完整policy区间、固定tie、gate、BIND、input SHA、数字域、计数与DENY_ALL须通过原decoder。完整TSV按2MiB上限作为字符串持久；slot/cleanup/计时metadata只放有限canonical JSON字符串，原codec无Python float。
6. fresh恢复先由原owner fence全部5成员，再重建并复核同一原表与完整执行历史。不能重新调用planner；pending/failed/closed恢复仍由原owner拒绝。

## 后续资格的设计约束（尚未执行）

至少覆盖一条完整NDU轨迹及一条commit后、bridge返回前退出的新PID恢复轨迹；两次独立请求各自只能setup一次，恢复后该请求native次数不增加。固定崩溃选择规则在打开结果前写入：选择已接受计划中最后一个initialize提交后；若没有initialize则第一WAIT提交后。移除全部五个raw文件时，只对这种剩余路径不需initialize的恢复作声明。基线functional全四模型资格属于另一阶段，不混作本阶段已执行证据。

对坏输出的变异先独立冻结，须包含wrong model/state/objective/context BIND、input SHA/profile/counts/STATE矛盾、非法chosen action、缺TAIL、错误剩余步、错误root gate/authority与截断。失败不得产生一个可继续部署的partial plan。计划失败、模型调用失败和commit未确认须保留普通异常取证、原日志、已准入ticket与原始私有状态，不退款、不重试science、不用预计操作替代实际调用。

所有成功和负结果都报告实际服务选择、原native W、host wall、物理hook、owner reservation、输出字节、序列化与DB保留量。若最优计划不执行某一种可用模态，必须如实列出；四项可用不等于四项都执行或完成。H36本来不能完成全部44服务阶段。

本阶段不将降低W、胜出baseline、生成质量、四项全部完成或全局神经权重最优设为通过门。包含setup费的完整递归效用若后续审计，须独立冻结、只用执行结束后的费用、另报成本、不反馈同次计划。停止/失败请求不存在完整成功效用时，不填造零成本或最优性结论。

## 资源与归档边界

未来native无命令行参数，内部30,000ms/10,000,000work及外层45s保持原门；Rust probe是已审源码的leaf并继承外层science进程组/cgroup。实际Torch资格仍需独立transport对整树生命周期、总内存、CPU与硬时限作末审，core本身不声称已建立这些OS限制。

任何科学执行前，core/继承源、真实binary、资格原件、全部私有权重/输入、运行入口、资源协议及结果白名单必须全部冻结。公开可以包含计划、数值记录、身份和故障元数据；权重、raw内容、owner DB、实际tensor与未确认外部输出仍为私有。当前未创建RUN_FREEZE。
