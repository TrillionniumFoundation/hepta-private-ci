# full_theta_phase1_video_null_tail_v1

这是准备供 ROOT 独占执行的一次有限 Phase I 提议和三点完整冷验包。作者没有运行模型、VJP、LP、codec、H、编译、AST 或修改 Git ref；所有源码及合同通过普通不可变 Git create/fullfetch 保存。

## 当前真实状态与本轮作用

原科学问题仍没有共同可行 θF。R3 的 full93 虽满足93/96项，却被原 H/S 接受规则拒绝；ROOT正式保留的是 quarter（79/96）。本包将 full93 仅作为新提议的 forward/VJP 起点，尝试一个共享 video head 的稀疏零空间方向，仍用 quarter 的 Hbar/Sbar 验收，范数仍围绕最初 θ0。不能把 full93 称为已接受点，不能用较差起点放松 filter，也不运行目标训练三臂。

|角色|完整 SHA256|
|---|---|
|原始 θ0、总半径1/8中心|677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8|
|full93 提议/VJP/质量差 b 起点|acac681858970a22da8d23e1b706f783a628e9c4dc1eb32f150f41bed1d9dab6|
|ROOT保留 quarter、H/S 参照|129e5fc1c5f1f4ac826e8fc4c42512902f59814a2d95afcb1d566dbfcb6d2f38|
|历史 F32 primal/F64 adjoint 功能验证种子|d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b|

模态顺序固定为 text、image、audio、video；head1=3072 image、head2=16000 audio、head3=12288 video。新的唯一可写支持位于 head3，不能借助私有逐样本模型替换共享16块827123参数。

## 实际实现路径

八个新 quality 图同时保存完整 fresh F64 VJP 和16个首次 video private F32 输入；没有另加 soft reference forward。精确16×17 RREF固定一个 null向量，再以同一 full93 上 c2/video 的两条新梯度评分全部12288行，固定选择48行。每列17词统一 dyadic 缩放以满足原点剩余半径与对称box；全部2304收缩重新从48个原生F64文件构造。

只运行一个 signed κ LP，固定生成同D的 λ=1、1/2、1/4。非写入支持的所有参数词含负零逐字copy，所有三点实际树、codec、三law、96原κ、文本、公开信息结构、原θ0范数和 quarter filter 全部照旧。实际不变性单独记录，不能替代这些门或被当作新增原科学门。每点是否可行不由 LP status 或 real nullspace 决定。

## 执行与冷验文件

- SOURCE_CLOSURE.json：20份完整源码、538730字节。
- INPUT.json：当前完整具体科学输入，所有既有数据与三个角色明确绑定。
- PROCESS.json、science_bootstrap.py：唯一新 root、key、CPU5及共cgroup预算；ROOT审阅后唯一派发。
- STAGE_PLAN.json、stage_only.py、STAGE_PROCESS.json：独立byte-only运输，40件1158948字节、21份原只读依赖和145件bank；不导入科学源、不派发模型。
- verify_cold_endpoints.py、COLD_INPUT_TEMPLATE.json、COLD_PROCESS_TEMPLATE.json、cold_bootstrap.py：所有三点/24树完整冷载与逐字对照。仅11个未来实际身份字段允许绑定；当前模板明确不可执行。
- METHOD_ZH.md、BOUNDARIES_AND_RECEPTION_ZH.md、WORK_BUDGET_ZH.md：数学、证据范围、完整有限成本与失败出口。
- DRIVER_DELTA.diff、CHILD_DELTA.diff、PROXY_DELTA.diff、COLD_DELTA.diff、READ_BOUNDARY.json：旧新完整前后像及复用范围；差分不替代语义阅读。

## 资源与结果

producer保留180 CPU/240 wall工作，189/250出版，H255，实际单CPU5、1GiB、swap0、nice15；唯一LP child消耗包含于总预算。cold保留90/140工作和99/150出版、H155。每次运行可以完整正常结束、明确无改进、有限菜单不完整或出版失败；不得自动增大预算或重放旧UNKNOWN请求。

本目录没有新实际候选、运行结果或 θF占位。独立核心peer DEL 23ae158823feb06b87614acc836f8c3c4438f648 只覆盖 core/METHOD；完整父链、child、冷验和合同的独立peer另行绑定，不能从核心通过外推整包可执行性。
