# saved_loss_difference_v1：实际保存模型的严格 NLL 下降核验

本包在原冻结的 50,000-token scale candidate 上完成了实际量化、保存、独立读回及严格 loss-difference 验证。没有重跑 step、重训、修改 gates/data 或搜索参数。

## 实际结果

验证返回 **certified_saved_loss_decrease**。同一冻结数据包含 256 行、总权重 W=1291；模型有 50,000 叶、1,613 内部节点、2 个 components、103,224 个节点概率标量。

定义 Delta=F(parent)-F(saved_candidate)，其中 F 是未归一化的加权训练 NLL。实际 exact rational 区间为：

    raw lower =
      267156476929350795780652719459325
      / 39614081257132168796771975168

    raw upper =
      534312953858701591561305438989411
      / 79228162514264337593543950336

除以 W 后，向外保留 30 位小数得到：

    5.223840129540363132222178542381
      <= Delta / W <=
    5.223840129540363132222178543073

原始 mean 区间宽度约 6.9181207144e-28；其 exact raw 宽度为 70761 / 2^96。

这是保存后模型在既有数据上的严格训练 NLL 下降证据，不是理想 Gaussian 的转换证明、真实 LLM 训练、测试集泛化结果或去中心化加速结果。

## 与原验收状态的区别

| 结论 | 本轮状态 |
|---|---|
| 原 exact proposal 的 inner proxy gap=0 | 来自原 scale run_0001；本轮未重跑 |
| 实际 Q53 bytes 合法，读回 identity 一致 | 已完成 |
| 保持节点 floor、retention=1/2 | 已完成 |
| 未见子树保持不变 | 已完成，2,648 行 |
| 观测 active rows / 实际 changed rows | 578 / 578 |
| 实际保存模型的完整训练 NLL 严格下降 | 已认证 |
| 原 eta+tau 接受门 | 未评估 |
| 当前模型的 global gap / epsilon optimality | 未评估 |
| 原有限 epsilon 停止定理已扩展到此门 | 未证明 |
| 单一端到端 2m Budget 完成全部步骤 | 未完成此口径；本轮是两个独立请求 |

不要把本包的 loss-decrease 状态重命名为原 accepted_update 或 epsilon_optimal。

## 两个请求与完整成本

父任务明确批准“生产”和“独立验证”作为两个独立请求，每个请求保留自己的全流程累计 2m 上限。请求内部没有创建第二个 Budget、没有重置计数、没有提高上限。本轮与设计中单一端到端账本的口径存在这个明确差异。

| 请求 | 操作数 | 墙钟秒 | CPU 秒 | peak value bits |
|---|---:|---:|---:|---:|
| production_core_0001 | 1,680,804 | 19.355102585 | 18.978965966 | 67 |
| verification_0001 | 939,749 | 11.331603838 | 11.190934503 | 301 |
| 本轮两个请求合计 | **2,620,553** | **30.686706423** | **30.169900469** | — |

原 scale run_0001 另有 967,388 次 Budget 操作。将原请求与本轮两个请求列在一起，合计为 **3,587,941** 次，跨三个请求，不是一份 2m 账本。

表内墙钟/CPU 从初次冻结检查后计时，包含实际函数、各阶段保存和结束身份检查，不含 prepare 阶段的冻结复制，不含最终 result 自序列化。完整时间口径及阶段记录保留在两个 result.json 中。单元测试是另外的测试活动，不混入这些实验请求的算术计数。

生产请求没有触发拒绝，因此没有做量化结构优化或量化重试；使用的是原 core quantize。

### 生产请求阶段

| 阶段 | 累加前后之间的操作数 |
|---|---:|
| Admit 原树、parent、原 exact candidate | 416,122 |
| Admit 原完整数据 | 512 |
| 原 quantize，c=1/2，Q53 | 1,057,722 |
| Encode parent bytes | 103,224 |
| Encode candidate bytes | 103,224 |

### 独立验证请求阶段

| 阶段 | 累加前后之间的操作数 |
|---|---:|
| Decode 实际 parent bytes | 312,898 |
| Decode 实际 candidate bytes | 312,898 |
| Admit 原完整数据 | 512 |
| 全模型 transition 检查及完整数据 loss difference | 313,441 |

