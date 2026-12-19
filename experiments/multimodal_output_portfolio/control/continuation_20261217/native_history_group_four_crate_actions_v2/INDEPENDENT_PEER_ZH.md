# 8bb7 whole 四 crate V2：独立静态复核
结论：本次最小源绑定与工程门增量没有发现剩余静态阻断；可交 ROOT 按正常新工程事件派发。此结论不是编译、测试、运行成功或仓外兼容性保证。
本审阅不执行候选/AST/import/编译/测试/H，不创建 Git ref。旧失败事件、旧候选和原始错误全部保留。
## 1. 固定对象与范围
最终包 58db472b812796d0b289d84c5a78dd783b979afa；source 8bb7cbbd3a7f6febd787b23226546614663a245c。
tree ababcc866f75f6a965f6c2412b4d185b2755acd3；format-base e47f45d15d08381d606d7f10c87109f3b0358979。
helper beba26dc41672bd220a040e0f8a0dc13fd28248d，443 行；workflow 307761ae7ff4776b429587f37868295ef0cba7ea，114 行。
RUN 3dcaa4cc2b1abe2164907006bbed801602178455；协议 edf8425e836732382af98cea0566bab0c71c550b，52 行。
精确差分 6043ea89dbab7b578a5b050b40f18a9313852a2e；资源表 118fa2eaf8ef1a764c54b92e27b46f051fb63559。
全文读 helper/workflow/协议；RUN 解析所有字段与327元组，完整差分逐项审阅。并读取来源表63e8d946bc79adda562a11a50ff2dfaa339954cd及两份正常完整compare。
继承此前 e096 门的生命周期与真实 CLI 依赖审阅，不把本次327身份表当327份产品源码新语义全文，也不冒领作者1206 tree或2040 checks的独立重演。
## 2. 字面与实际 source
14个 helper、5个 workflow 文本替换均按规定出现次数正向重建、反向恢复，全文相同；25个 RUN 有序字段替换亦双向恢复原 JSON 字节。
协议唯一整篇替换的原文 Git b463eba30afe305d2227d8bf19fc1f4899039a60 与新文均核；未用 AST 重建。
15个函数定义字面相同，含 run/cleanup/snapshot/retain_junit；main 的身份、计数与注释变化均在唯一差分内。
独立读正常 compare c9980f5ffeab925925078a55e5806c87512de864：e47f→8bb7 ahead10/behind0，完整268路径、9Rust与1Cargo，逐路径等于RUN。
独立读正常 compare 2c3dd5b099e244059c6dc6dea551cba6d9f22038：e096→8bb7 ahead8，240路径，codex-rs恰 SharedFeature 与 vertical_tests 两文件改变。
327元组相对已审旧RUN保持325，恰两后像更新；本审另从固定8bb7正常fetch两完整文件，逐bytes/SHA256/Git核同，合计变化7520B。
SharedFeature=962147b3d3e517d7ce1fcc8364e313135a03a624；vertical_tests=d5dd7470e3689bf252775fcb36abf93d73ae3e9e。
这些身份与完整compare足以核本增量闭包；工具链、全部传递编译依赖和仓外穷尽match仍不在该结论内。
## 3. 实际 whole 测试与 required
同源 codex-cli 实际构建、两真实binary环境变量、version及终末binary全字身份检查保持。没有以外来可执行文件替代原fixture依赖。
单次whole infer-core、worker-host、Agentd、intelligence命令与fix命令原字不变，无filter/features/retry/ignored变化。
保33旧叶语义，增加SharedFeature三叶、原vertical两失败叶、新ZERO/half精确拒绝叶，共39；新增六叶均在fresh完整源码查到真实定义。
独立history required key改成明确 codex-hepta-agentd::native_terminal_capture_durable_history；retain_junit仍完整classname精确等式与唯一leaf匹配，不引入通配。
该实际classname来自包中已接收历史原件索引；本审未重新解包旧ZIP。此更正与旧test先exit100的原因分开记录。
旧687=685pass/2fail、另7 nextest skip、fix/fmt未启是已接收历史事实，不是本新门结果；新whole总数、运行和JUnit仍null。
原vertical生产完整权重门不改，本次fixture ONE及ZERO/half拒绝回归已另审055dbc5699d574737eae3eb3007b4e7be8d521e9。
## 4. 资源、后处理、失败边界
327针总5090994B；384路径限额保持，余57观察槽；单文件8MiB、单snapshot64MiB、JUnit成功验收8MiB不变。
初始source加六份相同snapshot正文35636958B，尚不含日志/JSON/patch/JUnit/工程原件；没有aggregate ZIP硬界，不可沿用16MiB展开收件器。
finally仍保完整失败XML，可能超过成功验收8MiB；该边界已在协议与RUN明确，并非静默硬限额保证。
90min job/79min gate、4500s共享命令窗、build1800/test1800/fix600/fmt120、short30、cleanup2、final capture90全部沿旧。
短独占/tmp、单构建/测试线程环境、同进程组清理和group_absent不明停止后续命令保持。8GiB空盘只为观测，不构成内存或aggregate CPU保证。
原source fetch128覆盖当前ahead10；engineering fetch64保持；不从静态预算推断全套命令一定按时完成。
Cargo.toml是固定受控输入；允许后处理仍仅四crate src/tests下tracked Rust，任何其它修改/untracked拒绝。
base仍e47f覆盖旧失败时未fmt的七Rust加本次两Rust；whole测试后fix/fmt不追加后测，postprocessed_content_tested=false保持。
最后出版依赖原外层时限，硬终止可能留不完整receipt；不把缺失费用补0或把snapshot原件改写为成功。
## 5. 交付与未发生事项
96项独立文本/JSON/身份检查：05aca1c66bc3cc15218e5e5007ac1fc9c818cfcf。
检查仅覆盖上述scope；全体为真不替代后续正常Linux编译、真实全部JUnit、日志、patch与最终binary原件验收。
ROOT唯一正常新push/attempt1触发者，本审没有运行/派发/取消/重跑旧事件。当前结论可以进入正常工程门，未扩大产品权限或科学任务范围。
