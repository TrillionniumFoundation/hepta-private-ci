# 根执行顺序与有限资格

## 先审源码，再填真实原件

冻结入口是 `ENTRY.py`；`source/ld_step.py` 承担新 lazy 数值接线。原 58b6 数学、V5 08d F provider、2b7a sampler、旧 FULL94/B/GC 源均不修改。运行必须是原声明的 desktop/Python3.12 单独进程；不把这套输入/文件路径静默迁到 Colab、Kaggle 或 HIA worker。

1. 仅安装本包的完整 `SOURCE_ORIGINALS.zip` 到新的 create-only 源根。无需另存模型权重或修改 58b6、V5、sampler。
2. 填 `metadata/BINDING.template.json`：三个已经安装、逐字相符的源根；一个真实 F02 或 F03 的 `completed_unit` 原输入（job_id、四 normal 原件、unit_binding、receipt、archive）；真实 B2 checkpoint；现有真实 current-environment descriptor。`forward` 不是 CONTROL 的结果投影，而是原 `desktop_admission.completed_unit` 所消费的五字段 binding。
3. root 独立确认新 key/output 和现有工作，才把 `execution_authorized` 设为 true。原 running FULL94/Agentd 不受此包管理；本包不调用 global process inventory，不用未知请求推出 absence。
4. 在审过的源根运行 `BUILD_BINDING.py --source-root <root> --source-sha <本包MF> --actual-inputs <实际JSON> --python <已准入现有venv的python> --metadata-output <全新目录> --run-output <全新目录>`。它只生成 BINDING/NORMAL_REQUEST 和原输入副本；不会调用 H、模型、codec 或读取 target。不要把 resolved `/usr/bin/python3.12` 自动替代原已准入 venv 的启动路径；NumPy 需来自根明确指定的现有环境。
5. root 全读生成的 request，唯一一次发正式 H process_start。使用者应按正常服务对同 key 的实际返回对账；本包不实现自动重试。
6. 成功终态后先读取小 `RECEIPT.json`、`run/RESULT.json`、`run/PROCESS.json`；最终以完整 `ORIGINALS.zip`、typed INDEX/全部 CAS、source before/after、normal 两流和 receipt 的同源关系验收。typed Store 自身完整 close 和全 ZIP CRC/EOF/SHA 是生产者的内置读回，不冒称另一个独立 reader 已运行。

所有实际槽现在为空；模板没有未来 job、正常成功、receipt SHA 或采样结果。

## 最小建议矩阵（尚未执行）

先运行一个 paid transition 就能验证本次核心缺口。固定 caller word `action=ff…ff` 必落最后一个非空 action 区间 V，`event=00…00` 必落 minus，`text=00…00` 必落 ASCII33；这是有限端点资格，不能证明随机分布。独立第二次 `action=00…00` 可覆盖 Stop（其 event 词保留在绑定中但不 draw）。每次都有新真实 root/common4，不借前次 GraphTape 省略成本；没有理由重跑已成功的前次。

第三个 OS 词来源调用可在前两条闭合后独立声明；代码实际提供该入口，但没有给任何熵质量或经验分布 PASS。不能把固定端点词改称独立随机样本。T/I/A 其他 paid 模态是源码支持域，未被前述 V 端点实际覆盖。

当前冻结 entry 只执行绑定中的一个路径，不包含预置循环。它不改变/重跑现有成功 F，也不要求重新执行完整 N2 或八分支图。

## 输出与失败

`run/input/F_ARCHIVE.original.zip` 原字保留整个实际 F archive；四 normal/receipt/binding/report/ticket 和 B2 NPZ 有独立原字副本。四个源闭包（本包、58b6、08d、2b7a）完整复制入 `run/source/`。新数值完整请求/返回由原 `gh_retention.Store` 保存，包含所有图、tuple/bytes 别名、数组原词、stencil 和 dense tuple；没有改其 Encoder/GraphView。

`run/generated/mode0.raw` 至 `mode3.raw` 是本次真实 codec 返回。`lazy.complete_selected_transition` 保存完整新 state/raw/output、action/event、physics/flow provenance；`lazy.sampled_text_codec_adapter` 保存首个可见文本槽的实际 ASCII94 law/draw、原完整 outputs 和仅该窗口变更的完整 codec_outputs。状态/raw 不因文本适配被重写。`RESULT.json` 只作小投影，不能替代这两个原图。Sampler 的所有 request/return、CDF/区间/随机词在 `run/sampler/`，最终 `SAMPLER_INDEX.json` 全字重读。

math 失败后进入同一绝对 closing deadline。保留已返回的实际前缀、失败、未完成 INDEX；不会补造未发生的 return、自动生成另一路、恢复旧成功标签。到硬截止时 `_exit(124)`，只保证此前实际耐久的字节，不能许诺最后 receipt 一定存在。原输出不存在或 partial 也会原样保留。

## 固定资源与计数

| 项目 | Stop | 一次 paid |
|---|---:|---:|
| 原 checkpoint 恢复 Recorder calls | 63 | 63 |
| 原 packet admit/内部 decode calls | 5 | 5 |
| 新 root/common/critic/physical Recorder calls | 18 | 40 |
| 原 codec Recorder calls | 13 | 13 |
| ActiveStep 内 candidate/exp/expm1 calls | 0 | 3 |
| 实际 common 模态候选 | 4 | 4 |
| 实际 conditional 模态候选 | 0 | 1 |
| 实际 q.step | 0 | 16 |
| 固定词 sampler 原 records | 210 | 214 |
| OS 词 sampler 原 records | 214 | 220 |
| 实际准备 action/text log-laws | 2 | 2 |
| log-laws 的严格 exp intervals / log normalizers | 99 / 2 | 99 / 2 |
| 实际准备 event raw-word law | 0 | 1 |
| 真实 fresh encoder / native / target / VJP calls | 0 | 0 |

上述是明确原 Recorder/ActiveStep 约定，不是所有 Python 函数调用或 CPU 指令数。原完整 N2 每行有八个物理 child、128 次 q.step 和八个 conditional candidate；这只能作静态工作范围对照，不能据此宣布 measured speedup。新入口还付完整 F 原件读回、checkpoint 恢复、source 检查、原字保全等实际成本。

Sampler 原记录数来自 action `1+2×5+2+1+2=16`、所选 text `1+2×94+2+1+2=194`、可选 event `2+2=4`。OS 每个真正 draw 额外保留 entropy request/return 两件，Stop 两个 draw，paid 三个 draw。两个 log-law 各自沿原 `MAX_MATH_OPS=100000` 独立有界；没有拿旧四 law 矩阵的计数冒充此新调用。

固定 work 900s、closing 180s、absolute 1080s；normal 1140s；CPU 840/900；单 CPU；AS/外部 memory 3GiB；unique raw/evidence 各1GiB；outer sidefiles192MiB；archive2GiB；启动可用盘4GiB。源包承认这些是保守限制，不是已观测峰值或容量保证。单图原上限、全部原 typed/alias 门保留，外层只加更小整体限额。实际 wall/user/system/RSS 与分阶段耗时在 PROCESS 保存，I/O/保全不会冒作纯模型时间。
