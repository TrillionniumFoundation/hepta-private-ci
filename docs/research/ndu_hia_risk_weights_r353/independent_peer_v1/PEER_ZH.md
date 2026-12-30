# risk_weight7 唯一 Stage2 实际的独立保存数据审计

## 结论与范围

本同行审计接受这次固定菜单的保存证据：唯一 Stage2 H `1a2c4dcd169-49c7-1c5a7` 已完成 43 次 raw 调用和同一实际 forward/backward 内的 22 次 leaf 调用；全部 65 次完整返回值、七 lane 权重、拒绝路径整页不写、MXCSR、same-forward 内容身份和共享 Work 计数相互一致。新叶的 39 次整数 oracle 检查中，全部 560 个保存 RNE word 与独立精确有理舍入单元核验一致；所有保存整数 trace 方程也一致。

这是保存结果的独立核验，不是第二次科学资格。同行没有导入候选或原参考，没有调用 native、NN、NDU、P160、隐式根、编译器、采样、模型或 H，没有改普通 Git ref。合成八原子 fixture 的环境 law/clock/terminal 仅是冻结数值输入；本结果不宣称真实外部效用、神经训练收益、全域 Core-to-machine refinement 或全部硬件/操作系统故障行为。

已执行的独立检查分两份保留：

| 检查 | 项数 | 结果 | 完整原件 |
|---|---:|---|---|
| 原始运输及身份接合 | 1,439 | 通过 | `TRANSPORT_ADMISSION.original.json` |
| 完整数值、调用、来源、同 tape、计数核验 | 14,321 | 通过 | `SAVED_AUDIT_V2.original.json` |
| 精确 H request/argv/stdin 与源码身份/AST 接合 | 332 | 通过 | `SOURCE_CLOSURE.original.json` |

第二份为 2,862,559 B，SHA256 `0b714d0cbf473a531427c785e29b15bf308210bd5d108a35f4cb7ae519d74ed9`。第一份为 276,432 B，SHA256 `c249bc2c41cbe27030b3552929a4551aa0402f034107d3b156388e9a1ef6a446`。第三份为 45,498 B，SHA256 `e75995059cf2c644f779cff3eda3cde8e65f816f14d97cf0101ace93c2913028`。每个检查的输入来源、判断、逐项结果和完整脚本都在本包。合计 16,092 只是独立审计断言总量，不是新增科学样本或原资格的检查计数。

## 一、固定原件与完整运输

来源仓库为 `TrillionniumFoundation/hepta-private-ci`。

| 原件 | Git blob | 字节 | SHA256 |
|---|---|---:|---|
| owner SOURCE_ONLY | `2fd432a1ed3f01e7ae482a8fa8269ab369dd0636` | 1,632,226 | `35ffa378da792b9ca12511c1ab59b48ecee509ff4f49890f34249c238d263267` |
| leaf SOURCE_ONLY | `72dfa9bf0c949ef6dc20e5bbe350d869a865a036` | 1,264,317 | `7b3f8819b27824bfb58bd88c7eafa5dc5e072f56782e25f58a36219bfe7b5426` |
| Stage1 TRANSPORT | `02630a8ac30b4aac00cf7d68f4747a1deb8cab1a` | 3,370,542 | `396679aefeba5952886465491a2e79589abedff142562dd75d14677036ed30e5` |
| Stage2 TRANSPORT | `f2fd3ecaf2c9cdbe8e5ab25ae03e4e72a2457bb1` | 3,413,605 | `97aca12013e53503e4034272c81123865d0a7046b3311362f8315067dc9ef757` |

Stage1 来源固定提交 `765e2224b1c4a974da8edc4a47754350af100658`；Stage2 来源固定提交 `d0cade3ec4f7f878d53b73e999f8a4dcfe6beb6a`。同行从 Git 完整原始 transport 恢复数据，未另读 H 文件。Stage1 恢复 82 件、102 页、2,355,441 B；Stage2 恢复 41 件、68 页、2,457,616 B。每页同时检查请求路径、固定 version、offset 连续性、chunk SHA、next_offset、EOF；每件再检查完整 SHA、字节数与前后 metadata 原件结构相等。

