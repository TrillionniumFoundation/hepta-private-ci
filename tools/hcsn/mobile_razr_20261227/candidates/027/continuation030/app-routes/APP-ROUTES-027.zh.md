# 027 的商品、机票与本地后端路径

本次核对使用与已安装 027 对应的实际 Java JAR（8,339,946 字节，SHA256 `13bc27f0b2a7c7ea55ef6a6989515477974ddf2b4bdd280af1bbdf25697ed178`）。实际类文件的解析器在主机 JVM 上运行，另读取实际字节码的入口守卫。没有调用 ADB、操作手机、运行模型前向或改变已安装 027。

## 直接结论

1. **edit1 GPU 有真实的有限携程查询入口。** 下述完整单成人指令同时通过 HcsnIntent 与独立 `GeneralAppSearchProposal.Spec`。实际 supports 方法还核对所选包、工作资料 10、携程版本和 APK。手机操作、航班结果与价格仍须实际执行并独立读回。
2. **edit1 GPU 有京东短查询入口，终端仍固定为部分完成。** 京东查询原词输入、读回、提交和新 AX 读取已有链路；`GeneralAppHcsnJdResult` 明确不把散落文字当作商品卡与价格事实。短查询可用于获取合格的当前设备结果页样本，不能记成商品/价格业务成功。
3. **京东“三件商品及显示价”指令仅能被 HcsnIntent 识别，现有下游商品契约不接受。** `GeneralAppProductSearchTool` 和 `ProductRequest` 当前绑定小米商城；它们不接受京东包。与之相反，小米商城完整只读搜索句能通过独立商品契约，却被 027 的 HcsnIntent 判成 UNKNOWN。这是接线不一致，不能用名称相似的 PRODUCT 分支宣称兼容。
4. **两个 NPU 配置目前均只接入原始 Notes 请求；316 GPU 也只接入 Notes。** edit1 NPU 在 `requireNpuNotes` 中要求同一 `GeneralAppHcsnNoteProposal.Request`、同一 CurrentTask、adapter 和 runtime。316 通过独立 Notes 状态所有者绑定。不能把已保存 NPU 配置当成机票/购物 NPU 已具备。
5. **已提供独立小米接线候选 r2，未部署。** 它只增加一条与原有小米只读商品契约相交的完整字面语法，保持现有权重、输入授权、安装身份、HIA、NPU 与结果核验不变。手机业务验证尚未执行。

## 配置与能力边界

| Profile | compute | 当前路径 |
| --- | --- | --- |
| `hepta-hcsn-razr-edit1-gles` | `gpu` | 32 特征、64 状态、28 输出；有限 Notes、携程查询、京东短查询 |
| `hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business` | `npu` | edit1 原始 Notes 请求；商品/机票原始请求未绑定 |
| `hepta-leased-stem-gles31-f64-state316-notally` | `gpu` | NotallyX 316 连续状态验证 |
| `hepta-leased-stem-htp-fp32-f64-state316-notally` | `npu` | NotallyX 316 连续状态验证 |

四种配置均要求 `context_tokens=0`、`threads=1`。实际 027 拒绝将 edit1 GLES profile 配成 `npu`，也拒绝旧 Qwen profile。`ModelProfile` 中保留的旧常量不等于运行准入。

## 可供 Root 后续选择的实际设备验收参数

所有设置、启动和业务动作均须通过当前已绑定控制器的新 owned virtual-display session。切换 profile 必须用该虚拟屏上的正式设置入口；不能沿用 316 Notes 的模型状态、任务身份或期限。这里给出的是静态/主机路径验收参数，手机运行结果尚待 Root 记录。

### 携程查询

- profile：`hepta-hcsn-razr-edit1-gles`；compute：`gpu`。
- selected package：`ctrip.android.view`；user：`10`；selection mode：`general`。
- 安装守卫：versionCode `1779`；base APK SHA256 `666ce1e8234682c89247d5109c5cfa36451c6e67238ee38a545c2d84c88360fa`。
- 完整指令：

> 在携程查询2027年1月15日北京到上海的单程机票，1位成人，经济舱，读取真实航班和价格。只查询，不预订、不提交订单、不支付。

该句已在实际 027 JAR 上得到 `FLIGHT`、`search_flights`、独立 flight Spec supported。日期是本次主机验收的固定未来日期；实际执行前应保持用户原文及可见日期核对。该事实不表示手机已查询。2 位成人的对应句会在独立 flight Spec 被拒绝。真实表单还须为单程、1 成人、0 儿童、0 婴儿和经济舱，并逐字读回出发地、目的地和日期。

现有有限路由含携程首页/已识别的广告关闭、航班入口、城市选择与输入、日期子工具、查询和独立结果核验。当前页面没有实现的语义、认证要求、未确认的当前控件、结果路线/日期不一致会停下，不调用退役 LLM 补走。最终应以 `flight_query_tool_workflow.independent_result_verified` 和最后一次新鲜结果核验为准，同时保留实际 HCSN 数值与动作回执。

### 京东短查询样本

- profile：`hepta-hcsn-razr-edit1-gles`；compute：`gpu`。
- selected package：`com.jingdong.app.mall`；user：`10`；selection mode：`general`。
- 安装守卫：versionCode `103168`；base APK SHA256 `1fbdbbe1de6201856913ed40eacaa032075638a0a52f7f9d586cba23b41a8a6d`；唯一 signer SHA256 `a5fdbfa8a769a9f2041c7f6706a52b8d981c0f12a6f10e989a9f583a43ed217d`。
- 完整指令：

