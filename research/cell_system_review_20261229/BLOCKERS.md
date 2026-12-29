# RSI blocker 台账

本表以固定源码与实际证据为准。关闭一个入口缺口不代表关闭整条 RSI 链；归档的通过数不自动覆盖不同源码。测试／格式化结果由同目录 validation 保存，远端提交以最终交付记录为准。

| ID | 具体缺口 | 本轮处理／现状 | 完成标准 |
|---|---|---|---|
| ENG-01 | main 没有 exact historical credit 查询，已写入但 ACK 丢失后，普通重试受当前过期／撤销检查阻止 | 已修复并实测：精确回移三个生产文件，新增七项独立回归全部通过；两个目标 crate 合计472通过／7跳过 | 原件、predecessor、evidence 和守恒匹配；不写 ledger/witness，不将未确认事实升级为 ACK；新写入仍受当前 authority 拒绝 |
| ENG-02 | main 的 plasticity 和 Run 新工作只检查 Running／App Server／fence，未共享全部 prerequisites | 已修复并实测：精确回移七文件，统一既有完整 readiness；同一固定源码472通过／7跳过 | critical stores、revocation、required ports、admission-open 任一失败时拒绝新工作；查询、取消、协调仍可运行 |
| ENG-03 | `hepta-intuition/fuzz` 缺少显式 Cargo owner | 补入已规范声明的 `intuition.policy`；不增加新 module | registry 识别该包，父 owner、独占根和实际 fuzz targets 一致 |
| INT-01 | 主线缺少 typed/mixed Cell 核心整合 | 核心集成已闭合：25文件接通 sealed kernel、role、Temporal/mixed owner/journal；本轮348通过／0跳过，三个直接消费者全部目标编译通过 | 保留来源、冻结身份和 fix/fmt 差异；真实消费者安装归 INT-02，学习／历史查询覆盖归 LEARN-01，不扩张此项闭合范围 |
| INT-02 | 普通宿主缺完整 provider／独立观测／学习 adapter 接线 | 已定位 objective 原材料、admission 到 native driver、独立 Observer 三处实际交接；见 INTEGRATION_PATH.md。原子 bootstrap 不补齐这些材料 | 普通请求完成 Decision→实际执行→独立 Outcome→Credit→候选→独立评价→采用／保持→下一次消费→跨进程冷恢复 |
| LEARN-01 | 泛型执行不等于所有 Cell 的学习与后继采用已经泛型化 | typed 历史读取子缺口已修复，363项回归及三个消费者编译通过；原 `propose_cell_update` 仍默认 Sparse，MEM/PRED 有各自专门研究入口 | 每种被接纳的 kernel 都有明确参数／状态迁移和 next-snapshot 合同；合法重复、撤销、漂移和重开可验 |
| SCI-01 | 干细胞表征和七族语义能力 | 共享基座、HCSN 与七个数值头已有实现；coordinate probes 不等于通用语义能力 | 独立自然模态任务，统一信息与资源预算，强线性／树／序列模型及成熟 Agent 对照，保留失败与最差子组 |
| SCI-02 | 深层局部信用与全局 NDU 的一致性 | 有资格受限的 eligibility／向量反馈、有限 law 和伴随结果；新增一维周期有限控制的非线性 U/Z、单调 Bellman 证明及固定源 ROG 资格，已只读复核 | 真实日志满足可见信息、支持域、延迟和梯度条件；说明估计偏差，正确路由优于打乱／标量／无学习对照；有限数值 oracle 还须接到真实状态与 owner |
| SCI-03 | 改进器本身的可识别收益 | REG125 特定外层不变；后续 GROW 开发程序确实改变拟合与动作，但预冻结 H 路线仍未改变程序，独立继承与强基线门未过；RESERVE 为揭示后开发 | 同父代、同信息、同完整预算下，在独立未来 episode 上改善后代净效用，并跨代复现；不能从单一旧反例推出全分支不变 |
| NUM-01 | 长时间常数／短步长下 TemporalTrace V1 量化停滞 | **版本化工程修复已闭合**：V2 Q61完整状态、合法整数域和不溢出公式、统一误差证明、361项 Rust 回归及 Colab 独立数值实验；typed/role/mixed 真实重开通过 | 关闭范围是V2数值与持久化合同。V1语义保留；V2需显式采用，仍有微小量化死区和多个固定点，不等于严格收缩、闭环误差或RSI证明 |
| PERF-01 | 原 16 路／4 秒端到端目标 | 保存的 REG96 候选均值约 9.318 秒、八批全部超门；REG130 只是新预注册 | 执行同二进制配对方案，计入空库构造、排队、持久提交、冷读和资源；原门限不变 |
| HIA-01 | 完整 HIA 学习图及部署资格 | 本轮完整 V2 limb Core 已 admission、direct emit、encoding check；独立 lowering_refinement 因 borrowed entry 不受支持而未过，正常 evaluate 返回 E_HIA_CLAIM_REQUIRED；512向量准备、0 native case执行 | 补齐确切 buffer／循环／机器语义的独立验证支持，再走原 claim/evaluate；完整输入／状态／损失／更新／采用路径及恢复仍需各自证据 |
| GOV-01 | `hepta-compiled-use` 没有规范 module owner | 全部40个 module root 无覆盖；未找到产品 caller。严格 registry 仍失败 | 形成有依据的正式归属和产品边界，再更新 Cargo binding／相关派生投影；不能猜一个 owner 来刷绿 |
| GOV-02 | 纯路径规则将原始机器回执误分类为历史开发状态文稿 | 已确认实际 job、消费者、290项冻结清单及下游 pin；诊断已完成，现行 gate 仍失败 | 修复通用分类语义或显式迁移解析，保留原始字节和执行身份；成功／失败回执同类处理，真正历史计划仍拒绝，不放行 research 全树 |
| CLOUD-01 | Kaggle 的当前 CPU 查询失败 | 三账户 `HTTP_ERROR`；已定位 router 丢失 provider 的 `http_status`。`authenticated:false` 是探测错误后的默认值，不能证明凭据失效 | 修复安全诊断字段透传，取得实际 HTTP 错误，再恢复原生 API 查询；本轮没有猜测上游原因或反复试登录 |