Stage1 原 transport 含 187 次 metadata 调用，其中 23 次原失败后的一次只读重取；Stage2 为 99 次，其中 17 次原失败后的只读重取。全部原失败响应原字保留，没有把失败页当空成功。二进制恢复没有新科学进入；同行也没有进行新的远端分页。源包 130＋111 成员全部逐字身份核对；这不等于对所有 compiler closure 文件作了新的全文语义证明。

两阶段 START 的 fingerprint 位于原 MCP JSON 文本内，由 Python 整数解析，不经过 JS Number 转换。Stage1 保存值 `5240129192560450862`，Stage2 保存值 `15979844104766137096`，分别与各自保存 digest 前 16 个十六进制字符导出的整数一致。这里的导出检查不改写 START。两 H 分别 `1a2c4cda29e-49c7-1c3cf` 与 `1a2c4dcd169-49c7-1c5a7`，均新 key、reused=false、exit0、完整持久双 EOF；stdout 为 509/1202 B，stderr 均 0 B。

## 二、来源链、实际编译与六个镜像

Stage1 的 64 件 deployed source 与 freeze、stdin、owner source member 三方原字相等；Stage2 为 23 件。另核 freeze 自身、bootstrap、Root acceptance 与实际 build port，未把 SOURCE_ONLY 模板的 `accepted=false` 误当实际接受。Root 实际 acceptance 的 review/session/pin 均按原文保留。

Stage2 跨阶段输入为有序 **12 件 build 原文件**，加上六个 image pin，一共 18 项 extra input；其读取前后记录完全相等。12 件是文件数，不是 compiler API 数。Stage1 的实际 API 是 assemble 3、verify 5、emit 2、compile 1，合计 **11 次**；另有两次完整 GNU ld 子进程记录。旧 v9 与 research-v1 两个 schema 均按菜单拒绝，新 research-v2 正常生成唯一新镜像，Stage1 native 计数为零。

新 `risk_weight7.so` 完整原字为 30,120 B，SHA256 `036fff1e7ac6f86384515711117261f600b2c98fdc4c3c911d8c14cb9cd39b4b`，已包含在本同行包的 Stage1 原件中。SOURCE.hepta、CORE.json、DIRECT_TEXT.bin、DIRECT_OBJECT.o、BUILD_RECEIPT、BUILD_ARTIFACT、BUILD_STATE、COMPILER_COMMANDS、API_COUNTS、JOURNAL、RESULT 的全部 pin 均独立接合。实际 ELF header 是 little-endian ELF64/ET_DYN/x86-64；这里只检查已有字节，没有加载或执行 ELF。

六个 retained image 为 MXCSR、residual、slope、scale7、division、risk_weight7。六组 load intent/load complete 记录与 binding 同 pin，seals 都为 15，实际 image_loads=6。**本包没有另外恢复五个历史镜像的完整二进制**；对它们的结论限于历史固定 pin、本次读取前后记录和 memfd/load receipts 的一致性。不能把五个外部 ELF 的实际加载收据改称同行已拿到其所有字节。`IMAGE_COVERAGE.json` 明确区分这一点。

129 个 preflight 文件和 31 个 parent runtime 文件的 bytes/SHA/九字段 metadata 全部前后接合。loaded-runtime maps 原全文/哈希保留；审计遵循 source 的原文件保留规则，不要求动态加载前后的 maps 文本相同，也不把它称为完整操作系统读取闭包。

## 三、独立 RNE 方法及其可证明部分

每个 lane 的原顺序为：

`difference = RN(Y + signflip(mean))`

`risk_product = RN(beta * difference)`

`risk_quotient = RN(risk_product / scale)`

`factor = RN(1 + signflip(risk_quotient))`

`weight = RN(p * factor)`。

这一定义保留每个 primitive 的舍入，除法是直接除法。同行没有用倒数乘法替换，没有把五步合成一个实数表达式再只舍入一次。独立脚本把保存输入 word 解释为精确有理数；对保存的有限结果，构造它与前后相邻 binary64 值之间的两个精确中点，检查结果处于最近舍入单元，并在中点处检查偶数尾数。零、signed zero、subnormal、上溢阈值和非有限算术分支分别检查。这样验证保存结果，无需调用父整数参考，更不使用主机浮点运算获得预期答案。