> 在京东搜索“保温杯”，只查看搜索结果。

实际 027 得到 `PRODUCT`、`scope=query_results_only`，独立 JD literal parser 也接受。它使用专用 JD Request，不依赖 Xiaomi `search_products` Spec。须获取提交后完整新鲜图与截图，为同卡商品名称/显示价分组、历史/推荐/广告/加载排除建立设备正反例。即使输入、提交和新读取全部完成，当前终端仍是 partial，`business_success_claimed=false`。

以下完整句在 actual027 HcsnIntent 中为 PRODUCT，但独立 JD 短查询和商品 Spec 均不接受，不能作为当前可完成业务发起：

> 在京东搜索“保温杯”，读取前三件商品名称和显示价格。只查询，不购买、不下单、不支付。

### 已预填的 NotallyX 验收指令

> 在NotallyX新建并保存一条备忘录，标题“Hepta 027 NPU 验收”，正文“NPU027A1：手机本地 HCSN 后台备忘录验证。”。保存后重新打开，核对标题和正文。

这条完全相同的字符串已在 actual027 JAR 上执行 HcsnIntent.parse，得到 NOTE、包 `com.philkes.notallyx`、标题 `Hepta 027 NPU 验收`、正文 `NPU027A1：手机本地 HCSN 后台备忘录验证。`，无拒绝原因。本语法检查确认原文保真。随后同一次 B1 实际手机任务的 230 条记录已由独立修订后的主机完整消费者核验，得到 goal_verified、tool_workflow_complete 和 cleanup_known 均为 true；包含 195 条原生回执、保存并重新打开的读回。两处主机身份读取错误和严格加载资格见 `../host-reader-fix/HOST-IDENTITY-FIX.zh.md`。正式当前会话读取与释放仍以主控保存的实际结果为准。

## 独立小米接线候选 r2

候选只修改 `HcsnIntent.java`。新增完整句为：

> 在小米商城搜索“小米手环”，列出当前搜索结果中的商品名称和显示价格。只查询，不购买、不提交订单、不支付。

候选返回原文中的 query、包 `com.xiaomi.shop` 和 `query_displayed_products_only`。它不把京东换成小米，不删除尾部要求，不添加商品详情/购物车/下单/支付范围。查询长度同时受 32 个 UTF-16 code unit、禁止控制/格式字符和首尾空白约束，与下游现有 literal contract 对齐。独立 `ProductRequest` 和 `GeneralAppSearchProposal.Spec` 继续负责交叉核对整个原始指令。

主机验证实际调用 027 的其余类文件，只有候选 HcsnIntent 位于优先类路径。结果为：

- 原有 15 项矩阵只改变预期的 `xiaomi_product` 行，其余 14 项完全相同。
- 18 项边界样本全部符合预期：6 项接受，12 项拒绝；接受样本也同时通过原有 ProductRequest 和 search_products Spec。
- 覆盖 32 UTF-16 上限、16 个补充字符、17/32 个补充字符拒绝、ASCII 加补充字符混合上限、tab/newline/格式字符、首尾空白、包名替换、附加购买和缺失限制。
- public ABI 相同，`HcsnIntent$Kind.class` 与 actual027 字节完全相同。
- 已安装 027、权重与 NPU Notes 绑定均未改变。

最终候选源码为 6,061 字节，SHA256 `85065c5ccd0d615bb85e51fab687e76f6e508827738ad7a3c9ba8a0a94718771`。主机资格结果为 22,151 字节，SHA256 `19f8204cc44a6058bfd3030c370b2fb293f4f52027bdbeb468aba0de90af95e6`。若进入后续版本，仍需在工作资料安装身份 versionCode `20261010` / base APK `95883c057eb15bc6e50a82f2e22da13b77980871624f60a2fb9e50cfdf4a8373` 下实际验证；不将旧 profile 的手机截图或回执移植到候选。

## 证据和剩余工作

`actual-a1/PARSER-MATRIX.json` 保存 actual027 的 15 项输出；`actual-a1/ROUTE-EXCERPTS.json` 保存实际字节码 supports、NPU 请求绑定和京东 partial 分支的完整方法/上下文，并绑定原始 javap 全文件哈希。11 个历史同名源码重编译生成 49 类，其中 39 类字节相同，10 类不同；**没有宣称整组历史源码与当前 JAR 相同**。实际 parser 矩阵从原 JAR 运行，关键入口判断从原 JAR 的 javap 核对，避免借历史源码替代当前行为。

已通过本次实际 NPU Notes 记录的完整主机核验。还需闭合：正式当前会话读取与释放；京东当前结果卡独立语义；候选小米实际业务；携程完整设备查询与重读；NPU 的商品/机票原始 Request 所有权与取消回收集成；全应用泛化与真实 foundation 能力；下单任务的实际授权参数与完整订单事实验证。增加有限字面语法只修接线缺口，不能替代基础模型训练或实际设备验收。

本子任务仅清理经逐组重组校验、与保留完整源码 SHA256 一致的旧传输分块 587,023 字节，以及自行生成的 Python 缓存 14,677 字节。没有删除原源码、实际回执或手机文件。
