# Agentd、Neuron 与 Cell 的离线消费核验

**本机重跑 47 项上游测试和 304 次 HIA 原生点积。实际外部采用、独立授权、已确认信用批次与新增 Rust 主体运行次数均为零。** 真实三档隐藏向量可由现有 Python 数值头消费。原生投影入口仍有宽度限制，真实跨所有者复用还要验证当前授权、训练来源与独立评估。

[本机汇总](OFFLINE.json)区分上游原测试、存档复核和本机数值比较。[身份清单](SOURCES.json)固定 84 个公开文件的路径、提交、Git blob 与 SHA-256，并绑定三档交付包的输入文件。只读取公开仓库，不访问线上 Agentd、不签发身份、不写真实账本。以下为固定时间截面的结论。

## 直接运行了什么

| 上游源 | 本机实测 | 范围 |
|---|---|---|
| [Agentd 整合头 47968a0](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47968a0e316a26ecd8a27afdefb449c5c42d55ea/tools/hcsn/editing_continuation_20261228/native_bridge/hardening_v2) | 5 项原始 Python 控制通过，实际启动 4 次无模型子进程 | 检查优化模式拒绝、子进程否决、非零退出、终态发布失败和正例 |
| 同一提交的 [UI 值桥](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/apps/hepta-control-ui/src/agentd_bridge.js)及浏览器服务 | 6 项 UI 测试和 3 项标准流测试通过 | 内存模块端口与假宿主，无实际网页导航 |
| 同一提交的 [Cell 数值端口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47968a0e316a26ecd8a27afdefb449c5c42d55ea/qualification/cell_circuit_route_20261208) | 7 项原始测试通过 | 冻结映射、动作次序、路由平局与前置拒绝，未调用 Rust Circuit 进程 |
| [B04 双会话 a17a398](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a17a39832597936e79e9bd546b0ea21903fd1966/research/chain_joint_replay_20261228/phase_108_joint) | 26 项原始测试通过，verify108 输出与上游归档逐字节相同 | 两次受控会话只使用同一份任务输入，一组验证撤销后拒绝。归档明确普通学习捕获、普通信用、模型增益、生产和第三方采用均为假 |

Agentd 分支从 4fb79cc 前进一笔至 47968a0，新增两份回放报告。其[六组原生测试摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/research/agentd_integration_528c/agentd_second.json)复算为通过 1,852 项、跳过 8 项。该数字来自较早的集成树。本机缺少 cargo、rustc、Just 和 nextest，未重跑这六组，也未构建原生工作进程。

## 实际数值和传输检查

1. 从[旧原生夹具](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/native_bridge)读取 tiny、旧 0.1B 两组隐藏向量和新旧投影，执行 64 次 HIA 点积。按最近偶数舍入后加 Q24 偏置，16 行与存档 Rust 输出全同。误用仿射头的向零除法会改变 64 个分量中的 32 个。原存档含 45 项检查。除顶层版本字段外，本机重算的 V1 摘要与 [V2 公共报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/research/agentd_integration_528c/bridge_result.json)一致。未从 V2 原始日志重新提取数据。
2. 读取三档权重包中每档 10 个历史隐藏向量、原 ACT 及调价 ACT 头。重新执行 240 次 HIA 原生点积，与交付包中保存的完整点积值逐项一致。将 1,024、2,048、2,560 宽的原始向量及每个头同时补零到数值夹具要求的 3,072 宽，逐一调用原 numerical_head、head_digest、native_outputs 和 strict_action。60 行共 240 个分量都与偏置进入累加后向零除法的结果一致。补零仅验证仿射算术，不能声明六路输入模式或正式模型配置成立。值行设为 0，未校准的不确定度行设为门限加 1 个整数单位，60 行均弃权。
3. 60 份无动作的摘要进入仓库 UI 适配器，使用进程内只返回拒绝的测试端口。只演练 request_reconcile 形状，不把模型分数变成控制指令。60 次拒绝符合预期，另有 120 次代次与字段前置检查拒绝。没有外发请求或发布收据。不能把这些数字解释为用户采用或实际拒绝率。
4. [原本地选择规则](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e1ee9f02de1abe32382d041b4aa6c66ca7577f00/research/chain_hepta_adoption_20261228/sealed_readout)对两版本的采用、暂缓、保留、回退进行枚举。递归生成与逐个分类 32,768 条五步序列得到相同的 254 条，列表摘要与上游一致。只重算决策空间，未创建任何采用事件或重放原生收据。[配对归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6c2f6974a6e9355dda06fb041aef3ad337627566/research/chain_hepta_adoption_20261228/paired_delivery/summary.json)仍然保留旧版且未结算。

## 仍需真实所有者完成的部分

- [PinnedQ24ProjectionV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ccc0368a0d4cdda750c554f99d936121bd037cfd/codex-rs/hepta-infer-core/src/pinned_projection_v1.rs) 的输入宽度上限 1,024，输出上限 512。三档中只有第一档的原始宽度可直接满足前者。完整源身份必须与模型、预处理、量化等声明一致，不能静默切片。新的低维公共表示要单独绑定编码器、归一化、代次和用途，再由所有者检查。
- [跨所有者准入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/codex-rs/hepta-agentd/src/cross_owner_terminal_validation.rs)核对原训练来源、接收方的独立 Replay 授予、当前发布头、有效期、系统纵向评估、独立选择、数据集快照、账本头与目标。预览始终为 DENY_ALL。发布、被另一所有者选择、被实际消费和获得独立终局反馈应分开计数。
- [Neuron 数值夹具](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/codex-rs/hepta-neuron/src/plasticity/real_time_credit_tests.rs)的 11 对时钟常量由独立 Python Q48 递推及 Decimal90 复算，Q24 最大误差为零。路由、错排、均值、无资格迹四组和裁剪顺序匹配。该测试区分回报发生时刻和可获得时刻。模型自己的预测不能作为独立反馈。
- [账本约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/codex-rs/hepta-learning-ledger/src/causal_v2.rs)要求生成者与观察者的主体、凭据链及签名键彼此独立。结构检查之外还需宿主信任验证。Q32 夹具中 60＋30＋残差 10 等于 100，残差改为 9 时拒绝。这只复核守恒。真正的[终局写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/47968a0e316a26ecd8a27afdefb449c5c42d55ea/codex-rs/hepta-intelligence/src/outcome_credit_v2.rs)还需已生效决定、时间水位、独立结果、同一回合和结果标识及已终结批次。若结果已落账而信用尚未落账，必须保留部分回执并按原身份协调。

## 离线复现

在本研究仓库根目录执行。G 指向本机已含 SOURCES.json 所列公开提交对象的 Git 仓库，B 指向三档交付包解压目录，H 指向 [Hepta 编译器固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)的包根目录。S 是新建的独立来源目录。物化程序禁用 Git 惰性下载。Linux x86-64、Python 3.12、NumPy 2.3.5、Node.js 24.24.0 实测。离线运行既通过固定 HIA ELF 复查，也通过从源重建该 ELF 复查。

~~~sh
M=tools.hcsn.owner_check_20261228
python3 -B -m "$M.materialize" "$G" "$S"
PYTHONPATH="$H" OPENBLAS_NUM_THREADS=1 python3 -B -m "$M.verify" "$S" "$B" --check
~~~

本次通过 GitHub 只读接口逐份取得公开原件，逐个核验 Git blob 和 SHA-256。上面的 Git 物化命令供已有本地对象库时复现。若已有固定版 q24_dot.so，可改用 `--dot /path/to/q24_dot.so`，程序仍检查 ELF 身份。只在临时目录执行测试并输出聚合数字。