## 规范归属问题的精确边界

`hepta-intuition/fuzz` 位于已声明 exclusive root 之内，manifest 和 targets 直接使用父包，因此补齐现有 owner 是有证据的登记修复。

`hepta-compiled-use` 的源码将其定义为 proposal-only 的固定 ABI computer-use transport。它未直接执行浏览器／OS，默认 sandbox 拒绝提交，尚没有确定产品 caller。`browser.servo`、`automation.taskflow` 和 `runtime.codex` 分别承担不同责任，不能只凭文件名决定其唯一规范归属。现有严格检查应保留这一失败。

## 历史证据迁移问题的精确边界

冲突对象为 `research/hcsn_continuation_20261228/editing/results/pocket4_v1/QUALIFICATION_STATUS.json`。直接引用包括 `tools/hcsn/editing_continuation_20261228/verify_collection.py`、研究结果文稿和 `PUBLICATION_MANIFEST.json`。后者固定状态文件、verifier、文稿的路径及摘要；`native_bridge/verify_native_collection.py` 又固定该 manifest 的摘要，并检查290个原始路径。

仅改文件名会破坏原 collector；改 manifest 会破坏下游固定身份。已核对当前原件与旧 pin 实际相符。进一步审计确认 `verify_legacy()` 与 `inventory()` 只用名称正则、不读内容，同结构 `PACKAGING_STATUS.json` 却不命中；原规范同时保护代码消费的实现契约。故这是有依据的分类缺陷，不能假定迁移是唯一方案。若选择迁移，需保留旧 manifest 和原字节，以显式版本映射／旧布局物化恢复解析关系；旧验证结果不得改标为新候选资格。诊断本身尚未关闭 gate。

## 当前研究停止条件

当前没有一项可由“已经运行20小时”推出的 RSI 完成标准。每个上表条目都需要自己的完成证据；本轮没有创建按小时续研任务，没有把一个长任务包装成连续研究，也没有把未执行的实验记成通过。剩余开放项应继续按其具体依赖推进。
