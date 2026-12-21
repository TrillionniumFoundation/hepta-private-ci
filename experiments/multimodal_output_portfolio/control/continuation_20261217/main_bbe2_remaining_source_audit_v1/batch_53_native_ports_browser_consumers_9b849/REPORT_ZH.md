# B53 全文静态审计：Browser owner、Q24 Circuit端口与CI消费者

## 结果

固定提交 `9b849ab60cb26677831b3fcac409317093e9585e`，固定tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。按B52已冻结菜单Git6db8d869a2de4440b62e42630162b1cd5b7ed401，50个未读路径共409815字节/12283行全部逐段完整阅读。原96段菜单中r030被工具明确截断，零信用保留；新r097同一完整区间替代。共97次显示、96段完整、1段拒绝，无缺段、重复信用或未确认显示。

本批确认三处可定位的普通功能缺口：
1. **F53-01 实际CLI装配形态不匹配**：service把真实BrowserProfileHost class当plain JSON对象验证，构造即拒绝；原测试只使用plain fakeHost。
2. **F53-02 stop后的cleanup责任不一致**：driver在stop Err路径也丢client/child并清profile，而host只有stopped=true才移除profile；缺可观察的同身份恢复状态。
3. **F53-03 client在途操作登记过晚**：UI/native shell直到异步端口返回后才记录operation，缺本地in-flight/应答未决责任；只确认client层缺口，不推导backend重复效果。

全部为静态源码结论，未复现故障或攻击，没有执行项目/测试/H/科学，没有创建生产postimage或移动ref。最小设计与正常回归边界见 FUNCTIONAL_FOLLOWUPS_ZH.md。

## 核心消费链结论

**Host确实承接browser未决责任。** runtime-host.js293–379在FinalUse fence内先持久化dispatch意图；dispatch错误或timeout留下indeterminate。已有operation返回prior receipt、不重发；close534–551拒绝journal或内存仍有unknown。worker-driver.js449–494只等待本地pipe写边界，明确返回terminalObserved=false；终态需要独立reconcile。B52局部worker回调观察缺口不能外推为整个host无owner，更不能把无法观察的原动作写成成功。

**实际数值端口存在，profile边界明确。** NativeInferencePort187行完整读，接收Q24 features，冻结binary/profile/action schema，每次prepare/resume后核exact recovery、selected edge/child head，再作strict-unique-maximum动作选择。PORT_FREEZE明确fresh_encoder_forwards=0、production_authority_claimed=false。它是有限qualification数值消费者，不是当前Python四输出Q32递归NDU和827123参数模型的等价运行时。

**已有population冷恢复回归源码。** test_hepta_cell_population.py通过编译binary的install/open/evaluate/session跨进程绑定7-head完整版本，旧request与新request不会混用成员；fixture是1维手工Q24权重。未传BINARY时skip，本批没有执行；不能把文件存在当真实训练/冷加载通过。

**UI/native proposal仍无效果权限。** agentd_bridge是同步structural modulePort projection；native.js缺可信backend terminal receipt verifier时主动拒绝terminal claim。shell-runtime委托platform/updater，不读取当前模型权重。具体接通步骤与层间数值差异见 GOAL_INTEGRATION_ZH.md，继承研究事实的Git针见 CROSS_CONTEXT_PINMAP.json。

## 全文范围

| 范围 | 文件数 | 本批意义 |
|---|---:|---|
| apps/hepta-browser/src | 13 | action/frame/journal/runtime/driver/真实CLI装配与责任 |
| apps/hepta-browser/test | 10 | 原普通frame/fence/持久化/unknown/stop fixture及缺口 |
| qualification/cell_circuit_route | 2 | 实际Q24 numerical port与adapter合同测试 |
| apps/hepta-control-ui/src与test | 6 | typed projection/同步port与异步client/回归 |
| apps/hepta-native/src与test | 4 | OS proposal/permission/update/terminal边界 |
| qa/hepta-p0-p7-readiness | 1 | CI pass与科学/生产资格的明确分离 |
| scripts | 14 | CI source/candidate/history/scope、完整原门消费与population fixture |
| 合计 | 50 | 全部源本身读取，非仅文件清单或摘要 |

原始category待核的2qualification+1qa路径只新增path信用，不猜原分类。语义role单列：22 implementation、27 test/support、1 qualification；原分类可分配22 implementation+25 test，3条pending。 inherited49条pending原字保留，总52。

## 覆盖与身份

作者固定候选2593→2643；12636全仓路径尚余9993。B36 ROOT正式固定1793/DD25snapshot1795保持；B37–B53都未预填ROOT接受。本批通过原9b849→DD25四leaf差异证明显式构建DD25候选2643，旧变更prompt blob排除、原已接受DD25替换保留；当前main7e606未迁移。

所有2593前置行逐字继承，新增50各仅一次完整EOF信用；不同路径即使相同blob也保持path身份，无读取摘要替代。原Hepta类别分配仍保留172剩余unique和15未分配debit，不因本批无Hepta Rust源码就宣称Hepta全仓完成。QA原classifier缺失不影响真实path/source覆盖，但exact per-class remaining仍false。

## 普通CI合同校验边界

hepta_ci_exec保持source-head或重新计算base-merge tree准入，运行期间区分EOF和进程退出；被杀、超时、输出封顶及source drift失败保留。source身份Git预检本身不在execute_logged内层deadline里，外层owner预算仍需单独保证。test counts来自命令输出诊断，不认证任意输出，也不把compile-only/skip/zero tests当实际pass。

candidate计划相同tree只在最终fan-in仍要求source-head success时复用执行；scope沿真实Cargo OWNERS、old/new include与reverse/dev依赖扩大，未知共享输入保留full fallback。相关测试有stand-in工具/打印summary fixture，本文明确不记成真实Rust门。既有代码中的__future__仅只读，不新增。

## 交付、验证与后续

源全文/身份/逐段证据、语义notes、finding/未决观察、候选并集和显式DD25迁移作为独立不可变Git blobs保全；local_exact=false，未声称本地落盘。有限JS metadata verifier只把源当UTF-8数据，核原固定tree、50源和完整段、截断替代、前置精确并集与class/正式边界；实际metadata结果另见 METADATA_RESULT.actual.json，不是项目测试或ROOT独立接收。

已有失败/UNKNOWN不覆盖。ROOT后续消息称R10已推5ed606290565c142690d68aa89ddbf152820235d、V4原生构建仍running；这些仅标为ROOT观察，本批未重新查询或宣称测试通过。R2三候选被原filter拒绝的科学负结论不变。

下一固定未读菜单50路径/508520B已保全，无新阅读信用；按ROOT优先级先准备F52两个reference最小修复与普通回归，再推进B54。全仓审计尚未完成，模型产品接通及最优性也未由本批闭合。
