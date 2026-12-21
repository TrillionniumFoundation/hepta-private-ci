# Video top8：单一有限假设的完整静态执行包

本包扩大的是同一 48 个互不相交视频 null 列的系数集合：由 ||c||₁≤1 改为 T₈(c)=最大的 8 个 |c_j| 之和≤1。原 L1 集合包含在新集合内；所有列、评分、fresh 梯度、θ₀ 半径、盒、四保护块、原 96 κ、三 λ 与 H/S 选择保持。它不是旧请求重放，也没有预先宣称共同可行点。

上一轮正常 producer 与完整 cold 已确定：保路由/反馈条件在三个候选上实测成立，但单个活跃视频行的内容改进不足，全部 93/96、无接受方向。扩充系数几何用于检验“旧 L1 预算过度集中到一列”这个具体假设。正的旧 restricted-model 下界不用于证明原非线性问题不可行。详见 EVIDENCE_UPDATE_ZH.md。

## 固定数学合同

新 LP 有 98 个变量 c(48)、r(48)、s、τ 和 244 行。96 行使用原 signed d=κ−Q(full93)，γ 与正 dyadic 行尺度保持原单位变换；随后是 r 非负、r+s≥±c、s 非负、Σr+8s≤1 和两个 τ 界。模型冗余筛零改用 top8 集合的支撑函数 h(a)=max(||a||∞,||a||₁/8)，不沿用旧 L1 筛零标志。

solver 仅调用一次。对返回的48个有符号 F64 c，用精确有理 T₈ 求一个统一除数，然后逐词向零导出 F64，保存符号、下溢和 exact domain 结果；不夹掉负系数。child 重新检查全部原单位 d、dbar primal 与合法弱 dual。父再次重算 4608 个原矩阵乘项，另精确核48系数平方和。composition 在原支持上构造唯一 D 并核其真实 represented 范数。所有未更新参数词直接从 full93 原字复制，包含 −0。

T₈ 集合等于 conv(B₁,(1/8)B∞)。对互不相交且每列范数≤ρ的 B，分解 c=u+v 可得 ||Bc||₂≤ρ(||u||₁+8||v||∞)≤ρ。8 是预先选定的二进制上界，**不是** ceil(sqrt(48))；METHOD_ERRATUM 保留原稿并纠正这个文字错误。F64 composition 与最终 F32 写入都在既有 1/1024 预留量及最终原点精确范数验收内处理，不能只凭三角界宣布通过。

## 三个点的身份不能混用

| 角色 | 固定 checkpoint |
| --- | --- |
| 原总范数中心 θ₀ | 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 |
| proposal、fresh VJP、X 与 signed d 来源；被拒绝的 full93 | acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6 |
| ROOT 保留的 partial quarter；仅提供 filter H/S | 129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38 |

固定模态顺序为 text、image、audio、video；实际改变只允许选中的 head3/video 支持。θF 当前仍为 null，未启动全局 NDU/mean/resource 三臂训练，也未加载 heldout。

## 完整代码与源闭包

SOURCE_CLOSURE.json 给出全部 20 个 producer 源、共 544042 B。只有三个科学源改变：child、norm/matrix/compose、parent。所有新源正文和完整双向差分均保留。共享 joint F32-primal/F64-adjoint 链、model、codec、tree、原质量 assessor、RoundContext 和 invariance helper 原字复用。

- parent：36b867586c2614941f0caee894985cfa49bfe7cf。
- norm：4bfbafa44a4554bb430ad4c7147e1828bf826837。
- child：b514efcdc2047c500930561bba2615b2ad1da4d9。
- INPUT：623fd7c432c362a28dd60fb17f60f9668a85ec99；38543 B，SHA256 205ed7f914e2e513f615923f4dd7b1e0de3625b92717bb5359990650531960f8。
- 独立冷验源：64a56e64e59de545866ac020e0a4a07e8085556d；按成功 cold-v3 作5hunk最小适配。

READING_BOUNDARIES_ZH.md 区分新源全文/差分、历史不可变复用、普通元数据检查和未做的科学执行。STATIC_METADATA 的224项检查覆盖源闭包、两处 cold INPUT 消费者、两 bootstrap 的完整 inline 和 stage 依赖，不把检查数当实际可执行性保证。

## ROOT 的实际顺序

1. 完整读取并接收 DELIVERY、source/delta/INPUT/PROCESS 及 T 独立 peer。任何阻断项先修正并保留前像。
2. 按 STAGE_PROCESS，把六个新完整 UTF8 对象与 STAGE_PLAN 正常传输到 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-v1/.transport；其余34个文件由已正常上一任务原字复制。不得将运输片段当源码。
3. ROOT 唯一执行 metadata stager。它创建40件、1,165,222 B，核21件既有输入和145件 bank，预后像全部相同。它不 import/执行科学源；完整请求序列化12420 B，stdin11355 B，在原载体上限内。
4. ROOT 再核当前 CPU5/单CPU/1GiB/swap0/nice15、原 Python/Torch 和已安装隔离 SciPy 环境、独占输出不存在，才执行 PROCESS.request 一次。请求 key 为 ndu-full-theta-phase1-video-top8-science-direct-H-v1；本包不自行 dispatch。
5. 正常 producer 必须完成48个新完整 F64 VJP、2304新收缩、一次 LP、一个 D、三个 λ 的24棵真实树及288行原质量。模型 flag 不短路实际评估。有限系数不可得或任何预算/准入失败保留完整原前缀，不自动换参数或追加运行。
6. ROOT 完整接收新 producer 原 terminal、RESULT、manifest 后，只填 COLD_INPUT_TEMPLATE 列明的11个实际字段。输出位置为 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-video-top8-cold-v1/actual_one。COLD_STAGE_TEMPLATE 给出固定15件绑定复制清单，source12件与producer精确闭包对齐。
7. 冻结 concrete cold INPUT/PROCESS 后唯一冷验全部三 checkpoint、24 archive、全部 assessment/endpoint/invariance/decision，不能只挑某一点。source中的一个 PRODUCER_INPUT_PIN 同时约束 INPUT 原字和 RESULT.input_sha256。
8. ROOT 完整接收 cold 与所有原门事实再作采用判断。原 H/S filter、固定排序与全部96质量共同可行条件不变；normal0本身不是 θF，更不是部署或全局最优。

本轮 producer 工作上限仍180 CPU秒/240墙钟秒，含同cgroup LP子进程；出版189/250，H255。cold90/140，出版99/150，H155。新LP矩阵23912个double（191296 B），child计数上限38792个有理乘项，48个cleanup除法另列；父和compose各增加48个系数平方项。科学总输出512MiB、单报告8MiB，完整basis报告继续允许超过1MiB。时间和大小帽由原程序实际强制；已有112.016秒CPU/125.607秒wall不是新轮保证。

## 失败与未来结果

旧 parser 实际失败、focused回归、cold准入失败、cold-v3成功和所有 UNKNOWN 都保留。作者预封 stager 时发现旧schema/总字节常量的未执行草稿并修正，STATIC_METADATA 保存前像；没有把它算成一次运行。新 producer/cold 的结果一律尚未填入。

本包作者只进行了文本编辑、普通完整 Git create/fullfetch、文本双向重建和 JSON/hash 元数据检查；H、Python/source import/AST/compile、模型、VJP、LP、codec、分支ref修改均为0。所有实际科学工作归 ROOT 单独调度。
