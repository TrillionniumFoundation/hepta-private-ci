# Stage F：唯一字节准备、元数据冻结与真实执行请求
## 范围
1. 本组仅把已审 A–E 的 31 份文件与父冻结版本 15 份机械原件组成 46 文件／231770 B／33 Python 的新封闭目录。八份阶段清单与每个来源路径在 ASSEMBLY_MANIFEST；旧源、旧运行及输入文件均不覆盖。
2. byte_stage.py 在标准库进程中核全部原件、进行 AST 解析、普通 exclusive-copy、fsync 与首末 SHA 对照；它不导入任何候选，不打开 NPZ 数组，不执行模型、拟合或 Owner。工具写入的控制旁文件不会复制到 frozen_v1。
3. 运行顺序固定：BYTE_STAGE_REQUEST → METADATA_PRELAUNCH_REQUEST → METADATA_REQUEST。每步实际退出 0、完整 stdout/stderr 到 EOF、持久终态后才能继续；未知只观察原身份，失败保留，不自动换 key／目录重跑。
4. 两个准备源码的身份进入 SOURCE_PLAN；计划 SHA 进入所有请求。metadata 前先在正常 H 启动前观察 metadata_cache_v1／metadata_v1 不存在。元数据脚本首次受审辅助导入前核完整 46 文件，只调用 runtime/字节身份函数，不调用科学或 check 函数。
5. metadata 仅新增 execution/RUNTIME_EXTRA.json 与 SOURCE_FREEZE.json；冻结含 47 成员，最终公开源码闭包 48 成员。实际 metadata RESULT/MANIFEST、原 H 启止与双流另存，不能用计划摘要替代实际观察。
## 资源与停止
6. 字节与 metadata-preflight 各 30 秒／CPU100%／256 MiB；metadata H 120 秒／CPU100%／512 MiB。准备阶段起始空闲门 32 MiB。各阶段 pycache 是新的独立空目录；-I -S -B 保持；没有新安装或网络下载。
7. 科学请求固定 1020 秒 H／CPU200%／2 GiB；内部科学 900、Owner 960、最终输出检查 1010 秒，两个 5 秒仍为原 leader wait／adopted drain。科学启动空闲 2 GiB、保留 64 MiB、总输出 1 GiB，单件／流／行限额沿原冻结，不删减负记录。
8. 科学前 root 创建真实 publication receipt，48 件逐字节与 Git blob 回读一致并正常 git ls-remote 实际 0。只填 SCIENCE_PRELAUNCH_REQUEST.template 与 SCIENCE_REQUEST.template 中三项 actual：freeze SHA、publication commit、receipt SHA；不得手填虚假的 ref 退出或借 moving HEAD 改源。
9. SCIENCE_PRELAUNCH 的实际 source/receipt/空间/outer_cache/child_cache/output absent 核完后，root 派发唯一 key ndu-image-bias-proposal-282018167c22-v1。没有代理并发派发、自动补跑或新 key 重试。
## 科学与交付
10. producer 保持已审三 seed、旧 512 输入、每 seed 一次共享 bias 候选、30 见证和完整 3072 个端点。完整 4638 attempts／1216758 Dense／2070765312 MAC 计入；52 流／3102 行与 121 科学文件／127 内外文件在真实 wait 后检查。
11. 三 seed 各自质量均值不下降、像素误差均值不增加、原定义平均 conditional CE 的净增益严格下界大于零；任一候选未接纳仍保留完整记录且不等同计算失败。独立 root-mixture CE 后处理不回填或改变本 producer 的验收。
12. fit 参数、完整 F64 bias NPZ、全模型身份、全部新旧端点 CE 区间与负项永久保留，供随后固定 USPS 2007 全域独立评价；USPS 不进入本次拟合／验收。当前尚未冻结并执行新的训练请求，本候选不是新增数值结果。
13. RESULT 的 IO／elapsed_before_result 为写最终 RESULT 之前的窗口；Driver、Owner 最终 inventory／stdout 和 H 真实终态覆盖随后写入／收尾。窗口不相加，也不把观察点峰值冒称完整硬件运行成本。
