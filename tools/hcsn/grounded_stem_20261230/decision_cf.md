# 逐臂重放 MiniWoB++ 与原生 Decision 五项核验

**新种子下，完整任务成功 50/50，平均单步遗憾 0，本地五项结构核验 50/50，正式获准 0 个角色。** 选择范围限于五个熟悉的页面模板和离线临时浏览器。没有启用产品服务或操作实际用户设备。

## 逐任务结果

| 页面 | 初态 | 一轮备选数 | 一轮超时数 | 首个可见控件成功 | 全拒答成功 | 模型成功 | 可达最优成功 | 原始遗憾总和 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| click-button | 10 | 53 | 33 | 3 | 0 | 10 | 10 | 0 |
| click-link | 10 | 55 | 10 | 3 | 0 | 10 | 10 | 0 |
| click-tab | 10 | 40 | 10 | 2 | 0 | 10 | 10 | 0 |
| click-test-2 | 10 | 30 | 10 | 10 | 0 | 10 | 10 | 0 |
| click-test-transfer | 10 | 30 | 10 | 0 | 0 | 10 | 10 | 0 |
| 总计 | 50 | 208 | 73 | 18 | 0 | 50 | 50 | 0 |

共 50 个不同的观察摘要。原生选择在首个臂执行前封存，摘要为 `e539da524d55b8036053f3d3a6fe9a2d432113f172d83431521275ff5ef5e389`。每轮穷举 208 个动作，其中包含 50 次无操作。两轮穷举以及所选臂第三轮复跑的原始观察、终局、收益和超时标记逐项一致。466 个终局来自同一批 50 个初态，不能当作 466 个独立任务。

## 五项同窗口观测

| 指标 | 实测口径 | 等权平均 |
|---|---|---:|
| DecisionRegret | 逐例最高原始收益减去所选臂原始收益，未截断成二值正确率 | 0，Q32 原始总和 0 |
| DecisionPropensity | 所选槽位的原生策略概率 | 1,000,000 ppm |
| DecisionCoverage | 选择控件的初态比例 | 1,000,000 ppm |
| DecisionAbstention | 选择无操作的初态比例 | 0 ppm |
| DecisionTaskSuccess | 原网页已终止且原始奖励恰为 1 | 1,000,000 ppm |

原始奖励为 +1 或 −1，因此单条遗憾可以等于 2。以相同全臂实测结果复算，首控件策略的原始总遗憾为 64，全拒答为 100。这些基线无须训练或追加试次。

全部 50 个页面都有一个可点击的成功选项。这一组没有应当拒绝的题目，无法证明拒答质量、开放任务迁移或多步规划能力。先前 100 条含负例的单步诊断仍为 44/100，两组不可合并或直接比较。

50 条提交后冷开重放全部一致。原生验证器逐项删除五项实测值共拒绝 250 次，跨样本重用、将联合工件换回只有 VM 的工件、篡改整体证据各拒绝 50 次。完整回执每次复读保持幂等。原生端检测的动作槽位对应 50 次子头和相同数量的母头 VM 读出。

## 测量边界

[采样前冻结协议与清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15fba21b446bcdcaafa4f9f69bd7e17477a5c11a/tools/hcsn/grounded_stem_20261230) 指定五个已知页面模板、十个新种子和固定动作空间。使用 [MiniWoB++ 固定来源](https://github.com/Farama-Foundation/miniwob-plusplus/tree/9817e4c9618092f2db8962e13690ed718d3f4db8/miniwob/html) 与原网页终局。记一次鼠标点击原观察器每个可见控件指定的坐标为一个备选行动，另计一个无操作。含不同位置的同名控件及点后没有立即终止的输入框。没有枚举每个像素、键盘或连续动作。拒答按原网页等待十秒取原始超时奖励，计时器未改写。

`decision_cf_browser.py` 离线新建临时浏览器。只提取原 `lab.py` 两个常量，不导入策略或检查题目答案。所有原始观察先供 `decision_cf.rs` 的 Rust 三库途径逐例调用 HIA v9，先完成提交、封存全部选择，之后独立从新进程运行两轮全臂穷举。两轮全臂进程均不接收模型选择。最后一轮只复跑实际选择。每个臂在全新的浏览器上下文验证开局完整观察相同，再取页面终止位、原始收益和是否自然超时。

输入保留题面、可见节点与段落。每三个 UTF-8 字节无损打包进一个 Q24 通道，512 维。原网页策略、母子头、分数和阈值均冻结。读出宽度为九个点击槽及一个拒答槽。选择由 `prepare_cell_step`、`infer_cell_with_clock`、`decide_cell` 与 `commit_cell_step` 依次产生。网页手工特征和角色分派由宿主处理，HIA VM 计算子头和母头。该试验未接入大档 F32 载荷，也未证明长期自主更新。

## 复核级别

Rust 关账重开后，逐条核验两遍全臂、第三遍实际选择和观察摘要。Python 端另算相同的五项值。每次调用以实际 VM 工件和归属该请求的终局记录为联合工件，绑定已提交决定、策略、代际与检查点。原生 `CellRoleMetricReceiptV1` 的每一项均有一个独立试次，报告用整个窗口的总和与 50 作分母。实际选择概率来自原生确定性策略，无法反映探索性或校准质量。

原 [Hepta 固定三库](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs) 的 `check_role_metrics` 核对身份与结构。它不核验收益是否真实，也不替外部业主定义遗憾的效用、最低样本量或阈值。因此另由穷举器与主机核算数值。宿主和评分器均由本研究维护，进程隔离无法建立外部主体独立性。夹具的两项校准上限仍被上一批 ECE 545,472 ppm、FAR 520,000 ppm 分别触发。影子配置沿用 `decision_port.md` 的完整类型记录范围，没有重新拟合。未运行正式准入、修改生产阈值或取得设备权限。

## 复现

使用 Linux、Rust/Cargo 1.101.0、Python、NumPy 和 Playwright 1.62.0。按 `interfaces.md` 准备 Hepta HIA v9，按 `decision_port.md` 准备原 Rust 源。令 MW_HTML 指向包含 miniwob 子目录的原始 HTML 根，并令 CHROMIUM 指向本地可执行文件。本次 Chromium 二进制 SHA-256 为 `78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121`。

```bash
src=tools/hcsn/grounded_stem_20261230
(cd "$src" && sha256sum -c DECISION_CF_FROZEN.sha256 && sha256sum -c DECISION_CF_RUNNER.sha256)
python -B "$src/decision_cf.py" --verify --work "$src"
python -B "$src/test_decision_cf.py" -v
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
tmp=$(mktemp -d)
python -B "$src/decision_cf.py" --source "$HEPTA_SOURCE" --vm "$HEPTA_VM" \
  --html "$MW_HTML" --work "$tmp/new"
cmp "$src/decision_cf_rows.jsonl" "$tmp/new/decision_cf_rows.jsonl"
```

`--verify` 仅核对已发布逐例结果和汇总。完整命令重新执行所有推理与实际点击，并保留本地临时观察和原生日志。时间及资源开销进入原始回执，每次运行的 `role_receipts_run_specific` 会变化。不同浏览器或字体可能改变可见性及点位，不能把这种差异当成模型改进。

