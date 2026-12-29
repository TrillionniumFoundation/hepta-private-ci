# 普通 Agentd 宿主部署材料：只读观察

本记录补充 [HOST_COMPOSITION.md](HOST_COMPOSITION.md)。它区分实际服务/材料存在与普通 Agentd 的 owner、信任、许可和调用关系已经接通。此次没有安装、启动、停止服务，没有调用推理/评价，没有更改 slot、owner 状态、Replay 许可或 writer lease。

## 实际观察

- main/mac 的 HeptaRuntime controller 正在运行；x230 的 HeptaRuntime operator 正在运行。沿服务明确的 runtime-config 参数读取结构投影，确认它们配置了 HIA worker。所有声明的 x230 worker 路径已在 x230 实际检查为存在。
- HIA issued manifest 提供 HIAAgentService 的 acquire_slot / invoke_lease / release_slot。它与 AgentdIntelligenceInvocationProviderV1 是不同接口；本观察没有证明两者之间已安装部署适配器。
- desktop 的 hepta-inference-uds.service 正在运行，明确入口是 private_uds_gateway.py，其源 SHA 和 Handler / PrivateUnixServer / main 类型已记录；只静态识别到 /health、/routing、/v1/models 路由。没有发送请求，也没有证明它具有独立 scorer/evaluator 身份或普通 Agentd 资格。SOCKET 声明由静态路径解析器标记为未解析。
- pocket4 的 source-health 学习服务正在运行，neuron-learning 服务未运行。明确配置分别为 heptatrader.laya-resident-config.v1 与 heptatrader.neuron-learning-config.v1；前者确有 canonical owner、evaluation/state 目录声明，所检查目录存在。它们属于交易领域，尚未验证能作为普通 Agentd 当前 run 的授权 owner。
- 仓库部署模板的两个默认 LaunchAgent 路径 ai.hepta.gateway.plist 和 ai.hepta.installed-live-watchdog.plist，在此次 main 用户路径不存在。这个观察不覆盖其他 label、其他账户、系统级服务、容器或直接启动的进程。

## 十层绑定结论

JSON 的 ten_layer_binding_status 逐项记录 identity、current-owner authority、activated learning trust、run factory、cell/scorer、selected evaluator、唯一 ledger/witness、Replay、artifact publication 和六阶段/next-use。结论是：这些普通 Agentd 绑定没有由此次观察证实。不能把 effective_config 缺少字段写成资源全局不存在；也不能把一个正在运行的 HIA、推理或交易学习服务当作已获授权的普通 Agentd owner。

## 最新源码边界

固定源码 ref 为 6bb85878eed3cacb0e1f11a18efcae0d610e734e。新增 research_joint_portfolio.rs 已实现并从 lib 导出：冻结 joint Bellman values 接 MP1 sole owner、工作预算检查、decide，以及独立的 confirm_refinement / confirm_emission。返回 authority 为 DENY_ALL，语义绑定是 caller 声明；它是已完成的 opt-in 研究 seam。普通 main.rs 仍只按 authority flags 安装 runner，本次没有找到普通 CLI 对该控制器或完整十层学习生命周期的安装。

最小后继接线应先在具备 committed factory、typed Cell、learning runtime 的共同候选树中实现部署专用 open 适配器与 bootstrap，复用真实 Fleet/authority/trust、同一 Arc sink 与已有执行 owner。现有 HIA 和 UDS 服务是可继续核查的执行端口候选。当前缺少可验证的普通 Agentd 授权材料绑定，不能用 fixture、自签 trust、空 JSON 或第二个 writer 填空。

## 记录与隐私

HOST_DEPLOYMENT_OBSERVATIONS.json 包含服务 alias/label、路径角色、类型、状态、二进制/源身份和查询边界。账户 home 路径按主机角色投影；未公开 runtime config 全文、环境值、私钥、token 或 SSH 目标。private_originals 记录私有原始观察归档和采集代码的 SHA256，原始数据保留在本轮独占审计目录，不属于公开文件清单。

controller 本地对 worker 路径的 exists=false 不表示 worker 路径缺失。公开记录将这类结果显式放进 controller_local_path_observation，并附上 x230 的独立目标路径检查。所有检查只确认当时观察到的状态，不证明服务身份授权、有效签名/撤回状态、唯一 writer 排他性或未来存续。
