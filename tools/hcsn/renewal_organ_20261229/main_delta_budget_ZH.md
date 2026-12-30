# 主线后续九次提交与共享预算的数值下界

[fb36589 到 4c8fa72](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/fb36589a2dd7718d23bc1ec648ef469daf5517db...4c8fa723be90f21e03e30f4b4538df6048e3f9b4) 又有九个提交，37 条新增、1 条修改，全在 research/wsp_checkpoint_bridge_20261229_c072，未改变 HCSN 路径统计。与 main_delta_ZH.md 的清单按路径合并，起点 b5b4cf1 至 4c8fa72 共 300 个提交、1,498 条净变动，新增 1,497、修改 1，仍为 236 条路径大小写不敏感命中。第七次主线回读 62b3f01 至 4c8fa72 共 164 个提交、672 条净变动，670 新增、2 修改。研究分支仍按 8a7af38 固定。只读端点比较不包含期间已撤销的编辑。

## 明确的恢复窗口

[受控新进程恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/research/wsp_checkpoint_bridge_20261229_c072/controlled_fresh_process_recovery/RESULT.public.json)中，候选已确认，第一阶段原生进程正常结束，控制端预定退出码 76，存活协调者启动另一组进程。原生 patch 和 restore 各调用一次。记录中原件与恢复件 SHA-256 相同，上游报告 9,988 字节全等。新模型和 HIA 调用均为零，未激活生产版本。与先前的质量拒绝应分别记录，本轮没有把新鲜质量判断、任意崩溃、断电、未知写入状态合并验证。

## 局部编辑的要价下界

[上游设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/research/wsp_checkpoint_bridge_20261229_c072/PRICE_COMMON_BUDGET_SCALE_DERIVATION_ZH.md)给出粗界与一次、二次分项界的符号推导。这里从[已发布的 31 行区间](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/RESULT.public.json)独立数值化，并补入两层不可重复支出的限制。范围仅限固定历史缓存、固定 ACT 支出与合并实数权重外包络。没有运行新模型或寻找候选。

以 s≥1 表示层范数及全局范数限额同时放大倍数。T 是原全局平方限额，a 是固定 ACT 占用量，E=T−a。由公开预算有理数验证，原第一层半径平方是 E，原头层半径平方 C₃ 是头层自身的平方限额。令 x、y 为实际第一层与头层扰动范数各除原半径，r=C₃/E，γ²=(s²T−a)/E。保留两层共享预算，放宽第一层自身上限，则

\[
x^2+r y^2\leq \gamma^2,\qquad 0\leq y\leq s\leq\gamma.
\]

设 M 是原错误竞争类间隔下端，A、B、C 分别是 W1 项、头项、交叉项的公开上端。四个数都共用 2¹²⁸ 分母。由[加权全层界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c8fa723be90f21e03e30f4b4538df6048e3f9b4/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/DESIGN_ZH.md)的全局导数估计，间隔下降量不超过 Ax+By+Cxy。给定 y 取 x 最大，得到

\[
g(y)=(A+Cy)\sqrt{\gamma^2-r y^2}+By,\qquad
g'(y)=B+\frac{C(\gamma^2-2r y^2)-A r y}{\sqrt{\gamma^2-r y^2}}.
\]

按公开有理数逐行验证 2r<1 且 B²(1−r)≥A²r²。因此 g′(y)≥B−Ar/√(1−r)≥0，放宽域中最大值在 y=s。若满足

\[
M-Bs>0,\qquad (M-Bs)^2>(A+Cs)^2(\gamma^2-rs^2),
\]

则这一行无法纠正。右侧非负并随 s 不减。原粗界比较 (A+B+C)γ² 与 M，分项界比较 (A+B)γ+Cγ² 与 M。脚本先判正号再平方，逐行以有理数二分。对每条界在间距 10⁻¹² 的格点上保留相邻两端，低端仍被排除，高端仅表示该界不再排除。表中只取低端。

| 必要条件 | 纠正任一行须严格大于 | 纠正全部行须严格大于 |
|---|---:|---:|
| 同倍粗界 | 1.365001990230 | 1.625594759379 |
| 分项界 | 1.852239340562 | 2.622990759117 |
| 共享预算界 | 1.853850970059 | 2.625260304330 |

三种界最小均来自原行 0，最大来自原行 31。即使预算达到这些倍数，也不能推出存在纠正一个或多个样本的权重。实际约束还包含秩、支持、保护项和浮点路径。未改变编码输入时，可先做上述不可达性筛查。若编辑改变输入表示、任务或预算定义，旧界需重新建立。

## 文件

main_delta_followup.jsonl 记录新增区间的 38 项，私有及日志路径按原清单规则摘要化。main_delta_budget.py 内的 BOUND、RECOVERY 指向两个原件。按 Git blob ID 将原件置于缓存目录，运行下列命令复算。这里实测使用从连接器按固定提交取回的公开数值字段，未读取私有工件，复测入口会额外验证原文件大小和 Git 身份。main_delta_budget.json 的每行是原行号和三组格点端值，minima、maxima 各项依次为低端整数、高端整数和原行号。

```bash
python3 -I -B main_delta_budget.py --cache /path/to/git-blobs --output budget-replay.json
```

本轮又从固定提交读取 70,912 字节和 30,405 字节的两份原始公开数值记录，在 CPU 上复跑上述缓存入口。两项 Git 标识、第一项内容摘要和全部结果 JSON 核对通过。输出 3,505 字节，SHA-256 为 8cbda284475c37d3f520c41448f4ccea70f51038da1fd7df6c52fc35144645cc。
