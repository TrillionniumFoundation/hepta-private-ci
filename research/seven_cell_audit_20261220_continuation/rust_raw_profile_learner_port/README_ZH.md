# A4a：固定 raw-action profile 的内部 learner port

本切片只抽取现有 budgeted raw action-only journal 的内部 learner 接口。真实 ridge 路径经该接口执行；公开 API、permit 的具体 learner 字段、授权 consumer-entry、所有 validator 和持久化 codec 保留。没有新增 journal，不支持 A2 temporal-credit；A4b 仍 OPEN。

## 产品改动

新增 cell_head_training_learner_port.rs，五项委托分别调用原 CellHeadUpdateLearnerV1 的 request check、完整 admission material、原 attempt、原 artifact 和真实 CellUpdatePortV1::propose。training.rs 的 preview/run 在内部借用私有 raw-profile trait 对象；公开签名和 owner/permit 生命周期不变。

新 compatibility 测试放在独立文件，并在原 training_tests 末尾注册。两个 qualification tests 默认 ignored；必须显式选择并提供fixture目录，普通测试不会生成或覆盖历史记录。

types、material、codec、completion、storage、frame_store、budget 和 StrictSourceSet 生产文件保持原字节。基线为 83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a，隔离 workspace 保留原三库233份产品输入和原锁文件，未修改产品 Cargo manifest。

## 三组真实执行

| 执行 | 结果 | ROG job |
|---|---|---|
| 原版本真实生成旧文件 | 1 passed | 1a2966586df-d253-1bbf |
| 新版本冷读同一批旧字节 | 1 passed | 1a29666d03a-d253-1bd6 |
| 新版本既有 raw-profile 生命周期 gates | 17 passed、0 failed、2 ignored | 1a296689c83-d253-1bf5 |

两个 ignored 是已经分别显式执行的 qualification tests，不能重复算作额外通过。17项 gates 包括真实 Candidate/前向、NoUpdate、fitter/retention 错误、原授权 consumer-entry、owner budgets、lost acknowledgement、真实进程退出和文件锁。没有扩到整个 workspace。

原版仅注册相同测试 probe，不引入port或改生产训练模块。它实际运行ridge，fit_attempted=true，两侧retention各2次；先保存admit-only文件及witness，再运行原live permit保存completion文件及witness。原版自身先冷读验证保存正确，新版随后冷读完全相同的一批字节。

新冷读不创建learner、授权适配器或live permit；通过真实journal open/readback恢复历史数据，逐字比较canonical admission、completion、artifact、journal与witness。冷读证明旧格式兼容，live gates另行证明实际新委托路径，不能混成一次虚构的执行。

## 固定旧记录

admit-only journal为8844字节，SHA-256 b7cad08c56ac73a1d4eeb272d698455595d25d655022bcc35e69fa69d9c2e468；completed journal为10302字节，SHA-256 9e544384085e90378a0a8b0e906a8ee2fef9a5c1544f951d9ea4267079d7b0f6。

canonical admission SHA-256为dc8fdbb81e50a49c7ff2ae9900da9785286851e43e9972c8b86bfa7deb73325b；canonical completion为67b931477cc94b5bb4f992e889320fe8e0df0f44b409636c4572f6b29eaccb69。全部8个fixture文件在三轮记录中的pins相同。它们只供历史readback资格验证，不是attempt所有权转移或重新fit许可。

## 精确来源和口径

baseline SOURCE_MANIFEST SHA-256为c4ff57227c659a5f486de0c2356b3f362bc2abd639bbf003a642d1ca8d74873c；new为7b26c3efbf8a146f7541dddf0352ffc406f67b2fce4f28dd36bc7d8f9508fed9。三轮source_changes为空。所有来源、完整stdout/stderr、旧文件、diff、格式化前源码和最终pins均保留。

baseline export完整编译/测试wall=10.483852061秒，new cold read=13.080597975秒，warm gates=0.411930845秒。这些不是learner latency、端口开销或算法收益比较，没有性能优化结论。本轮三组实际执行均首次成功，无需要隐藏或丢弃的失败轮次。

最后执行 scoped just fmt，之后不重跑tests；最终文件对应FORMAT_RESULT.after_sha256。PREFORMAT_SOURCES保留实际测试输入。旧candidate/Cargo.toml的lints警告保留。

PREPARE_WORKSPACES.py、PREPARE_INPUTS.json.gz和RUN_SCOPED.py是实际装配/执行记录，含当时ROG隔离路径；不应在已有目录上覆盖运行。重新装配需要新的隔离输出路径、记录的固定产品文件以及锁文件。产品的两个显式probe通过HEPTA_RAW_PROFILE_FIXTURE_ROOT读取外部fixture位置，测试不修改进程环境。

## 仍开放的范围

原FixtureAuthority是受控policy加真实CellOwner历史，明确不是生产Memory权限适配器。结果证明journal/learner接线、授权生命周期、旧字节兼容及功能行为，不能推出真实用户来源接纳、A2 durable attempt、候选发布、EVAL、selection/adoption或RSI。

私有trait只实现现有raw profile。A2的scalar rows、credit receipt、HEPTACH1 artifact以及不同base/mask语义仍需独立版本化profile，继续复用Store<Profile,W>，不能伪装成ridge材料。
