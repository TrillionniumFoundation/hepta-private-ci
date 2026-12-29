# HCSN 动态绑定盲测协议 v1

## 来源、许可与隔离

采用 Weston 等人的 *Towards AI-Complete Question Answering: A Set of Prerequisite Toy Tasks*。bAbI tasks data 版权归 Facebook, Inc. 所有，原数据目录中的 [LICENSE.txt](https://github.com/bgavran/DNC/blob/668a2f1ecc676748c68cedab78dd198aca190d3b/src/task_implementations/bAbI/tasks_1-20_v1-2/LICENSE.txt) 标注 CC BY 3.0 Unported。参考 [数据格式说明](https://github.com/bgavran/DNC/blob/668a2f1ecc676748c68cedab78dd198aca190d3b/src/task_implementations/bAbI/tasks_1-20_v1-2/README.txt) 及 [Facebook 任务生成器](https://github.com/facebookarchive/bAbI-tasks/tree/ccd8fd6af76d35346109e7bb5f7de9138d055e01)。生成器与镜像中的数据可能有版本差异。本实验拆分问题、标注与证据，另制一份实体改名的同构输入。只共享代码、汇总结果和摘要。

使用 GitHub 上 bgavran/DNC 的固定快照 668a2f1ecc676748c68cedab78dd198aca190d3b 内 src/task_implementations/bAbI/tasks_1-20_v1-2/en/。主样本的四个 Git blob 均与 sources.json 记录的另外四个镜像相符。冻结前仅核对目录元数据、文档、公开生成器和四个训练文件开头各 6、12、28、40 行，以辨明语法。不从训练数据统计、拟合或调参。测试文件内容须在模型与控制代码冻结、经确认后方可读取。所有数据留在本地。

## 固定范围

| 任务 | 问题 | 可观察信号 |
| --- | --- | --- |
| 1 | 某人目前在哪里 | 写入、按实体覆盖、忽略其他人 |
| 2 | 某物目前在哪里 | 拾取、携带、释放后保留位置 |
| 3 | 某物最近抵达指定地点前在哪里 | 连续相同地点压缩、跨地点历史关系 |
| 5 | 某次转交涉及谁或什么 | 最近的转出者、接收者、物品三元关系 |

任务 11、12、13 涉及指代、并列和复合指代，14 涉及时间次序，15、16 分别考查演绎和归纳。仅记录文件元数据，均不进入本轮样本。每个主任务按 README 预期完整保留 1,000 题，共 4,000 题，加上 4,000 个配对改名问题。主样本固定为 1、2、3、5 的顺序与各文件内部顺序，不筛选、不去重、不按得分排序。

## 输入和预测

将这四个原始文件置于 raw/en/，从协议所在目录运行以下命令。准备器核验 sources.json 与原始 Git blob，遇到格式错误或缺失时终止，禁止静默剔除样本。

```sh
python3 -B test_bind.py
python3 -B prepare_bind.py raw prepared
```

stories.json 和 renamed_stories.json 都是两层 JSON 数组。外层每项为独立故事，内层字符串为一句陈述或一个问题。删除原始行号、首尾空白、答案和证据，保留英文大小写及句末标点。遇到编号 1 新建故事。预测端只能接收单个版本的故事文本，必须逐句在线更新，每遇问号输出一个单词。问题只读，跨故事清空。模型不可访问未来事实、原任务编号、文件名中的任务标识、标签、支持行及改名映射。每个版本输出一个扁平 JSON 字符串数组，按问题出现的全局顺序排列。拒答用空串或 null 占位。

原版和改名版一一对应。重命名器对每个故事独立操作，引用首次出现的大写人名及定冠词后的名词，排除疑问词。取固定盐、零基故事号与小写词的 SHA-256，将整数依次按 26 取余 10 次映射为十个英文字母，保留首字母大小写。替换时不读答案、任务号和未来句。检查同故事内碰撞和原词冲突。由评分侧单独映射金标，另报改名答案未出现于先前文本的数量。此项检查实体重命名等变性，不能等同于干预事件后的因果推理。

## 控制与统计

symbolic_bind.py 独立使用规则解析和字典，没有统计权重。full 维护人员位置、物品持有者和当前位置，记入物品每次抵达某地前所在地点及转交关系的最后一次赋值。no_follow 停止随持有者移动更新物品。no_history 删除前驱地点表。last_fact 每条陈述前清空状态。无匹配时拒答。以 full 为示例，其他三个模式替换最后一个参数并更换文件名。

```sh
python3 -B symbolic_bind.py prepared/stories.json prepared/full.json full
python3 -B symbolic_bind.py prepared/renamed_stories.json prepared/full_renamed.json full
python3 -B score_bind.py prepared prepared/full.json prepared/full_renamed.json
```

每个版本按 strip 与 casefold 后精确匹配，分母固定，拒答和解析失败均计错。长度不齐即判整次输出无效。汇报各任务及总体题目准确率、所有问题都正确的故事数、原版与改名版同时正确数、改名后正确转错及错转正确数。改名保持率的分母为原版正确题数。等变率要求原答案非空、对应实体存在且改名输出相符，分母为全部题。另按已见事实条数和最后支持事实之后的无关陈述数分组，支持信息仅限评分阶段。provenance.json 依次记录任务号、零基全局故事号、故事内行号、原文件行号、支持行数组、最后支持句后陈述数和此前陈述总数。

本组公开、合成、固定模板问答可检查动态记忆的特定读写行为，不能证明开放域语言泛化、长期编辑回滚、跨域自主学习或递归自改进。直接根据语法设计的程序很可能具有较强表现。归因需与字典基线、改名和消融结果同时比较。公开题库也无法排除任何既有模型预训练时的接触。
