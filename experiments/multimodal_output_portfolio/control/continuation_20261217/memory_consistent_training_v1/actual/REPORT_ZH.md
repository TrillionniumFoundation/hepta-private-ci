# 持久初态训练路由：实际完整梯度验证

正常 desktop 作业 `1a28fca6e47-774e-9830` 返回 succeeded、exit_code=0、完整持久日志，无超时、取消或自动重试。完整 [RESULT.json](RESULT.json)、[正常终态](normal_terminal.json) 和 [日志](normal_logs.json) 分别保存。

## 实际结果

| 项目 | 结果 |
| --- | --- |
| 旧模型与新默认 current-h | surrogate、全部生成器及初态梯度、调用记录相同 |
| memory 递归与独立 H2 展开 | surrogate、全部生成器及初态梯度、调用记录相同 |
| 显式 current-h 与 factorized | 前向标量/调用通过；factorized 没有完整梯度比较 |
| 原 Q3 文本头 | 两种 memory 实现各152个头与保存记录一致 |
| 初态解析链 | 24探针通过，最大绝对误差4.840378188541994e-9 |
| 实际调用 | 4280 head、504 policy、448 advance、64 initial、28 autograd，进入/返回对应 |
| propose 入口 | 三个 sentry 验证转发，在loss前停止；没有生成参数候选 |

每份完整梯度为827008个生成器词＋八个16维初态梯度，共3308544字节。旧/default两份SHA256均为 `d1256ef2e386ddf6a2bf1b60727d0c6693ddc65af87e12d44fc5721123c30b4d`；memory/unrolled均为 `f45a0302317d8275422df08446a4c04f5cd2b5b82ff363d5f6d4274e5498a30a`。程序实际比较完整字节；后继独立全量接收另记。

## 研究含义

持久初态c保留autograd图；文本head使用c，policy、非文本head和状态更新仍用动态h。冻结115个policy参数不切断其对h的链式导数。旧默认分支保持数值次序并通过实际完整梯度比较。

旧/default surrogate=0.7903329730033875，memory/unrolled=0.7903276681900024；这是固定权重下两个目标的值，不是训练收益。decoded quality、序列化feedback和整数counts与软目标仍有差异，真实参数更新必须另核完整实际生成树的CE与质量约束。

## 资源与原件

冻结源048c5453…、模型fc39ac08…、INPUT及120秒/1GiB/单CPU请求保持。参数、policy460字节和RNG未变。发布前采样wall24.722127557266504秒、CPU21.292019933000002秒、峰值RSS418615296字节。18输出合13887410字节，RESULT列其余17件的原字SHA。

421字节stderr为checkpoint范围检查的tensor转scalar提示，全文保留；并非持久初态detach。本报告发布时RESULT/正常终态已完整接收，18原件的独立接收进行中，完成后见full_reception索引。

没有更新已接受6d982f32…身份、执行新proposal或encoder forward、作科学准入。两份运行前独审和读者勘误在相邻peer_control与peer_io目录。