验证请求中原 Budget.op 为 921,472 次；另有 17,252 次整数 divmod、513 次移位、512 次 bit-length，全部计入同一个 939,749 累计计数。MeteredBudget 继承原 Budget，保持原 2m、1024/4096/8194-bit 限制，扩展回执明确说明新增计费口径。原 core 文件未修改。

## 实现与证明对应

- meter.py：原 Budget 的单计数器扩展，显式计入新整数操作。
- bounded_log.py：Qp 有向 Horner 包围、精确正项尾界、整数二进制缩放、共享 log2。
- loss.py：当前 parent 与完整 Dataset 绑定、retention/未见子树检查、逐样本实际概率、共享指数符号与误差收费。
- runner.py：先 freeze 再执行；生产与验证请求独立编号；actual codec readback；身份/输入/源码前后检查；异常和预算拒绝保留。
- DESIGN.md：完整数学设计、区间证明、位宽与有限预算说明；数学内容沿用原稿，仅更新说明术语。原工作区设计草稿保持原样。

实际参数固定为 p=96、M=32。共同 log2 区间只计算一次；本轮 exponent mass alpha=9092，log2 误差按 |alpha| 收费。weighted mantissa width 为 7117/2^96，log2 部分为 63644/2^96，合计正好 70761/2^96，没有重复收费。

概率、ratio、所有区间端点与总和使用 exact Fraction 和向外 dyadic 舍入。没有调用浮点 log 或 exp 决定下降状态。result.json 的 display_only 十进制仅用于展示，判断使用的是原 exact rational endpoints。

## 冻结产物

两个请求分别在 prepare 阶段冻结输入及实际执行源码，然后 execute。所有完成回执均确认执行前后冻结源、输入与原路径字节未变。

生产协议 SHA256：

    c97d7331f74fa85327afb5b1ebb36816224dbcb7bc835965386f817cfe83b66c

验证协议 SHA256：

    e91377c47c1bd06ea9fa5613d179fa50443d1f3144f733b916a52ff626ba83e1

原 parent identity：

    5a57006614f9cb4a52cfbc69f31641c4ac503d22da4574b1e6d89cf7b515635c

原 exact proposal identity：

    dcd2535dee292e02dd1be0e4965428cf4bdb629e7797ae94071f867c3408c44c

实际 Q53 candidate identity：

    691add446010ada2a7f46f07373306213e637bbe202d4a9928ba92147295dda4

实际 payload 每份 825,792 bytes。候选 payload SHA256：

    2b1b1e48617b2147bd13808499e2d32d0f46ea1c3d4eb48946acfba6b0e1ee2f

严格区间结果位于 requests/verification_0001/loss_certificate.json，SHA256：

    a1e5eac3860c3594bd306682ee5201d3425f7d86b30e4b41f437105be923fa25

SHA 身份用于绑定已提供字节，不单独证明历史进程或历史时间。runner 已冻结当前输入，但当前版本没有在 prepare 中自动把历史 manifest/result 的所有条目再交叉验证；本轮历史关联由独立 reviewer 补做并单列证据，不倒改已冻结请求。

## 独立测试与审阅

另一位 agent 在独立目录 saved_loss_independent_review 中编写并运行了 16 项测试，全部通过，unittest 时间 0.815 秒。

其中包含 16 个 mantissa × 5 个 precision 共 80 个 exact-rational reference 包围比较；也覆盖 log2 正负符号和抵消、dyadic 权重提升、actual codec roundtrip 同账本、累计预算耗尽、非法 precision/parent/retention、未见子树修改及零权重。

测试源码 SHA256：

    be61f193a49e03826d1b7e887e4cc6a0d1c3b916dd9e25975c902bbe3a1357b2

数学审阅确认尾界、Horner 收缩宽度与共享 log2 收费；driver 审阅提醒了两个请求的预算口径及历史 manifest 关联，以上已明确披露。该测试结果支持实现核验，不应称为通用形式化程序证明。

另一次独立的实际字节复核耗时 9.719653 秒：未导入原生产者或本验证器，直接检查两组 f64、全部 Q53/simplex/floor/retention、2,648 个未见行及 256 条路径概率，并以每条 56 项 exact-rational series 加尾界核对所有 mantissa 与共享 log2。其得到的 raw 区间与本轮结果一致。独立审阅还核对了原 tree/model/samples 与历史 manifest、原 candidate 与历史 result artifact digest，全部相符。这是另列的审阅工作，不计入上述两请求的 30.6867 秒或 Budget 操作数。

