# 已冻结权重的 Session 接入真实私有 xcalc：限定结果

## 完成了什么

本轮把已有 `object_tasks.Session`、HIA 原生 `NativeIntegerCell` 以及继承的 F32 几何头接到了真正运行的 X.Org xcalc。它在新建的私有 Xvfb 显示器中执行鼠标事件，读取真实 LCD 像素和该应用的 PRIMARY 选区；没有连接用户主显示器、浏览器、手机或其他应用，没有安装依赖。

这是从当前 Session 的模拟 Frame 环境走到真实临时应用的一项接线。旧 programmed_stem 分支本来已有真实计算器任务，本轮复用其隔离、窗口和像素适配器，没有把旧成果重新算成新研究，也没有引入它的 Controller、Executor 或自然语言解析器。

本轮没有重新编译或改变父/子权重。此前显式编辑只改变 strict→recovery 所需的四个整数系数，point bytes 保持不变；这里读取两份已冻结的模型文件及已资格验证的两份原生包。父和子之间的实际行为区别因此来自已有的权重分化。

## 实际动作链路

1. 观察器查询私有显示器真实窗口树，以固定 XCalc 资源绑定按钮标签和 UID。Frame 坐标取自实际控件几何。
2. 原 Session 选择唯一目标，原生 HIA ProgramCell 决定 act / wait / stop / complete；几何头根据矩形生成点。继承的分数约为 0.1、0.3，不是旧适配器的居中点击。
3. 适配器将 proposal.point 向下取整成像素坐标，要求严格落在目标 widget 内，并沿 X 窗口层级检查应用与 widget 身份。
4. 发送鼠标事件前，原 Session 重验同一提案与当前 Frame，新鲜度仍为冻结的 250 毫秒；API 起点再次检查年龄，随后仅在私有 X 连接上调用 XTest。
5. 动作后的真实新 Frame 先送回 pending Session；实际 LCD 双读到请求数字才反馈 verified。只有执行器明确抑制了派发，且实际像素与文本均未改变，才反馈 no_effect。有效双读却不满足这些条件时反馈 uncertain。

测试宿主另负责校准、AC 清零和读取选区所需点击；这些动作不算作细胞自己计划的任务动作，成本单列。没有建立新的生产 Cell owner；直接参考控制器只存在于这个有限实验的对照臂。

## 预先冻结的范围

固定 6 种条件 × 2 个真实窗口尺寸 × 3 个策略，共 36 次运行：正常、一次抑制点击、持续抑制点击、首帧标签歧义注入、真实等待导致首帧过期、提案后真实等待导致重验拒绝。

目标分别为按钮 7、3、8、4、6、9，均从 AC 显示零开始。每个 Session 最多两次提案尝试。过期由实际等待 0.3 秒制造，不是倒填 observed_ns。三臂按固定轮换顺序执行；第二窗口反转顺序。

歧义是显式感知故障：真实按钮 1 的对象记录被错误标成同一个目标数字，另一个真实目标记录仍在。它验证双候选时拒绝动作，不证明 xcalc 本身存在歧义，也不证明通用视觉已能消除歧义。

`expired_proposal` 是一个拒绝探针：没有任务事件派发，原 owner 的 pending 提案保持不变；它不是成功任务，也没有证明完整 abort/recovery 流程。

协议 SHA256：`61f1d2d333681b4fba066b09e39dee309f74f7b219cd19988f88e93a969f090b`。20 个源/模型/协议输入的 SOURCE_LOCK SHA256：`7ddfd87f6a99a805853fd8ec4e00056b15a516a4cf61b1419cbdffb759c008bc`。

主审和另一代理在执行前只读审查同一冻结版本。15 个 Python 源只做语法编译检查，没有提前试跑模型或应用。之后仅启动一次矩阵，未改阈值、权重、源码，未自动重试。

## 实际结果

