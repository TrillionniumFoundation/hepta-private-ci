# no-site alias-aware 完整 profile：独立静态差分审阅

## 结论

在本次固定完整候选及父3f9500c32c5a3d5fa0a1924280291450c562d122的比较中，未发现确定的新代码错误、准入扩大或费用/阶段接线遗漏。
此结论来自五份完整差分、全部23份候选科学/执行文件字节、14 AST、冻结草案与外部门的静态核对；没有导入候选、生成payload、运行有限case、Torch、ABI、模型或资源任务。
“静态没有确定错误”不表示完整来源观察、官方依赖兼容、ABI或模型已通过。前一真实no-site失败及其null计数、3次RapidFuzz native检查和正常release保持历史。

## 固定身份与机械比较

作者根：ROG /home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-nosite-alias-v1。
作者MANIFEST：5830B / SHA50b75cdadc00f8e136bf68c1ca564d7b4adb3a0a534dff13b2e8e7d1d00f299a，列46payload。本审阅实际读取40个不同文件（含作者manifest），不声称重读全部46payload。
21科学源中17件与父版本逐字相同；变化恰为loaded_closure.py及三协议。build_payload.py逐字相同；bootstrap_template.py只将新owned工作根改为ndu_full_checkpoint_text_nosite_alias_v1。
五份真实重算unified diff逐字等于作者patch，总91增删行。Python唯一科学变化为已完成18fixture的559b801895818c3fbca25ec7da925753e31dad23580d04a9bec14852392eb793，未另编一个相似版本。
SOURCE_FREEZE_DRAFT.json：6069B / SHA63de3f40c7decf482a29156e34769c468366bb71e6c197b7a4f4926def5fa348；21项source等于实际读取字节，30inputs与父freeze及INPUT_BINDINGS逐字段完全相同。
这只是review下的草案，没有冒称正式source/SOURCE_FREEZE已安装或已发布。父输入实际before/after身份记录相同；本审阅核保存记录及绑定，没有新读完整资产或模型权重。
12科学Python+2执行Python均仅AST解析。原14个LoadedClosure方法中11个AST不变；__init__/observe/close仅添加两个别名状态与记录，另新增一个专用方法。

## 两个别名的精确边界

只对sys.modules的torch.ops与torch.classes精确键分支；不放行torch.ops.*、higher_order或任意其他相对filename。
每次要求sys.modules、vars(torch)与vars(owner)三方同实例；owner是实际ModuleType，别名为owner提供的精确类；直接基类、class module/qualname、实例name与sentinel全部限定。
torch入口与owner的绝对文件仍经原_loaded，再核known归属torch和三个固定官方SHA。source路径来自实际owner，未将sentinel拼入cwd，没有创建占位文件、改__file__或替换sys.modules。
重复观察要求同实例及相同来源记录；只说明各观察点一致，不构成对抗任意进程内内存篡改的证明。未知普通文件、第三方分发、device、maps、诊断容量和close原字节保持。

## 启动、阶段和费用保留

完整worker仍CPython3.13.18，-I/-S/-B/-X新空cache；有限unit的Python3.14.4不替换现场解释器。bootstrap、launcher和pip沿原site-enabled边界，不因科学worker禁site就宣称父进程未执行site。
原worker、launch、dependency_preflight、official_wheels、torch_overlay、native_abi、text_loop及checkpoint_http字节不变。source封闭目录、publication内容/blob与实际ref、官方完整wheel/RECORD、setuptools所有要求和已加载路径仍逐阶段核。
同一provider起点的120/180/360/480/1200/2880/3400/3470/3490/3540/3580/3600秒门保留；无重置时钟、重试、额外forward、候选分支或第二份checkpoint。
同一T4/research-3600s-128m、128MiB单新文件、8MiB单记录/流、loaded diagnostics总32MiB、原CPU/GPU采样与峰值门保留，不冒称新增OS内存硬限。
完整四shard逐张量暂存安装后、所有原SHA完成且frozen eval通过才READY；READY前神经执行guard、四请求32/8/8/32步与最多80backbone forwards不改。
来源检查、RapidFuzz三native调用、ABI的8216 Linear MAC及真实时间仍由原账本保存；两别名核验也消耗同一wall预算，不被排除在setup之外。
Owner/WNOWAIT/实际wait/ECHILD、日志锁存、SIGTERM、完整归档、失败首末身份和正常释放外层责任不改。新工作根不会覆写前一失败目录。

## 固定冻结与尚未完成的派发门

21source+正式freeze+30input+发布receipt仍为53角色；8公开固定URL、45capsule、2MiB展开/256KiB代码预算由原builder/bootstrap继续要求。
bootstrap源码唯一字符串改变只影响新工作根；其source/inputs/publication相对路径、argv、同PID exec、deadline和三artifact名称均保留。
本候选execution只含bootstrap与builder，没有复制stage_bytes；若使用原stage helper，须绑定父2dbd5b9de00cb037c5f07850fa44cd8a724bad985dcb56c3d201213cd5e78caf，或明确采用等价的逐字普通文件复制。它是后续具体准备要求，不是已有stage成功。
原builder/launch不读取18fixture结果。协议已明确该结果由派发者在组装前核对并保存，不伪称旧launcher新增了机械结果门。
保存unit SUMMARY4236ec42…与本候选guard字节一致，7输入首末相同、解释器最终相同，3接受/15拒绝；PRELAUNCH草案记录同一H作业/双EOF及有限范围。本审阅只读这些原件，不重跑。
正式freeze安装、22项Git内容/blob读回与真实ref、唯一新请求/key、payload反构及现场资源身份仍需在实际执行前完成；草案相应字段为null/false，未伪造未来成功。
