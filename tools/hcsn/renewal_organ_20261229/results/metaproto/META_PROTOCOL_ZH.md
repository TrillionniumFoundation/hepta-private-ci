# MetaQA 匿名投影与独立核验

## 来源与用途

Yuyu Zhang、Hanjun Dai 等，Variational Reasoning for Question Answering with Knowledge Graph，AAAI 2018。使用[作者仓库](https://github.com/yuyuz/MetaQA/tree/b1e69733b9ff5e274c8f83cd32e75f030a7a112d)的 [README](https://github.com/yuyuz/MetaQA/blob/b1e69733b9ff5e274c8f83cd32e75f030a7a112d/README.md) 中公开的 Google Drive 下载地址。仓库 README 的 Git 对象为 f666947b4a1776af8c5683e0714c076047349d60。作者的 [LICENSE.txt](https://github.com/yuyuz/MetaQA/blob/b1e69733b9ff5e274c8f83cd32e75f030a7a112d/LICENSE.txt) 标明 CC Attribution 3.0 Unported，并提醒查阅部分来源 MovieQA 的说明。作者 Drive 的 LICENSE.txt 与该对象逐字节一致。

下载只用匿名公开端点。未运行第三方程序，未登录账户，未执行用户设备操作。全部 31 个文本文件共 140951346 字节，收到的长度与作者当前公开目录一致。meta_text_pins.json 记录每个文件的字节数和本次 SHA256。Google Drive 链接可变，未来若源内容变化须拒绝与本次混用。图 134741 行，按完整三元组去重后 133582 条。词表为 directed_by、written_by、starred_actors、release_year、in_language、has_tags、has_genre、has_imdb_votes、has_imdb_rating。图行的三个字段以竖线分隔。原始数据有多个对象的键，读取时不可默认唯一覆盖。

原文为英文 Vanilla，NTM 是作者将 Vanilla 经法语往返机器翻译得到的改写，语音为 Vanilla 的 Google TTS，不能视为自然说话人录音。作者划分为一跳、二跳、三跳，每档各有 train、dev、test，另有题型文件。文本每行的第一个字段含方括号标注主题，制表符后是以竖线分隔的一个或多个答案。结构与多值性已在独立目录核对。测试标签、题型、逐题元数据及分布统计均不放入本包。

## 仅交付给接收程序的三份资料

1. kb.txt 是作者知识图的原始字节。
2. vanilla_train_templates.txt 仅用三档 Vanilla 的训练输入。取制表符前的文字，从首个左方括号到最后一个右方括号统一换成 []。保留其余大小写、标点与空格，合并去重并按 Unicode 排序。一行一个模板，不加频次和跳数。
3. blind_questions.jsonl 把六个测试文件的第一个字段混合。每行只编码一个 JSON 字符串，保留主题标记，保留重复，不加入案例 ID、组别、题型或参考答案。全部输出封存在 meta_projection_receipt.json。只有在实现和判据冻结后，预测进程才应读取该文件。

资料方为本次排列生成 32 字节随机值，按域前缀、随机值及原始组内位置计算排序摘要。承诺先于正式预测。种子、原始文件和对应关系不交给预测方。对同一私有种子重新生成，三个文件均逐字节一致。知道训练模板和图之后仍可能从自然语言推断部分组别，盲化只隐藏显式字段和原始顺序。NTM 由 Vanilla 派生，不能把两个版本作为彼此完全独立的样本。

## 评分协议

预测必须与投影严格同序，UTF-8 JSONL 每行一个候选字符串数组，元素非空且不得重复。空数组表示拒答。不得从候选数组自行推断新标签或按答案改排序。首项命中按原始字面值是否在参考集合判定，完整集合要求候选集合和参考集合相等。单题 F1 为两倍交集大小除以两集合大小之和，拒答记 0。宏平均按题平均，微平均先汇总交集与两侧总数。另保留同一来源两种问法的成对统计。只在完整预测文件和实现摘要封存后由独立资料方运行。

meta_score.py 复核预测摘要、排列承诺、投影及逐行对齐，输出聚合统计。实现摘要来自模型方声明，用来标识实验，不能单独证明预测确由该程序产生。meta_checks.py 使用完全人工的等规模符号文件核查接口，拒绝错误排列、改写投影、错误预测摘要、缺行和重复项。上述检查不运行模型，也不接触实际答案。

## 语音资源

作者目录列出四个含 MP3 的 tar.gz 和十个 NPZ，合计 18939229096 字节。匿名分段读取显示四个压缩归档前部均有 MP3 成员，十个 NPZ 首成员均为数值型 NPY。六个 dev 与 test 特征中央目录核验为从零编号。音频与特征只做结构探查。四个 MP3 归档的各 256 KiB 前段共得到 112 个完整成员，均检测到相邻 MPEG Layer III 帧。十个 NPZ 各 256 KiB 前段共得到 110 个完整成员，均通过 CRC、矩阵大小、有限值及非恒定检查。分段摘要不等于整个归档的校验值。没有下载或认证全部语音库，不根据这些检查评价清晰度、听懂率、识别准确率、语音与语义配对正确性。

## 复现

Python 3.10 以上，使用标准库。可先执行完全合成的两个检查。重新取作者数据会建立新的私有临时目录，默认不在当前工作区写数据。归档探查在正常匿名公共下载提示后只取有界范围。遇到访问要求或格式不符应停止该项。

```sh
python3 -I -B meta_checks.py
python3 -I -B meta_score.py --synthetic-only
python3 -I -B meta_snapshot.py --only-text
python3 -I -B meta_snapshot.py --text-and-range-probes
```

复现实验只需任选一个下载命令。私有目录中的 source 子目录为 SOURCE。由可信资料方创建一个新的 OWNER 私有目录与一份新的 32 字节随机排序种子，保存为 ordering.bin。复制 meta_text_pins.json 为 OWNER 中的 projection_inputs.json。以下步骤由资料方在预测进程之外执行。

```sh
umask 077
python3 -I -B meta_project.py "$SOURCE" "$OWNER/projection_inputs.json" "$OWNER/ordering.bin" "$FRESH" > "$OWNER/receipt.json"
python3 -I -B meta_audit.py "$SOURCE" "$OWNER/projection_inputs.json" "$OWNER/structure.json"
python3 -I -B meta_score.py --score-sealed "$SOURCE" "$OWNER" "$FRESH/blind_questions.jsonl" "$PREDICTIONS" "$PREDICTION_SHA256" "$PROGRAM_SHA256"
```

独立新排序会产生新的承诺和输入顺序。本包不含原始问题、答案、逐条图数据、模板、语音、私有排序种子或预测。这里验证的是独立构造和核对接口。若同一宿主上其他进程拥有同一账户权限，单靠目录分离不能证明强制访问隔离。