结果分布为：432 个有限非零舍入单元、59 个精确零、7 个舍入到零、9 个上溢、53 个特殊值分支，共 560。每个字的符号/两端中点/偶数规则和原 operand chain 都已核对。操作分解是 224 add、224 mul、112 div，来自 16 个实际执行算术的七-lane oracle batch。17 个输入拒绝及六个 domain 拒绝不产生算术；shape/ABI 六例不调用数值 oracle。

原 oracle 的每个整数 trace 也逐方程核验：decode、对齐加法、整数乘积、quantum、divmod、余数、ties-even、direct division 的 scaled numerator/denominator、商/余数和分类。操作内部保存了 2,849 个 integer_tracks 数组；另 39 次初始 17-word 计量与三次 reciprocal identity 计量由原源及保存 input/identity 字段接合，合计 2,891，最大整数绝对值 bit_length 为 1,078，与原计数一致。未把后 42 次计量说成额外保存了独立 track 数组。原 add/mul 入口 oracle_calls=0，binary_operations=448、roundings=429；没有把旧 63/76 菜单重放。

保存 oracle 中的 NaN 使用其既定 canonical payload。native 遇到相关非有限中间值时整体拒绝而不写出，因此本审计**没有观测或证明机器内部的 NaN payload**。同样，560 个中间 word 是保存 oracle 运算记录；native 直接观察的是最终返回、七个输出 word 与 caller pages。两类证据没有混称为 native 内部寄存器记录。

直接除法负对照保留：对应 lane 中 direct 商为 `bffaaaaaaaaaaaab`，倒数乘法的整数推导商为 `bffaaaaaaaaaaaaa`，最终权重分别 `3ff5555555555556` 与 `3ff5555555555555`。这是对保存 direct 结果的固定整数身份比较，新增 native=0，新增原 oracle entry=0。

## 四、65 次调用、拒绝、整页和 MXCSR

43 个 raw 原菜单完整保留：6 success、17 input refusal、6 domain refusal、4 arithmetic refusal、2 shape refusal、4 ABI refusal、4 MXCSR 模式。完整 u64 返回均按十进制字符串核对，高 32 位和低 32 位分开接合。ABI 的 1/2/3/4 高位拒绝仍分别作为完整返回保存，不截断为低 32 位的零。

每次调用独立恢复 source before/after 与 output before/after 四个完整 4,096 B 页，检查稀疏 fill-block 编码的 offset、完整块、整页 SHA、全部 input word 和 canary。raw 是 172 个逻辑页快照，live 是 88 个，合计 260；这些是保存快照数，不是 260 个不同 mmap 分配。所有 source 页逐字不变；成功仅改出规定 payload 区域；每个拒绝的完整 output 页逐字不变。零 beta、负零 beta、负零 p、subnormal ties、负权重和三类中间上溢均保留。

43 raw 的预声明 MXCSR 整字等于实际 pre/post；rounding/FTZ/DAZ/flag 特例没有被偷偷换成普通 RNE 输入。live port 的 22 次 pre/post 也整字相等，并满足其 RNE/no-FTZ/no-DAZ gate。原始 caller 恢复值与 cleanup_completed 记录保留。实际计数为 shim_get 224、shim_set 91、shim_mask 1、mprotect 130，与 source 调用路径逐项算出的计数一致。

## 五、同一 tape 与实际 F/B 接合

实际 forward ID 为 `93ac48057b1bdb4cb474b03a1040ff7c7a342d41f1d69b5f5891157bf4bf9ba5`，pullback ID 为 `269fc5f24905b846d0403c003190b2c6b32d3e0fb5a3f21a286de6fe71ba8652`。同行重新 hash 原完整内容，核 source/session/input/child receipt/parameter snapshot/driver/p/Y/保存 root 与 moment 的同字接合。八个 terminal receipt 都由固定菜单原 bytes 绑定，没有把仅同名 JSON 当作活 tape；活对象的一次消费由源码和完整实际顺序收据支持。

forward 只有一次 native residual，保存 root_iterations 长度 1、iterations=0，accepted=true，且 forward 内 slope_started=false、division_started=false。backward 之后才有 slope、direct seed/H′ division、两批 risk_weight7 与 17 个 scale7。native 次序和 22 个完整 receipt 与 NODE_ATTEMPTS、JOURNAL、LIVE_FORWARD/LIVE_BACKWARD/LIVE_RESULT/RESULT 重复副本逐字结构一致。

