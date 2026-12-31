# SQA 独立核分与上界

按 113e4dba 的 SQA_PLAN_ZH.md 编写。只在 train1 投影及人工数据上运行。没有读原压缩包、开发或测试文件。脚本依赖 Python 3.10 以上的标准库，无运行时模型依赖。

## 重放

以下命令在本目录运行。替换训练目录即可在另一台装有相同投影的机器上复核。

```sh
python3 -I -B review_checks.py ../../train1 | cmp - check_aggregates.json
python3 -I -B review_oracle.py ../../train1 | cmp - oracle_train.json
python3 -I -B review_cli.py ../../train1 | cmp - cli_checks.json
python3 -I -B review_score.py CONFIG.json
```

最后一条命令按配置读封存文件，向标准输出写一个聚合 JSON。CONFIG 的结构如下，路径相对于进程工作目录。此处是输入示意，散列占位需换成真实的 64 位十六进制字符串。

```json
{
  "train":"train1",
  "panels":[
    {"split":"train","data":"train1","input_sha256":"...",
     "arms":{"seed":"seed.jsonl","edited":"edited.jsonl","base":"base.jsonl","last":"last.jsonl","host":"host.jsonl"},
     "sha256":{"seed":"...","edited":"...","base":"...","last":"...","host":"..."}}
  ],
  "plan":{"final":"edited","initial":"seed","static":"base","previous":"last","linear":"host",
          "pairs":["edited/seed"],"generations":["seed","edited"]}
}
```

可由 Python 调用 `review_score.score(train,panels,plan)`。只允许一个训练控制面板，或封存后同时给出 dev 和 test 两项。正式评分需要相同臂集合、每臂预测原字节 SHA256 和两份输入原字节 SHA256，均在读留出参考前核对。若已有独立密封的参考摘要可在每项加 key_sha256。每份 data 目录须有 input.jsonl、key.jsonl、audit.json，核分器校验这些文件的相互摘要、官方归档标识、轮次分母和尺寸。操作者仍需核实配置里的摘要确实来自预先提交的密封记录。

## 指标和拒绝

每整行对齐一段对话，各问的零基坐标在集合去重后比较。表头参与表身份，不占数据行下标。空答案可计，超界、布尔值、浮点、缺行、缺轮、列表形状错和 SHA 不符均拒绝。相同显示文字不能抵消行号错误。若互换两个长度相同且坐标合法的对话，单看 JSON 形状无法判断，需绑定原有顺序和预测摘要。合成例互换后少答对四问。

主门检验 edited 相对 seed 在两区的整段和逐问是否分别都严格净增，再将内容完全相同的表跨区合组。按表内整段正确数差的正负各投一票，零差弃权，保留平局数。记胜负合计 n，较小票数 m。双侧精确 p 为 min(1, 2 Σ[j=0…m] C(n,j)/2ⁿ)，用有理数检查 p < 1/20。无非平局时 p=1。表间独立和零假设下可交换均为条件。另报每表正确率的等权均值。主门不包含其余探索项。

每个 pair 的左臂作新版本，loss 表示右对左错，gain 表示右错左对，分别计算逐问、整段、首问、后续、训练未见及重复分组。slices 与 position 的双元是 [分母, 正确数]。转移 01 表示前错今对，10 表示前对今错。recovered_after_any_error 指有 01 的对话，lost_then_recovered 要求先对、转错再恢复。history 单列历代任一旧正确被破坏、恢复和至末代仍缺失的数量。没有样本的切片省略，门返回 null。重复按原字符串精确匹配，不折叠空白或大小写。distinct_input_scores 分列按首次记录计和每个不同输入等权两种结果。same_input_checks 仅能证伪某种确定性输入假设，不能证明没有使用后文。

## 训练控制

训练 692 种表、4257 段和 12276 问。固定首格命中 283 问、整段为零。空集全错。人工核验枚举 n≤12 的全部符号模式，共 91 个胜负组。另有 22 项无效输入拒绝，覆盖跨区先合表后投票、整段改进但逐问不增、同文错行、历史丢失再恢复及 CLI 身份失配。

整段确定性上界通过每表内的冲突图计算。给定可见输入表示，若整段全对，则上一问预测必等于上一问参考。先剔除段内相同输入要求不同输出者，再将要求互斥的两段连边。任意同时全对的对话集必须互相兼容。反之对独立集的约束逐项赋值，沿对话归纳可全部满足。故最大独立集大小就是在该样本上任意确定性查表的可达上界。仅当前问和表、另给上一轮行集、另给上一轮坐标集、给完整已见问题前缀四种上界分别是 4233、4244、4245、4247。前缀树自底向上逐问择优给出同一末项。此处可利用训练参考证明可达性，不将它当成模型准确率或留出泛化。

所有交付物只保留程序和聚合量，不带原始表、问句、参考及逐项预测。