| 条件（每臂两个尺寸） | 严格父细胞完成 | 恢复子细胞完成 | 直接恢复完成 | 实际观察到的限定行为 |
|---|---:|---:|---:|---|
| 正常 | 2/2 | 2/2 | 2/2 | 数值点真实命中按钮，LCD 双读达到请求数字 |
| 一次抑制点击 | 0/2 | 2/2 | 2/2 | 父停止；子和直接参考在新观察后重试成功 |
| 持续抑制点击 | 0/2 | 0/2 | 0/2 | 父一次后停止；子与直接参考耗尽两次预算后停止 |
| 首帧标签歧义 | 2/2 | 2/2 | 2/2 | 首帧均不派发；下一唯一观察后成功 |
| 首帧真实过期 | 2/2 | 2/2 | 2/2 | 过期帧均不派发；新鲜观察后成功 |
| 提案后真实过期 | 0/2 | 0/2 | 0/2 | 重验拒绝，任务派发为零，pending 保持 |
| 合计 | 6/12 | 8/12 | 8/12 | 36 个有限行为合同都符合预案 |

“36 个合同符合”不是“36 个任务全部完成”。矩阵包含应失败、应拒绝和保持 pending 的条件。

| 计数 | 父 native | 子 native | 直接恢复 |
|---|---:|---:|---:|
| 运行次数 | 12 | 12 | 12 |
| 完成任务 | 6 | 8 | 8 |
| 提案 | 12 | 16 | 16 |
| 实际任务左击 | 6 | 8 | 8 |
| 明确抑制的派发 | 4 | 6 | 6 |
| 全部试验左击（含读取和清零） | 92 | 104 | 104 |
| 原生 forward 调用 | 48 | 62 | 0 |

恢复子相对父的差为：完成任务 +2/12、提案 +4、总左击 +12、native 调用 +14。直接恢复参考取得相同的有限结果与点击/提案计数；没有证据说明 HIA 在任务质量或实际点击成本上优于直接规则。HIA 原生调用自然不同，不能称三臂全部计算成本相同。

下面是对已观察计数的两种独立计价解释，不是预先校准的整体 NDU。若每次完成收益固定为 1，只给每个提案计相同非负成本 \(c\)，其余成本置零，则

\[
\Delta U_{\mathrm{proposal}}=\frac{2-4c}{12}.
\]

若改为仅按每次实际左击计成本 \(c\)，包括观察和清零所需点击，其余成本置零，则

\[
\Delta U_{\mathrm{click}}=\frac{2-12c}{12}.
\]

前者在 \(c<1/2\) 时为正，后者在 \(c<1/6\) 时为正；二者不能混为同一已标定收费模型。它们只适用于本矩阵等权汇总、指定收益和成本假设，不是自然用户任务分布的期望优势。

共 22 次任务左击、206 次选区读取左击、72 次 AC 清零左击，加 36 次校准点击，总计 336 次。206 次实际观察均被独立结果检查器从保存的原始 LCD bit 图再次解码并核对选区文本。

首个应用窗口实际为 226×394，LCD 为 186×17；第二个进程窗口实际为 300×500，LCD 为 248×22。第一次校准的 11 字号码本原样用于第二进程，没有根据试验结果调整。

worker 从校准/应用运行开始到矩阵结束用时 11.61954576 秒。它不含先前原生包构建，也不含 worker 启动前的冷包加载和后续归档；一次小矩阵的墙钟时间不能解释为一般性能优势。

## 来源、原件与自动检查边界

复用源固定在 [programmed_stem a0e94a4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a0e94a4a833cf4b0b93ec855ccab4b99f5623b06/tools/hcsn/programmed_stem_20261230/action_live)。三个 vendor 文件逐字节保留；LCD 字符分割/校准从 reader.py 的对应片段改写，未导入旧任务解析器。

