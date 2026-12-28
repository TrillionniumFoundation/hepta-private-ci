# Stage02 审阅拆分与真实部署边界

基线：hepta-private-ci `5d2dbbb122a9c834beaff6936aa2b4659439086f`。候选：24 文件清单 `3b9a3ceda7b645592a1060db944d8306a10889b1`。下列行数来自当前未完成 fmt 的精确候选与基线逐行比较，不能当最终格式化 diff 大小。没有另外编译这些中间拆分，也没有改变候选代码。

## 可以独立审阅和编译的前置层

| 层 | 精确范围 | 当前改动 | 依赖与权限边界 |
|---|---|---:|---|
| 既有 CurrentCut 组件 | 已发布 #8064 的三个模块、对应 15 行 agentd exports | 原组件复用 | 不把已有独立资格算成本次共同树资格。|
| 描述值与容量检查 | agentd/predecision_input.rs、predecision_input_wire.rs、lib 的一个新 export；contracts/authority_frontier_file.rs | +81/-0 | decode 复用现有 canonical wire 并逐字 roundtrip，只返回公开 request；capacity helper 调用原完整 frame encoder，不创建任何 store。|
| 原始 TurnStart 能力接口 | worker/native_turn_start_authority.rs 与 native_app_server.rs | +77/-2 | 新请求类型仅 driver 私有构造，核对原 TurnStartParams 的 payload digest 与 thread；binding-only 原 issuer 经默认 trait 适配维持原策略。新 operator 自己拒绝 binding-only claim。|

这些前置层没有依赖新的 operator binary，可以按此顺序形成可编译的审阅提交；这是依赖分析，实际中间提交的编译资格仍未执行。

## 实际 operator 调用层

新 binary 使用自己的私有模块，不新增公共 authority constructor：

| 新文件 | 当前完整行数 | 角色 |
|---|---:|---|
| operator_private_storage.rs | 146 | 私有目录与同 FD 创建、配置读取、FIFO 拒绝 |
| operator_runtime_config.rs | 159 | 显式同用户配置、原 canonical request、整批唯一输入检查 |
| operator_final_use.rs | 212 | 真实随机签名 key、Pending/Issued、整批 frontier 容量、正式 claim |
| operator_runtime_owners.rs | 158 | 正式 clock/frontier/registry/CurrentCut 组装 |
| operator_runtime.rs | 229 | 冻结原任务、真实 capture、完整保留失败、Memory/ModelUpdate、只读回查 |
| bin/hepta-operator-self-imitation.rs | 57 | 显式 --config / --validate-config / --inspect 入口 |

这六文件合计 961 行，另有 prepared task +25/-1、Memory consumer +25/-26、Cargo manifest +5/-1，以及真实 integration tests。其核心对象彼此通过私有类型关联。若严格要求每个 PR 小于 800 行，当前结构不能诚实地同时满足“完整运行入口”和“每个中间层都实际编译调用”。仅把未被 mod 引用的源码拆到前一提交，会使仓库可编译，却没有编译那些新文件，不能记为组件资格。

建议维持该层为一个明确标注的大型完整调用提交，审阅按上述六个模块分组；前置描述值/typed 接口另拆。若必须进一步缩小，需要另一个有真实产品意义的纯 validate binary stage，并重新冻结、编译资格；不应在正在验证的共同候选里临时增加 stub 或改变 authority 关联来制造小 diff。

以下三项在 24 清单中是用于组合核对的既有相同字节，不应当新增产品代码计算：worker/src/lib.rs、worker/BUILD.bazel、operator_action_dataset.rs。tests/support/operator_training_fixture.rs 也与 stage1 相同。最终 parent/source tree 校验仍保留它们。

## 本轮实际资格状态

* attempt01：编译失败，provider 0；已定位为旧 shared-target neuron artifact 与 fixture Sha256Digest 构造问题。
* attempt02：重编确实包含 ColdRoute；2 个用例执行，0 通过/2 失败，合成 provider 12。binary 的第一个 success 子场景完成 6 capture、正式本地权限消费、candidate 与只读回查，但整个用例失败，不能算完整资格。
* attempt03：同一产品字节、仅两项 fixture 修正；真实编译完成，两个用例都在 AppServer socket 准备阶段超时，provider 0。没有到达此前 Unavailable 分支。fix/fmt 尚未完成。
* 独立原授权 8 输入纯预检已执行并通过：job 1a24c02a4eb-e37d-142a7，child 0，0.706655 秒，8 个不同 Q24 输入、整批 capacity 通过；无 endpoint、owner 或 provider。其 source manifest 与 binary SHA 单独保留。这不是 native 训练资格。

原 Memory authority Unavailable 仍然未解释。不能从另一次成功或宿主 I/O 压力推定其具体拒绝分支。若在 Mac 再现，先加只读首拒绝诊断以区分 registry poison、clock observe/CAS/finish；不调用 now_unix_ms 做诊断，不提高 2 秒门槛，也不重建原 scope。

## 到真实 teacher 的下一条路径

共同树必须包含 Auth 的实际 AppServer/Agentd 接线与 launcher 的真实 Fleet 生命周期，并通过同一树构建。测试通过仅允许继续这条部署资格路径：新私有 Fleet → 原同机已登录账号的 opaque borrowed capability → 实际 ready receipt 的 agent ID/spawn generation/home/workspace/socket → 先冻结完整 8 任务 private config → 显式 operator 调用 → same-process private NativeObservedTurn/final-answer → 真实 Memory 与 ModelUpdate 消费。真实源文件与原始模型响应留在原机，失败不重采。

即使这条同用户路径成功，candidate_adopted、independent_usefulness 与 PoUW 仍为 false。它不建立多用户 A→B→C、外部独立 utility、跨 cell 信用归因或 Foundation model 的证明。
