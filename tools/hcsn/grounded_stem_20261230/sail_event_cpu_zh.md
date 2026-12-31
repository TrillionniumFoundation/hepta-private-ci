# 用 24 层的实际读出参与事件搜索

[直接写入的事件策略](sail_event_zh.md)在原 0.1B 子代上分化成一个临时实体。8×16 预定整数由 24 个块后的读出恢复，随后才启动 Node 搜索。英文语法、观测谓词和候选搜索仍由宿主负责。候选脚本要求读回值严格与约定表相同，故该入口用于检验预定权重，不能作为任意模型的评测器。

[执行回执](sail_event_cpu.json)对全部 701 条路线重新生成提案，Jelly、L、Grid 的提案摘要及动作与末姿态摘要各自等于先前的独立记录。在真实 HIA VM 中分别执行 2189、1803、1372 次，含每图 8 次全表核对，共 5364 次无拒绝。总动作 3845 个。实际子代为 837ec1aa，解码最大误差低于 0.000051，另有 2382 个旧查询在本 CPU 上按字节保留。所有临时提案已删，未操作真实终端。

[独立 Node 覆盖核对](sail_event_node.json)也按原指令另外生成本地候选，复算所有三图的 sail_long、sail_event_cover 和联合 sail_support。摘要全部相同。只以候选覆盖计，原九路找不到的正确整段多了 14 条。直接采用新候选的非空整段正确从 113 降到 103。只有在改用真值模拟的外部见证下，才观察到[额外 15 条](sail_support_zh.md)，不能用于自动选择。没有根据新结果重改原预案的评分或替换旧方案。三图均为已见开发数据。

复跑时使用[两张验证图](sail_physical_zh.md)相同的 Linux 环境及第三张开发图，私有目录 NAV 内为 jelly.blind、l.blind 和 grid.blind，仅给该程序分离后的盲输入。

```sh
sha256sum -c sail_event_cpu.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB sail_event_physical.py "$CHILD" "$NAV" | cmp - sail_event_cpu.json
```
