# 同一小组重新选端，新题平均上升并未保住每种语言

[计分前规则](MASSIVE_TRANSFER_PLAN.md) · [选择与 30 个动作摘要](mass_transfer.json) · [对偶实现](mass_transfer.mjs) · [原始空间复核](mass_transfer.py) · [逐边逐语言结果](mass_transfer_score.json) · [交并证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3be252875e681b7f57c4532f755169ecae865fa9/qualification/trajectory-useful-learning/PAIRED_ADMISSION.md)

使用[前两批材料](MASSIVE_MENU.md)，由三位教师的原先菜单分数独立恢复 114 个完整示范。训练端仍是四种语言。每组都从相同的 2P 名称先验拟合全局岭读出，惩罚为 64。两种实现分别从原始正规方程与对偶 Cholesky 求解，两组输入共 15×4520=67800 个预测的 30 份摘要全部相等，四端全选与既有结果相等。重新部署并不等于新的学习事件。

### 先固定 232 个第一批问题上的部署

按[子集约束](MASSIVE_ROLLOUT.md)穷举 1,750,329 个配置。E5 第一批没有严格可行解。把每边每语言的整数退步上限放宽到 9 时有 14,586 个可行解。最优总数 9452，最大单集合短缺 5。选中的在线集合按 1 至 15 依次为 1、2、2、4、4、2、2、8、8、10、8、8、8、8、15。

可直接证明上限 8 不可能。可用集合 3 必须覆盖 2 的中文 120 减 8，其可用子集只剩 2。集合 9 必须覆盖 8 的中文 116 和阿拉伯语 96 各减 8，排除 1 和 9，只剩 8。因此 11 至少要有中文 112 和阿拉伯语 88。11 的非空子集中仅 2、8、10 达到这两项。三者分别在中文或阿拉伯语比全选至少高 9，而 11 下一步可以直接到 15，故矛盾。该下界连同一套达到 9 的可行方案即可证明最小放宽量。

### 再开 220 个第二批题目

题号互不重叠。六个语言各 220 题。每行的总数等权加总 15 个可用集合，重复使用了相同题目。最差为单条边、单种语言的成功数改变量。只有两端选择同一个模型才豁免检验。

|规则|总数|相对全选|实际换模型的边 / 28|有退步的边|退步分量|最差|单侧通过 / 需检验|
|---|---:|---:|---:|---:|---:|---:|---:|
|全选|9715|0|28|26|63|−7|5 / 168|
|沿用 M 表部署|9655|−60|24|20|58|−12|5 / 144|
|第一批 E5 最少放宽|9740|+25|17|15|48|−9|6 / 102|

移除 11 条先前重文后共 1309 条。三种总数为 9634、9578、9663。第一批选出的模型在 4→6 与 5→7 上都由训练端 4 切到 2，葡萄牙语同为救回 4 条、失去 13 条。两次是同一个比较。本次最大单集合相对全选损失已从第一批的 5 扩大到 23。15 条有退步的边占实际换模型边的 15/17，不能把未切换当成学到了更稳的模型。

三项均未通过固定策略的整体检验。没有总体无损承诺。标签取自已知公开档案，完整动作先于[二次计分](mass_transfer_score.mjs)锁定，不能逆转上游已有总体成绩。Python 端预先存在的面板文件有完整元数据，程序只利用训练、第一批标签及四端动作摘要核对部署选择。分别使用桌面 Node 22.24.0 与另一主机的 NumPy 求解。Node 及独立 V8 评分逐项相同。复核在本目录运行，PUBLIC_MODULES 取上文 Chain 固定提交的 qualification/trajectory-useful-learning。

```bash
node "$PUBLIC_MODULES/test_paired_admission.mjs"
node mass_rollout.mjs "$PUBLIC_MODULES"
node test_mass_transfer.mjs "$MASS"
node mass_transfer_score.mjs "$MASS" "$PUBLIC_MODULES"
cd ..
OPENBLAS_NUM_THREADS=1 python -B -m recheck.mass_transfer "$MASS" | python -c 'import json,sys; assert json.load(sys.stdin)==json.load(open("recheck/mass_transfer.json"))'
```
