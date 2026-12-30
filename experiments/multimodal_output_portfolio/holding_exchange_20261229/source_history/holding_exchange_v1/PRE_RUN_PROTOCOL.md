# 预声明：holding 交换界的精确资格

新增候选隔离保存；既有 completion/native 源、费用、策略、失败和已发布结果不变。先做源码/理论独审，获准后只执行本目录 stdlib 资格一次。没有模型、native、Torch、网络、ODE 数值求解或训练。

固定 144 条记录：96 个 λ=0 的独立两步值对照，36 个声明 phase 成本覆盖，12 个合法性与边界记录。96 个配置为 Δ∈{1/2,1}、ρ∈{1/2,1}、c∈{1/4,1/2}、α∈{0,Δρ,Δρ+1/2}、V∈{−2,−1}、d∈{0,1/8} 的全笛卡尔积；h_after=1/8、h_before=h_after+αc，prefix 交替为 0 或 3。独立 oracle 逐步解线性方程算两条完整路径，要求界精确等于实际差值。

36 条成本记录来自已固定 contract 的 text 32、image 2、speech 2 个阶段及原四轴费率。检查 α=1/32 的整数 floor potential、实际 binary64 ρ=0.02 的严格门、最大费用不越既有 reward bound，并以 λ=0 两步独立值作导数最坏见证。记录只覆盖费表，不宣称这些阶段全在任一已声明 MAC 预算内可执行。

12 条边界为七个必要声明分别未建立时拒绝、正继续值拒绝、ρ≤λ 拒绝、剩余工作下降与动作成本不符时拒绝、零成本只给弱增益、旧 1e−8 残差门不能推出排除全部空等。所有分子分母在输出中使用十进制字符串，原 Fraction 精确计算不经过 JSON Number。

资源为 child 1 CPU affinity / 128 MiB RLIMIT_AS / 10 秒，监督层可用 1 CPU / 256 MiB / 20 秒。入口 `/usr/bin/python3 -B qualify_holding.py --output <fresh-directory>`，不得覆盖输出。包装必须在科学入口前设定并读回实际限制、保留单次启动与退出状态，并在前后核科学源和 metadata 的 SHA256。

`QUALIFICATION.json` 保留全部已完成记录、失败和 traceback；任何断言失败即整体失败，不改门重测。成功只表示上述固定 exact-arithmetic/域拒绝资格通过。该阶段不验证真实进程中的合法换序、实际新策略、语义质量或物理时延。
