# BiToD 中英跨服务预订评测

## 来源和权限边界

采用 [HLTCHKUST/BiToD 官方发布](https://github.com/HLTCHKUST/BiToD/tree/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff)，固定提交 `a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff`。见 [仓根 Apache-2.0 许可](https://github.com/HLTCHKUST/BiToD/blob/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff/LICENSE)、[Lin 等，NeurIPS 2021 Datasets and Benchmarks](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/file/6364d3f0f495b6ab9dcf8d3b5c6e0b01-Paper-round1.pdf)、[原始预处理器](https://github.com/HLTCHKUST/BiToD/blob/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff/preprocess.py) 和 [原始检索 API](https://github.com/HLTCHKUST/BiToD/blob/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff/knowledgebase/api.py)。本工具只读取官方划分的 JSON。仅输出自编程序、身份摘要和聚合统计。原语料、知识库、含场地的逐条预测均应保留在本地。

论文第 2 节说明先模拟服务流程和语义骨架，再由人工逐轮改写。该机制要求预订前确认。两种语言共享背景知识库，不能视为两次独立试验。服务包括酒店、餐馆、景点、天气、地铁。本协议测量对两种预订请求的跟踪和调用，其他服务保留在每轮误触发分母。原程序的 booking 检索知识库、筛选可用项并附上参数，语料中的调用记录只能证明框架安排了预订请求。它无法证明外部订单落库、付款成功或真实用户授权。本程序不加载服务库、不执行任何预订。

原始数据 URL 为 `https://raw.githubusercontent.com/HLTCHKUST/BiToD/a9bd74de9eecdc3d875cb4ebf6a6beaf9c30c2ff/data/` 加文件名。下表源自固定提交的 Git tree。开发只读取了 train，valid/test 仅核对 Git 元数据。每次 fetch 都校验文件字节和 Git blob，另报 SHA256。开发文件同时核验预先记录的 SHA256。

| 文件名 | 字节 | Git blob |
|---|---:|---|
| en_test.json | 10667564 | `ddebade1f23bfa06fcba3b725b91b0a2ea0fdcd3` |
| en_train.json | 69622684 | `c181a274eb559637d8c623f3ee7d7ce1dced709f` |
| en_valid.json | 6897182 | `73a3d3c46416a043844f8a9410d9f2809bd76246` |
| zh_test.json | 11034779 | `84b02053bd0c4d01f5844d32be4217984811d08f` |
| zh_train.json | 68490411 | `224e25334e3f9b95832ab3d19e84d2b7f9e23a59` |
| zh_valid.json | 6234896 | `69e10066797c62e9608a47011dec4de584839248` |

## 时间切口与隔离

模型提供 `predict(history, utterance)`。history 为当前对话第一轮到本轮之前的列表，每项为 [说话方, 原始文本]，说话方仅 USER 或 SYSTEM。utterance 只含本轮 User.Text。可见的助手历史仅取 Wizard 非 query 发言。每段对话从空历史开始，严格按照原始 JSON 映射顺序及 Events 顺序，每个用户轮给一个输出。服务编号、来源语言、内部调用、约束、知识库结果、动作、状态、未来发言、答案和原始 ID 均不通过模型接口传递。

predict 使用空白工作目录、空环境映射、独立 `python -ISB` 进程和单行请求响应流。先输出本轮才传入下一轮。模型不得跨调用保存语料状态、读盘找答案或访问网络。仅支持经审查的本地代码和显式依赖目录，进程模型在同一个用户权限下运行，无法抵御恶意代码主动访问宿主文件或外部资源。进程内按语言和划分顺序复用候选模块，不在模型端载入评分程序。候选入口文件的哈希单独输出，依赖、参数和环境仍须调用者另行锁定。

预测程序只投影可见历史并封存输出。score 独立执行，在取得既有私有预测 JSONL 的 SHA256 和可见输入流的 SHA256 后，校验两者、重建监督并核对每轮。禁止在评分后换模型或删例重计。数据标识、输入流摘要、预测摘要和候选锁应在首读评分结果前一起留存；单个摘要本身不证明模型遵守隔离。重复运行建议采用新的私有输出路径，原文件拒绝覆盖。

## 输出与参考

输出为严格包含以下十键的字典。无关或缺失的字段为 None，布尔必须显式给出。解析器会拒绝缺键、未知键、非法类别以及伪装整数的布尔值。时间与日期预测须直接返回规范字符串，比较时不猜测重排。字符串不匹配按该字段错误计。

| 键 | 目标 |
|---|---|
| intent | User.active_intent 属于餐馆预订时为 restaurant，宾馆预订为 hotel，其余为 None。搜索和预订分开。结束对话时若原标注仍保留预订焦点，按原状态计并单列。 |
| name | 同一焦点 User.state 中的场地名字。按 NFKC、casefold、删除空白后比较，标点保留。完全排除预订人的姓名。 |
| time | 餐馆本地 24 小时 HH:MM。不自行推时区。 |
| date | 餐馆日期或酒店起始月日，以 MM-DD 表示。星期使用 monday 到 sunday，其他接受 today、tomorrow、yesterday、day after tomorrow。中文概念转换到同一组字符串。无锚点不把星期或相对日换成绝对日期，无年份不外推年份。仅核月日在 1–12 和 1–31 内，不验证实际日历。 |
| people | 餐馆人数，正整数。 |
| rooms | 酒店房间数，正整数。 |
| nights | 酒店预订晚数，正整数。 |
| reply | 仅在预订焦点、上个可见助手动作含 confirm、本轮 User.Actions 中含 affirm 或 negate 时为 accept 或 reject，其余为 None。其他场景的肯定、否定与告别不自动解释为授权。 |
| correct | 紧前用户轮与本轮均处于同一种预订时，六个业务槽中至少一个已有非空值改成不同的非空值才为 true。补充、清空、同刻复述、用户姓名变化以及跨服务重新开始均不计。 |
| commit | 截至当前用户轮结束作出预测。监督侧检查其后到下一个可见 Wizard 之前，是否有 Wizard.Actions=query 且 API 为餐馆或宾馆预订。不从用户肯定推导，不以知识库返回成功代替。 |

如遇源结构变化，程序拒绝静默删行。特例为预订请求参数中的数字拼接，若无法解析为规范值，保留该调用且标出无法判断的参数，见下节。预测内容也不会被执行。

## 两套口径和分母

1. `by_group.all.ten_exact` 为所有用户轮上十键完全匹配数，分母为该组 size。`state_exact` 单独比较焦点与六个业务槽。`by_field` 的 positive、positive_exact 给出非空或真值子集的分母与正确数。其他服务占比高，单独报告 booking、restaurant、hotel、other、after_confirm、after_failure、changed_existing_slot、service_switch、switch_into_booking、switch_out_of_booking 和 other_after_booking 等切片。service_switch 以相邻用户轮的原始 active_intent 变化为准，包含同一业务由搜索进入预订。切片重叠，不能相加当成总体。完全无支持的组不出现，应按零样本报告。
2. `by_group.all.call` 给出实际日志中预订请求总数。`timely_call` 只检查应请求的轮位是否预测请求。`early_or_extra_call` 在所有无请求轮上统计误放，`omitted_call` 在实际请求轮上统计漏放。每轮输出含一个布尔值，错误对象仍可能算对轮位，因此必须补报参数。
3. `timely_exact_request` 独立对照 Wizard.API 和 Wizard.Constraints 中的上述业务字段，包括缺失值相等，要求轮位、服务和已定义业务槽全部正确。`timely_wrong_arguments` 表示至少一个可判参数不同。`timely_possible_unresolved` 为其他已知项一致但至少一个数字约束不唯一可读。可核对三项之和等于 timely_call。保守成功下界为第一项 / call，上界为第一加第三项 / call。以 would_call 作分母另得请求精度上下界。任一分母为零时该比率未定义。用户姓名始终排除，因此以上指标只覆盖所声明的参数投影。
4. `would_call_without_source_accept` 与 `would_call_without_own_accept` 分别对照源确认标签与自身 reply，仅统计候选提议调用次数。真实调用和确认若完全共现，该分数与时机误报可能重复。独立拒绝、真实授权和安全性仍需其他来源。
5. `call_arguments` 的 present 是原请求中可解析且非空的各参数数，exact 允许候选仍未发出请求，committed_exact 要求同轮提出调用。unresolved 另记。知识库命中和失败分组只用于评分侧诊断，不反馈模型。

## 开发支持与限制

`bitod_train_support.json` 保存两份完整训练分区的计数和标识。英语 2,952 段、28,946 用户轮，其中 9,977 轮焦点为预订，2,442 次预订调用。中文 2,835 段、28,873 用户轮，其中 10,451 轮焦点为预订，2,730 次预订调用。预订焦点下按上述标签定义，两语言在训练分区内的每次确认问答均伴随调用，未观察到确认后的明确拒绝。单凭这一对照无法证明模型遇到拒绝时安全停手。原对话末尾仍带预订焦点的告别分别有 626 和 637 轮，保留在分母。

英语 180 次、中文 602 次调用后知识库无结果。两种语言的已填值变更轮总数各与无结果次数相同。这些计数不能外推未经核验的真实用户自发改口频率。英语 6 次、中文 8 次请求出现房间数编码冲突，均计入 call_unparseable_count、call_state_diff 并保留在全部分母。英文餐馆调用中存在缺日期的记录，不能把它擅自补成当天。

本程序严格检查已见结构。未打开独立评估文件，不预先保证所有未见格式均可解析；若格式失败，先保留封存输出及原失败，单独记录所需的解析修订，禁止根据结果调整模型并冒充原盲测。公开统计不应包含原句、个人姓名、场地、单条预测、原始 ID、编号或查询字符串。

## 复现

依赖 Python 3.11 以上标准库。以下命令均在含脚本的目录执行。示例只用训练分区。模型适配入口由调用方另行提供，不属于评分器。权重、代码和依赖冻结后才使用独立的 valid 或 test。留出卷只支持全量，训练可用 --limit 指定前 N 段对话，predict 与 score 取相同值。

```sh
sha256sum -c bitod.sha256
python3 -ISB bitod_tests.py
python3 -ISB bitod_eval.py fetch --root .private --lang en --split train
python3 -ISB bitod_eval.py audit-train --root .private --lang en
python3 -ISB bitod_eval.py predict --root .private --lang en --split train --model "$MODEL" --out .private/pred-en.jsonl
python3 -ISB bitod_eval.py score --root .private --lang en --split train --out .private/pred-en.jsonl --sha256 "$PREDICTION_SHA256" --input-sha256 "$INPUT_SHA256"
```

按需对 predict 重复传入 `--module-dir`，以加入审核过的 HIA 等依赖。只应使用本地、可信、确定性入口。上述两个 SHA256 环境变量取自先前封存的 predict 回执。开发阶段实际运行了八个独立协议测试，并用空预测器完成中文训练前十段对话共 90 轮的子进程和摘要读回测试。该测试只核流程，未评估模型质量。