## 原执行入口（保持冻结）

本次实际环境使用原 core 包：

    PYTHONPATH=/tmp/pft_80a60dcb04f5:/workspace/scratch/80a60dcb04f5/implementation

执行接口：

    python -B -m saved_loss_difference_v1.runner prepare-production --request NEW_PRODUCTION_PATH
    python -B -m saved_loss_difference_v1.runner execute --request NEW_PRODUCTION_PATH
    python -B -m saved_loss_difference_v1.runner prepare-verification --request NEW_VERIFICATION_PATH --production NEW_PRODUCTION_PATH
    python -B -m saved_loss_difference_v1.runner execute --request NEW_VERIFICATION_PATH

当前 runner 的 CORE 路径对应本次共享工作区。它和两份原 request 的 source 快照、协议、结果、payload 均保持原样。原接口的失败退出码和独占开始问题已在下述新入口修复，不把修复后的行为冒充为本轮旧执行路径。

## 新的可移植入口

portable_runner.py 用实际 import 的 core module.__file__ 定位 CORE，默认 scale=CORE/scale，并接受 --scale-dir 指定完整冻结 bundle。新请求的 source 清单自动纳入 portable_runner.py 自身。

    PYTHONPATH=/path/to/package-parent:/path/to/implementation python -B -m saved_loss_difference_v1.portable_runner inspect
    python -B -m saved_loss_difference_v1.portable_runner prepare-production --request NEW_PRODUCTION_PATH --scale-dir FROZEN_SCALE_PATH
    python -B -m saved_loss_difference_v1.portable_runner execute --request NEW_PRODUCTION_PATH
    python -B -m saved_loss_difference_v1.portable_runner prepare-verification --request NEW_VERIFICATION_PATH --production NEW_PRODUCTION_PATH --scale-dir FROZEN_SCALE_PATH
    python -B -m saved_loss_difference_v1.portable_runner execute --request NEW_VERIFICATION_PATH

上述全部命令都需同样的 PYTHONPATH 或等效安装环境。新入口在 prepare 前后逐条核对旧 manifest/result/inputs/candidate 的 SHA；复制输入与历史记录一致后才写 portable_ready 标记。execute 前核对实际已导入模块、冻结 core 快照和 wrapper 自身的 hash，随后通过 O_CREAT|O_EXCL 原子创建开始标记。已有开始标记、result、checkpoint 或输出 payload 的请求都拒绝再运行；崩溃留下的请求也不得作为全新预算重启。

只有 production_saved_not_yet_verified 与 certified_saved_loss_decrease 返回退出码 0；预算拒绝、无结论、非下降或身份错误返回非零。冻结 API、status 和已有文件名不改。

新入口只做 CLI/配置/生命周期的小 fixture 检查，不重新执行已有 50k 科学计算。它的工程修复属于发布后的新请求路径，已有实际数值和成本仍对应原 runner。

独立 portable fixture 审阅共 12 项，全部通过，unittest 内部计时 4.926 秒，含启动与记录的外部墙钟为 5.220300084 秒。覆盖搬移代码 checkout 后建立新请求、显式 scale 路径、实际导入/source snapshot hash 篡改、历史关联、真实小 fixture 的失败非零退出与保留开始标记，以及 6 个并发 O_EXCL 调用恰好 1 个成功。未执行新的 50k 计算。

可移植性范围是“在新目录按当前实际 import 重新 prepare 新请求”。已经 prepare 好的旧请求若随目录搬移，原协议中的绝对 origin 路径仍可能失效并被拒绝；此版本不声称已冻结请求可以脱离原路径任意重放。原执行来源保持可追踪，已有请求不为移植而改写。

## 交付包与 Git 呈现

完整归档保留实际 parent/candidate f64、两个请求的原始输入和源码快照，以及 independent_review 中原样复制的独立测试、审阅和运行记录；排除 __pycache__ 和无关临时文件。DELIVERY_MANIFEST.json 对包内文件逐项列出大小和 SHA256。

GIT_VISIBLE_FILES.json 给出便于网页直接阅读的小清单：源码、说明、两份 protocol/result、完整 loss 区间结果以及必要独立测试。重复完整 inputs、源码快照和实际 f64 可随完整 tar.gz 提供。建议的 results/loss.json 只是原 loss_certificate.json 的逐字节公开副本路径；归档中的冻结文件名、API、状态和内容均不变。