原有七个运行源逐字节匹配 [private-ci eb5e0863](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eb5e0863f4049e45f4e8072bb5865e10d8480bc4/tools/hcsn/program_cell_20261231/object_tasks)。父、子 model SHA256 分别为 `7c6a98def835452c386aa1edec91a5fe6e82d9e9dee20ba5a30abb35e01e471d`、`5da40d819cb8bbd9f6c68818f4b673bee73263fa3aa98710aef2ae0c0a9daf1c`。

两原生 program.so SHA256 分别为 `e70ec6b620ac98eca1483c898592ba3f8c464be75eea0301250f6a6ea750c79d`、`5bd273986ba6fd2ebc24bb3857868d0a0d956f3b527aa908fa78c9fbe436d37e`。本轮核对包、源、模型、安装依赖和协议身份；没有静默回退到 dense forward。

实际运行 job：`1a2d4490bae-5600-3a17`，首次执行 exit 0。原始 TRACE.jsonl 为 935,503 字节，SHA256 `474cf49fdd2aa39c095e0434c2ae7693a85e7a932bb57dd7bb2a799a0386e1b3`。完整 12 文件归档为 48,372 字节，SHA256 `f120ac45b980fbb7d88a3fd4d7de7f7563aa605d6574ed2ae0bc5123c04632f0`。归档保留部分结果文件、所有实际 pixel/selection/Frame/dispatch 记录、原 stdout/stderr、协议与输入锁。

结果检查器不导入模型、Session、选择网络或适配器。它检查原像素身份、重新解码、Frame 年龄、派发计数、36 条结果合同及子/直接参考行为投影。它没有独立重演全部 owner_feedback，也没有自动证明每条 point→raster→widget 的完整绑定；这两项由冻结源码和原始轨迹支撑，不能扩大自动核验范围。

像素与 PRIMARY 是同一个应用的两种观察，不是两个独立业务真相源。未知字符、二者不一致等读回异常会使 LCD.read 抛出并终止整个 worker；本次没有触发这些异常，不能称已验证该异常经过 Session uncertain→stop 的完整分支。

## 发布与复现

HANDOFF.json 列出 14 个新增文件，四个阶段分别为 408、260、350、102 行；入口 run.py 最后安装。七个既有运行源不改。这里只声明最终组合完成一次实际矩阵，不宣称任何中间阶段已单独测试。

既有两份 native 包只读复用。本次源保存在 ROG `/home/qian-qi/work/hcsn-rsi-20270101-26aed7e827ca/xcalc-session-current-v1/source`，原证据在其相邻 `evidence_attempt1`；本地候选与逐字节证据在 `/workspace/scratch/26aed7e827ca/xcalc_session_candidate_v1`。新运行必须指定另一个不存在的输出目录，不能覆盖本次证据。

```bash
/usr/bin/python3 -I -B /home/qian-qi/work/hcsn-rsi-20270101-26aed7e827ca/xcalc-session-current-v1/source/tools/hcsn/program_cell_20261231/object_tasks/xcalc_live/run.py \
  --output /home/qian-qi/work/hcsn-rsi-20270101-26aed7e827ca/xcalc-session-current-v1/evidence_new_run \
  --parent-native /home/qian-qi/work/hcsn-object-hia-26aed7-v1/qualification/object_0 \
  --child-native /home/qian-qi/work/hcsn-object-hia-26aed7-v1/qualification/object_1
```

上述命令只是复现说明，本交付没有再执行它。无需 GPU；依赖缺失或身份变化直接失败，不自动安装。

## 仍然没有完成的部分

关闭的具体缺口是“当前 object_tasks Session 的冻结 native 父/子模型尚无真实应用接线”。仍未完成通用视觉/语义、多步开放任务、跨应用与手机控制，以及自主权重编辑的完整 RSI。按钮语义来自已知资源表，数字来自 11 字号校准；Pair 联合 belief 没有被假装接成 UI 成功率。本阶段既未把整套 stem 降为 16 维，也没有把有限协议结果称作 foundation model 完成。
