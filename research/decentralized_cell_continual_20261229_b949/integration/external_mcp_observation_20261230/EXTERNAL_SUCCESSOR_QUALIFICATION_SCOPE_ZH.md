# 固定外部/Native后继31项资格范围

生产源固定为1c8fd07d2ebb044cb909b44277afbf24723068c4，tree46af7dacc3263299623b727ed9628d871983ccc6。它包括d801模型专用测试合同、faa504真实错误owner控制、9d8e规范digest wire及已独审的slow解析。资格子提交必须是此源唯一直接child，只新增同一份已审的5个CI文件；默认完整七阶段workflow/driver、生产和Rust测试、执行器、nextest/profile、格式化工具、justfile及两locks不改。请求JSON只供审查，不作为执行脚本或授权来源。

## 唯一计划

| 阶段 | 固定入口 | 预期实际测试 |
| --- | --- | ---: |
| 01 | just test --locked -p codex-hepta-neuron --lib trajectory_external_mcp::tests:: --test-threads=1 | 4 |
| 02 | cargo build --locked -p codex-cli --bin codex | 0，编译不计测试 |
| 03 | just test --locked -p codex-hepta-agentd --test external_mcp_cell --test-threads=1 | 4 |
| 04 | just test --locked -p codex-hepta-agentd --test native_q24_encoder --test-threads=1 | 18 |
| 05 | just test --locked -p codex-hepta-agentd --test external_mcp_cell_adoption --test-threads=1 | 4 |
| 06 | just test --locked -p codex-hepta-agentd --test native_public_mcp_projection --test-threads=1 | 1 |

四个Agentd目标使用同次同源码CLI；构建身份和每次使用前后完整身份一致才准入。全部31个完整函数名固定在driver和请求中。不会仅靠exit0、构建或等数量的别名计通过；失败、重试、缺失、重复、外binary、非local profile、篡改原日志都不能准入。采用原65518 named_cases的完整函数原样语义，接受严格匹配的第一尝试SLOW进度及官方Summary slow注记，不把它误判重试。复制前后AST单独核对；既有350422原日志后验不被重写，也不替代本源码的实际运行。

原110分钟共同预算与120分钟job上限不变，nextest原60秒规则不变。独立目标失败后保留后续阶段诊断；CLI构建失败、被替换或共同预算耗尽时不得伪装执行。31项仍是限定组件资格，不是默认完整七阶段或全系统质量结论。

## 后处理

仅全部命名测试和同源CLI都准入后，按序执行：

```sh
just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-app-server-client
just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c
```

固定justfile的fix配方本来就包含cargo clippy --fix --tests --allow-dirty，未改变配方。最后只记录完整patch、逐文件身份和locks，没有fix/fmt后的额外测试，也不会自动commit/push运行目录修改。后处理仅绑定本次确切CI-only源；将来应用patch必须再核对应原blob，不能覆盖后续源。

## 编排控制与原档案

14个Python控制只验证编排、原日志格式门、来源上下文、精确delta、零测试/错误计数、CLI前后替换、独立阶段失败、共同预算及fix/fmt顺序。mock subprocess结果不是Rust或模型证据。相较403原12控制，新增验证两个新目标失败不能被其他成功掩盖，以及移植后的first-attempt slow接受/错误进度拒绝。原日志驱动的slow独立验证已另封在350422；这里的格式fixture均明确是合成unit输入。

42ca/3a客户端4项已有实际记录，本批不重复该target；旧3a的原workflow failure及无后处理仍保留。原1526946五失败和403编译失败/0Rustcase也不改写。Native仍是模型专用；普通成功MCP经独立外部effect owner，fixture治理范围为Shadow。这里既不授予部署/奖励权限，也不把teacher文字、工具成功或训练行计成真实任务质量增益。

初始状态为固定源码计划，不是执行回执。草案分支不匹配activation分支；须先将唯一activation分支建立在生产父对象，然后用非强制CAS快进到同一已审CI-only child，保留真实run/job。重复请求、额外资格对象或旧3a后处理作业均不属于本计划。
