# finite_interval_v1 单次首跑包装器独立静态审阅

## 1. 对象、方法与结论

本记录只涉及源码阅读、身份核对和执行合同分析。
没有导入、执行或拟合新科学模块，没有运行七组 fixture，没有申请云资源，没有移动 Git ref。

| 文件 | 行数 | 字节数 | SHA256 |
|---|---:|---:|---|
| finite_once_observer.py | 255 | 11349 | 131e807dcf8b87e2e5f9459be4b92061763a4a97bb913ef0e657884ba4cd137d |
| run_finite_interval_once.template.py | 243 | 13815 | 0be9a7f404f4f1370784ea4467d5df27592be5592a071afae3d1f117ab2fd6a9 |

初读 observer 为252行，SHA256 cfec4078b9aea97f8276d7c9a0239a4614c50c9e697b3315c03e66cba9dfb6ae。
初读发现一处失败路径计数缺陷；作者已修改，审阅人已读回上述255行版本。
模板逐字未变。科学 SOURCE_FREEZE 为35d66e05eb55a7e1d226bda11d16b0b9d46617b9cb8a16f9c169a719d9a31433；
17文件源ZIP为c572ecf1f0102802ea35a0471df470f885223f64c0914d880b09c9b3ed3a0e80。

结论：在以上精确字节上，未发现尚需修改的正常执行路径或数学接线阻塞。
这是静态结论，不表示七组测试已经通过，不证明预算足以完成本次运行。

## 2. 已发现并关闭的缺陷

旧 observer 在捕获原异常后尝试保存 after 证据。
若证据保存失败，包装器仍 bare raise 原异常，但 delivered_raises 不增加、call.delivered 为false。
这把真实异常递送与证据成功混在了一起。

最终版本在原异常完成时先增加 original_raises。
after成功才设置 evidence_complete=true；after失败则poison。
最终 bare raise 前无条件设置 delivered=true并增加delivered_raises。
返回值分支after失败不会递送原返回值，而是抛EvidenceFailure；original_returns已先保留。
exception()的args/vars保留原对象，只交给capture encoder编码一次。

修复成立。证据失败依然使资格失败，没有被计数修复掩盖。

## 3. 首次执行与固定源码加载

外层在真实工作目录以xb建立固定STARTED claim，再独占创建工作目录。
同一路径claim或目录已存在即拒绝再次运行。provider还有原request/job的单次派发合同。
load_observer在claim之前只加载审计定义，不执行科学函数。

科学内容在claim后从嵌入ZIP解码，核对ZIP摘要、17成员数量、唯一裸文件名和逐文件摘要。
SOURCE_FREEZE本身有独立固定摘要；内容必须恰好等于声明成员加freeze。
所有科学模块使用私有模块名，按依赖顺序加载。
每个模块执行定义后立即wrap边界函数，再允许后续模块导入。
因此from-import得到已包装对象，内部按全局名调用也经过包装。
旧目录、环境中同名未冻结模块不用于科学加载。

仅允许声明的标准库依赖；解释器/标准库/操作系统仍是执行环境边界，
不能声称本次把它们全部逐字验证。

## 4. 十二个观察边界

| 模块 | 函数 |
|---|---|
| finite_plan | build_plan |
| finite_exponential | exp_negative_bounds |
| finite_merit | merit_bounds |
| finite_storage | write_field_bytes、read_field_bytes |
| finite_statistics | enclose_parent |
| finite_producer | propose_candidate |
| finite_reader | _fresh_statistics、_oscillation、verify_stop、verify_candidate |
| finite_training | train_once |

九个为public API，其余为共享merit和两个reader内部边界。
不逐个观察每条Python指令、每个Fraction运算或Budget方法调用。
Budget自身累计状态另行保留，不能据此声称“逐原生指令账本”。

before保存完整args/kwargs；after保存变化后的参数和原返回值或原异常。
Fraction/int使用精确hex；bytes使用完整base64；dataclass保存类型和全部字段。
Budget保存稳定对象ID和全部实例属性；异常保存type/module/args/vars/traceback。
原invocation/return/raise计数先于后续证据编码。
嵌套wall/CPU和累计Budget快照不可相加作总成本。

## 5. 真实文件读回与固定测试

train_once自己创建新训练目录，写入并fsync原字节，从真实文件读回，
比较原值后再调用strict reader。外层不重复writer/reader/科学验收。
training/原文件进入归档，io_log保留真实写入和读回字节。
原bytes API的disk_readback_performed=false不会被改写。

七组测试由一个TestSuite依冻结顺序执行一次。
完整停止、实用cap、零权重、拒绝和逆标签参数未改变。
本审阅不预报实际更新次数、API调用总数、成功率或运行时间。

最大bytes负例1,048,577B会完整进入before和after。
单capture8MiB足以表示该负例及其正常拒绝信息。
总capture24MiB、metadata4MiB、calls10000、events80000为独立审计上限；
实际超限须如实失败，不能截断负例或修改科学fixture取得通过。

## 6. checkpoint与失败保留

每组结束持久化CALL_LEDGER与CHECKPOINT。
expected refusal、assertion错误和原异常均保留；证据失败poison并停止后续测试。
资格同时要求七组完成且通过、17源文件读回未变、无证据失败。
原结果与部分文件即使不合格也应保留。

硬中断后，最后持久checkpoint以后的suffix仍unknown，不能重启同请求补跑。
claim之前或最终归档阶段不可恢复错误，可能只有provider原stdout/stderr或现存work证据。
本程序不是断点恢复器，不保证任意I/O故障都能生成完整ZIP。

已装router对失败任务缺失声明artifact的处理仍可能继续释放runtime。
因此ZIP缺失时先inspect/read确认并保全原job证据，不自动collect清理唯一work。
根代理已明确接受该运行流程限制。

## 7. profile相容性

本轮已装public-ml-600s-work1g-art32m-v1合同：

- 最终源文本最多262144 UTF-8字节；必须测替换placeholder后的源，不只测模板。
- wall最多600秒；包装器自身不新增科学子进程。
- work1g是RLIMIT_FSIZE单个文件1GiB，不是内存或目录总量。
- 声明artifact每件32MiB；stdout/stderr各8MiB，轮询和终态复查。
- 公共profile不接受private input manifest/protocol；源ZIP可嵌入单一代码源。
- 包装器归档输入30MiB、压缩ZIP32MiB检查与该合同相容。

作者报告最终替换源85862B；本审阅对象仍为上表固定模板，最终wrapper须另由冻结清单绑定。
限制相容不保证600秒内完成；超时或拒绝必须保留真实状态。

## 8. 覆盖边界

全文静读两个包装器，复核相关冻结科学接口与测试。
runtime完整阅读profile定义及public runner相关函数；
大型adapter/router仅阅读提交、执行、下载、收集和限制的具体函数块，
没有将路径枚举或哈希核对说成整个runtime全文审计。

下一步由根代理冻结最终wrapper并安排唯一首次运行。
本记录不授予科学质量、PoN原生资格、经济credit或高维复杂度优势。
