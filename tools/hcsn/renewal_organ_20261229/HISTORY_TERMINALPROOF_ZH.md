# 可训练编码器终端归档的远端完整性复核

[原终验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa537cf857af196bf71187ba2fe1c858153294e4/qualification/hcsn_recurrent_boundary_20261128/trainable_encoder/final_audit/README.zh.md) 在当时记录终端清单不可取得，并留下本地封存的 212,185,395 字节及 SHA-256。复核在[可读的固定树](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1928acd31ef198bad1a4431d0fdb9bdb37035253/qualification/hcsn_recurrent_boundary_20261128/trainable_encoder/results/archives) 逐片取回内容，终端包的拼接长度和摘要与原终验、本树清单三方相符。此前未确认的远端字节完整性在这个快照上已经得到验证。原验收中未通过的科学优势门仍然不变。

| 清单 | 对象序号 | 片数 | 字节数 | 拼接 SHA-256 |
|---|---|---:|---:|---|
| R9175 terminal | P5977–6861 | 885 | 212,185,395 | f4b0509be26c7558b9525e3c8422311598267496ada69d28644166a8919affa1 |
| R9176 time2600 | P7061–7260 | 200 | 47,868,685 | 293e3fb71192a46f4aba425a7ddde4834a8763ac1952c0020ca0d25eb90662cb |
| R9177 time900 | P7261–7460 | 200 | 47,790,300 | 2cb1713af22d6ee18adc8b5057464a547227ac476437f95cb997ec28ff1a7783 |

本次只读路径，按清单顺序将 Git 返回的 Base64 解成原始字节。逐件重算 Git blob 身份、字节数、分片 SHA-256，再按同一顺序持续更新整包的 SHA-256。终止位置、总字节数和最终摘要状态字见脚本。新增 1,285 个不同载荷对象，共 307,844,380 字节。三个清单原已计过。此前核验的两个时点共 396 片和独立标量编辑 98 片均不重复计入。本编码器这一组的 1,779 个归档分片至此都有字节核验记录。覆盖率指外层对象身份和内容的核验进度。没有解压本批三个归档、加载权重、运行历史训练程序或复算其中的任务分数。清单所称 191、31 和 31 个内层文件的有效性仍待单独检查。

## 复算方式

映射工具从既有账本还原 Git 身份并检查包含前序工作的累计去重。目录 cache 使用 Git blob 身份作文件名，需包含三个清单和全部 1,285 个载荷。默认命令对每片及全包独立重算。附带结果使用第二条计算命令的回执模式，因为本次下载时已直接做流式字节核验，没有另存 308 MB 的包体。回执模式只能比较已记录的流式摘要、清单和索引，不能独立证明包体仍可取得。

~~~sh
python3 -I -B history_terminalproof_index.py ledger.jsonl history_batches_9366.json --output terminal_map.json --inventory terminal_gaps.json
python3 -I -B history_terminalproof.py terminal_map.json cache
python3 -I -B history_terminalproof.py terminal_map.json cache --receipt
~~~
