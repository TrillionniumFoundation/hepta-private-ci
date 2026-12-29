# ACT2 返回前缀维护合同

## 已知问题和不变的原件

原始源码是 main 固定提交 e0631b0eb29d2a8204b97813246a7e563b748226 的
research/wsp_continuation_20261225_3b67/act2_b_cache/source/q1/CAPTURE.py，
Git blob 503b39e6023bf028ec816755e6483327f2262e05。原 COMMON.py 的 blob 为
e60696973f98c1fa3ae90bc8319ee275f8b544ac。本目录保存原 CAPTURE 全文及精确差分；
新 CAPTURE.py 是独立维护副本，不覆盖该提交或任何成功数据。

原程序在 actual linear/head 返回后先检查 shape、有限性、调用顺序和语义字节，
随后把结果放入内存 buffers。整72行结束后才保存四份边界数组与 trace。
因此，已成功的72行、216次 linear 返回及后续资格证据有效，但不能据此主张
发生验证异常时已经返回的各数组均有可恢复原字。本维护只处理这个确定窗口。

## 新返回路径

每个 base hook、A、B 和 head 返回立即进入 keep_return。原实际返回计数先增加；
ReturnPrefix 先写 actual_return_observed 事件，随后分别保存：

1. 调用类型、原行 index、对应可见 feature 字节身份、完整参数身份、冻结协议与
   捕获源身份，以及返回的 dtype/device/shape/原 strides/宿主 byteorder；
2. 返回张量的连续逻辑元素字节，使用原 detach→contiguous→uint8 view→numpy
   的实际序列化方式；CPU F32 的数值字可以按 dtype/shape/byteorder 重建；
3. 完整保存收据，绑定元数据和返回文件的长度/SHA256，要求 fsync 后逐字读回。

只有第3项完成之后，才执行原 dtype/CPU、shape、finite、顺序与语义断言。
A/B/base 的局部验证成功后保存 accepted 标记；head 要在最终原字相等后才标记。
某个 head 后验失败不抹去先前 base/A/B 的已经返回字节或局部通过状态。

返回字节保留的是逻辑连续元素，不声称重建原 storage 的空洞或地址别名。
NaN 不转成 JSON 浮点：原位模式留在二进制文件，描述信息只用有限的元数据。
原科学算子、参数、输入、输出比较、72行循环和缓存计算规则没有更换。
无新增 tensor 数值计算；日志及转换/文件 I/O 是新增实际开销，不能算作免费。

## 异常与费用语义

ReturnPrefix 不是物理执行证明；它在受审的实际返回位置接收结果。原 head_intents、
head_returns、A/B intents/returns、base_hook_returns 仍由 CAPTURE 记录。
base hook 的 return 计数移动到 shape/order 检查之前，确保已发生返回不会因断言
失败漏计。返回不是完成验证，complete_return_records 不是 accepted_returns。

如果操作在返回之前抛异常，就没有该操作的返回值可保存；原 intent 与 return
的差异仍保留。若 description/capture/写盘失败，尽力保存 retention_failed，
不能声称该返回有完整原字。partial 文件不会删除、补零或改成成功。
已完成前缀保留，当前未完成记录有明确状态。硬杀、断电、磁盘失效可能连错误
记录也无法写入，资格不证明这些条件下的完整保存。无“失败不付费”推论。

max_return_bytes=65536 在 capture 完成后约束入档大小，不是转换峰值内存保证。
当前实际返回仅 base8/A4/B8/head8字节；异常 dtype/shape 可改变长度。
描述在字节转换之前保存。非 CPU 或不可 materialize 的对象可能无法导出原值；
此时只保留已有描述/错误/原前缀，不伪称已保存完整返回。

新增的返回文件、事件、SUMMARY和最终 RESULT 均 create-only，以循环处理短写、fsync、读回为完成条件。原缓存聚合文件的 COMMON.write 保持原接口，本资格不声称补强它的全部存储语义。返回后校验失败
不修改已经保存的文件。最终 SUMMARY 与 RESULT 写失败均保持程序非成功状态；
外层权威退出码、完整 archive 和清单仍是首资格验收要求。旧公共成功原件不改。

## 独立维护版本与原生运行边界

新输出根为 capture_retention_q1，新结果 schema 为
hepta.actual-act2-B-cache-capture.retention.v1。它不冒充原 capture_q1/v1。
原 COMMON.py 完全继承，原输入/环境/协议准入不放宽。
本目录 PROTOCOL.json 只允许下面的纯返回资格，不是72行模型运行协议；
直接把它传给 CAPTURE.py 会被原 COMMON.protocol 的 schema 检查拒绝。
未来若实际调用模型，必须另行固定真实原输入、该维护源码清单、资源和 consumer
绑定，并单独授权。当前不准备或运行这种模型捕获，不改原 BIND_CAPTURE。

## 固定首资格

只从新 CAPTURE.py 的 AST 提取 raw_words、words、keep_return、delegated_linear、
base_hook，以及循环中 head_returns 之后、buffers 之前的原始 return block。
执行这些确切函数/块时，Torch、Tensor、linear 全部是显式纯虚拟对象；
不执行原模块的 imports、main、capture 环境加载或任何实际模型方法。

16个固定场景覆盖正常链、base/A/B/head shape、A/B/head nonfinite、head顺序、
head原字不符、A在返回前抛错、A转换失败、真实短写循环、A写入两字节后失败、
head错误dtype，以及不可读取的非CPU模拟返回。精确列表和计数在 PROTOCOL。

每个 case 在断言前保存虚拟返回的完整原始 hex、形状、counter、错误、全部文件
身份。aggregate 在最终断言前保存。固定预期为56次虚拟 operator intent、
46个返回观察、43个完整返回记录、33个 accepted；它们不是实际模型调用数量。
实际 Torch/NumPy import、模型、native、HIA、旧72行重放的数量必须全部为0。

三个存储异常属于预设纯夹具，不是重跑旧失败或新数学资格。测试验证这个
有限布局的返回保全顺序，不能推广为任意第三方 Tensor 的可序列化性、性能收益、
生产故障隔离或 NDU 方法改进。

## 执行与失败保全

实际执行器在完整 Git 冻结之后才可启动唯一首次资格。固定 CPython3.14.4 的
可执行字节与源清单先核验，-I -S，不载入 numerical packages；child CPU20/25s、
AS256MiB、FSIZE1MiB、NOFILE64、CORE0、单CPU实际读回。child alarm30s、
outer child wait35s、outer admission/wait deadline40s，h60s/512MiB/CPU100%/nice15。
deadline 是入场和等待核算，不保证父文件 I/O 或调度的硬实时中断。

输出、错误流、实际资源、PROCESS、每个失败前缀和完整源快照全部保留。
最终化各步独立尝试：前一步写失败不跳过下一项可行的 manifest/archive/receipt。
完整ZIP固定8MiB，超过门也不删原件或缩减case；首失败即停，0自动重试。
本次不传任何私有输入；项目 Git 保存完整小源码/摘要，原档留所属 ROG 目录。
