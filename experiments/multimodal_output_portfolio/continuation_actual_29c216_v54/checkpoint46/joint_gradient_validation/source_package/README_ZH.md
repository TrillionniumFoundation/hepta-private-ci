# 联合 encoder / actor 梯度：完整有限验证与保存读者

状态：**SOURCE_ONLY_NOT_EXECUTED**。本包提供可执行 producer、独立 whole-result reader 和两个分离的 desktop process 外层；本轮只写源、核原字、做 AST/元数据闭包。actual、root approval、真实训练和同目标端点接受均未填。

## 已完成的源级增量

冻结 8cd860 的四个数学源、输入和完整 27-member 原 source ZIP 被保留。新 producer 一次调用原 reference，完成17前向、1反向及4独立 JVP。它把原 root_bound 现有返回保存下来，使第三条完整保存读者能够只用精确整数平方验证所有根端点。四模态相关 law/exposure 的固定小接口表补足原八类负控制，增加的调用数单独列明，不隐藏在17次图前向中。

`saved/jvr_main.py` 是完整数学 reader 入口。八个新 reader 模块不导入 producer，不求根，不运行模型；它们逐条核255个前向根区间、40个 JVP 标量根、全部170前向节点、十个逆序节点、十一条共享边、八条 FD余项、四条 raw-moment JVP、十六原子矩关系和八个保存负例。方向区间相交仅是必要一致性条件。

`HOST_RUN.py` 的 `producer` 与 `saved` 角色是不同的实际进程。保存角色先由 `controls/desktop_saved.py` 全量核本轮 producer 的原 normal/start/status/logs、完整 ZIP/source/receipt/report 及 root collection admission，之后才调用独立数学读者。它不读取失败 f4/DS、旧隐式 actual 或其他任务的来源作为本轮成功。

## 入口和输出

- 安装：`controls/INSTALL_SOURCE.py`，通过交付目录的 `NORMAL_INSTALL.json` 创建全新 source namespace；它只处理源码字节和 JSON，不 import 数学源。
- producer：`HOST_RUN.py --role producer --source-manifest <本包MF>`，使用 `PRODUCER_INPUT.template.json` 的 root-reviewed 具体后继。
- saved：相同 HOST_RUN 的 `--role saved`，完整绑定本轮成功 producer 的八份外部来源后运行。源和 actual identity 相同的模板不能用来冒填未来成功。

producer 的十件数学输出为 `REFERENCE_RESULT.json`、`CALL_OBSERVER.json`、`JVP_ROOT_WITNESSES.jsonl`、`JVP_00.json` 至 `JVP_03.json`、`LOCAL_INTERFACES.json`、`NEGATIVE_MUTATIONS.json`、`RESULT.json`。另有完整 INPUT/REQUEST/ROOT_REVIEW、RESOURCES、SOURCE_BEFORE/AFTER、原 stdout/stderr、PROCESS、STATE、归档/index/report/receipt。

saved 额外输出完整 `SAVED_CHECKS.jsonl`、`NEGATIVE_CHECKS.json`、自己的 `RESULT.json`、`PRODUCER_JOIN.json`、`WHOLE_RESULT_ROLE_MAP.json`。其归档内还保留 producer ZIP 和所有外部原封套；不把摘要当完整原件。

## 真实适用域

这是十节点 exact-real affine-data 验证。初始 μ 固定半半，根为 G 而非外部线性期望；主图 h/β/γ/费用固定。局部 softmax 与 exposure 接口只验证已给小表的微分，不证明实际网络已训练。若 h/β 由 actor 控制，额外导数见 PROOF 第3节。返回的 affine Jacobian 已是总导数，不能再随意叠加一条物理状态链。

真实共享 W/actor 接线仍要解决 keep_live、非 quarter 的份额种子、ordinary J 的 actor-only 恒定，以及 hard decoder/max/机器舍入的不可微边界。生产和保存两轮 actual 即使通过，也不替代真实 paid-J/U 接受门，不能宣布全局 NDU 训练已闭合。

## 审阅顺序

先读 `PROOF_ZH.md` 和 `INDEPENDENCE_ZH.md`，再看新 producer 与八个 saved 模块。原四数学源在 math_source，原字来源在 provenance/joint_gradient；旧已完成 implicit desktop 控制读集在 provenance/desktop_carrier，不借其运行身份。最后审 `RESOURCE_PROOF_ZH.md`、HOST_RUN、五个 controls、完整安装/normal/diff。所有模板审批标志 false、实际槽 null。