两批 risk weights 的 live lane 数为 7/1，第二批六个 padding 是 p=+0、Y=同一保存 mean，输出严格全为正零。所有 live p/Y/mean/beta/scale word 都从同一接受 tape 接合。原 host law coefficients、logcosh/tanh、moments、root control flow 仍为主机部分；本资格没有把整个 NDU 节点替换成 HIA。

共享 structural Work 为 forward 5,313,216 加 backward 1,050,544，合计 6,363,760；同一个原 200,000,000 account，没有新开便宜计数器。该结构计量不等于 CPU 指令数、真实服务价格或外部 generation 总成本。Stage2 compiler、model、Torch、P160、旧菜单重放、fallback、retry 均为 0。

## 六、保存时序、首错与剩余 source 边界

Stage2 JOURNAL 完整 248 事件连续编号；全部 oracle return、raw outcome、native outcome 与最终记录一一结构接合，intent 早于 return，raw 完成早于 live forward，forward 接受早于 backward。两阶段 RESULT、stdout 整件 pin、BOOTSTRAP_FINAL 及 H 终态共同支持 complete；没有仅凭提前 RESULT.complete 判定成功。此次实际 first_error/late_errors/native/owner error 全为空。

新增 `Failure.capture` 和 bootstrap/evidence 层先存第一异常对象、再尝试渲染，保存 cleanup/渲染失败的独立项。这里还有一条 **SOURCE_ONLY 的继承边界**：`source/ndu_bridge/native.py` 的 `_failure` 和 `call` catch、`node.py::_error` 仍在向共享 Failure 提交前直接 `str(error)`。如果可插拔 work/native/journal port 抛出一个 `__str__` 自身失败的异常，这些内部位置可能先抛渲染异常，外层只能保存它收到的异常；不能从本次正常完成推导“所有异常类型都无损保首因”。`SOURCE_ONLY_DIAGNOSTIC_BOUNDARY_ZH.md` 给出精确位置与条件，不把它当本次实际数值失败，没有改变原源，也没有执行故障回归。

两个实际预算：build owner 保存 elapsed 0.6096747249976033s，qualification 为 2.7748233359889127s。前者 RESULT 前读取 137,840,162 B/写入 1,984,965 B，bootstrap final 计数为 138,142,724/2,287,527 B；后者分别 136,859,647/2,114,486 B，final 为 137,289,875/2,544,714 B。它们是原计量字段，不是同行新跑计时。SOURCE_ONLY 资源帽未扩张。

## 七、同行自身失败与完整性

一次初步 JSON 形状观察错误地对 RAW_ROWS 顶层字典取 `b[0]`，得到 KeyError，未修改任何原件；保存于 `observations/INSPECT_01_ERROR.json`，明确该小记录不是完整 stdout 副本。其后按实际 `rows` 键读取。

主审计第一次在第 759 项停止：把 PARENT_RUNTIME 中的 `roles` 描述字段也当作实际 read receipt 的身份字段比较。原 source 的 `Evidence.read` 只返回 path、bytes、sha256、metadata_decimal。31 项四身份字段全部相同；最小修正只明确投影这四字段，未改原件、阈值或数值判断。原脚本、完整失败 JSON、工具输出和诊断全部保存在 `attempts/01/`；最终脚本与完整 14,321 项结果另存 V2，没有覆盖失败输出。

所有123个 materialized actual 文件都在最终审计开始/结束检查本地九字段 metadata 与整字 SHA，全部不变。完整 transports 也原字保留，保留其中全部远端失败、metadata、每页 base64 和 H 双流。源码阅读 ledger 区分“全文语义阅读”“完整数据逐字段核验”和“仅身份接合”；52 件 compiler closure 不被标成新的全部语义覆盖。

## 可复用进展

在这次固定 ABI/硬件/runtime/输入菜单内，新 risk_weight7 的直接除法组合已连接到原 same-forward pullback，逐 lane 残留的 host risk-weight 算术被实际新 HIA 叶消费；与 slope、division 和 scale7 仍属于同一个内容绑定与 Work account。下一层可以复用这条已保存的有限资格，但需按新的菜单和真实生产合同分别证明/资格化；不能把本结果扩成全部参数、全部 law、全部模型训练或真实媒体输出优势。
