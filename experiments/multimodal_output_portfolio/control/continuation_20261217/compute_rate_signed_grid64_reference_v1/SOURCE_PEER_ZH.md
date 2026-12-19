# Signed-d grid64 参考 worker 独立静态 peer

结论：PASS_STATIC_IN_REVIEWED_SCOPE。未发现本固定算法、原件保存和正常请求的静态阻断。没有 AST、import、候选执行、RNG、oracle 重跑、H mutation 或 Git ref 操作；实际 signed-d 成功仍须唯一正常执行及其完整回执。

## 原件、读取与机械核对

完整读取 e2b7b1c22c6a9ff9680b70d408345c8eb3779d2f：20,235 B ASCII，SHA256 a24a7df3ec39f3a4c3d303e83e31d90a5236a20cf9cd2fd691207f9d9b94519d，389 个换行且末尾有换行（split 保留尾空项时为390）。另全文读49行合同、完整10处delta、CREATE/PROCESS及对应原已执行 worker、其 PROCESS 和170行数学稿。
delta dedc114c2e36dd6ad97ffa4fa6d91b453f631928 的十处替换均恰出现一次；独立正向和逆向重放分别逐字等于 e2b7 与 8e77dc638c587c9398879c599ec8af1e4d21a80b。
纯文本核记录 79eafba2a3a0fa37b63abebfb7242c781a8cf4d9，3809 B，SHA256 0f88098fe519a05fe3f689cd24c239e11675e07acce6365275247cf4e8da8e03。
need/checkpoint/encode/version/put/root24/reference_roots/prepare/inventory/main 十个函数逐字不变；domain/solve/oracle/cases/rejections/run 改动，新增四个数值辅助函数，移除旧 pack。函数核为原始文本边界比较，非 AST。
合同0c11336ff090746d14c52cb48457d024b7e95b08；CREATE a89465691b73f51526d0dfa26a7e24f9f3265fb4；PROCESS 7f613dfda240403d7eaa38b6c78867ca5218bfb9。CREATE 的完整 base64 解码逐字等于源码，路径和 PROCESS argv/SHA 一致，expected_version=absent。

## 有符号算法与误差边界

输入严格为两个长4的原生 int list，h/d 都在[-1024,1024]；bool、float、字符串与错shape拒绝，d_low=-1025 不再把合法负数当非法。
P={d>0} 与 J={d≤0} 精确分开。固定 P 的份额后，J 上目标为凸可分函数，把两个正份额移到端点不会降低值；该端点仍在整数格点。因此存在只用一个 J 坐标的全局格点最优解，枚举不会遗漏最佳值。
P 为空只比四顶点；P 非空实际保存 s=0..64 的全部65个前缀和 Γ_s，再比纯正前缀与每个 j、k=0..64，最多1+3×65=196项。k=64 使用零正前缀，故没有把连续正通道必得正份额的性质错误套到格点。
正通道的边际区间、max-L/最小原通道index并列规则和排除赢家的单步δ均正确；单一正通道的其他前沿为空时δ=0。Γ 保存在每个前缀，未只保最终64步的误差。
component_interval 对负 d 使用 min/max 交换端点。每个选项下界对应一个实际可行分配；其上界另外加入所用正前缀 Γ。max选项U减选中真实分配L，覆盖全局格点损失；没有遗漏跨选项比较的目标舍入宽度。
Γ_s≤s·2^14，完整目标区间宽≤8Σ|d_i|≤2^15，因此新 gap≤2^20+2^15。该 gap 包含目标区间宽，含义不同于旧非负核只累计Γ的 packed接口；源码两处显式禁用旧 packed，不把旧 HIA 输入/结果资格继承过来。

## 位宽、oracle 与数据先后

p24 二分保持每根最多28轮、radicand≤2^54、mid²<2^56，手写候选根与独立 math.isqrt 的 p96 根分别保留。
保守地每项 |h_i k_i 2^24|≤2^40、|8d_i root(k_i)|≤2^40，四项和、选项加Γ与差值远小于 signed i64；原源码也核前沿/前缀/选项界。p96 参考本来使用 Python 大整数，不伪称它是 i64/HIA运算。
p96 数值每单项绝对值≤2^113、四项绝对值≤2^115，故固定 signed 16B 的编码不溢出。计数每项≤64，可用4原字节编码。
每个候选先 put/fsync，随后 oracle 独立按 d 符号取上下根端点，完整枚举47,905个四元整数分配；不调用候选前缀或支持压缩来剪枝。16组总766,480点的完成条件仍显式验证。
保存顺序摘要、极值见证和选中点有向区间；未把 digest 说成保存了全部点表。参考上界减选中下界至多多出16Σ|d|个 p96 分子单位，此项只在验收 bound 中显式加入，不回传为候选优化信息。
八固定输入加seed62001..62008的八输入，共64次冻结 randrange；不筛选结果/重采样，不声称统计IID。12项 DomainError 精确原因逐一保存。
负直接greedy反例在原候选和oracle保存后另运行64步错误算法：第一通道初增量−1/8，第二通道每步−1/32，错误算法全选第二通道值−2；新枚举顶点值−1。源保存其完整错误轨迹并核严格改善，当前尚没有实际复现结果。

## 资源、出版与失败边界

PROCESS 与原成功非负版的 host、executable、cwd、flags、60s、256MiB、CPU100、nice5 全相同，只换独立业务路径/key与source SHA。内部45秒 checkpoint、AS256MiB、FSIZE2MiB、CORE0和单核affinity未放宽。
每候选先检查编码≤60KiB；候选 JSONL 外壳、固定 p96/verified 字段在额外5KiB/组内。唯一错误greedy的64行级轨迹另留16KiB。16×65KiB+16KiB+81,920B=1,163,264B；其他项涵盖 roots/cases/rejections/manifest/report，低于2MiB。
正常完整文件数21，计数硬门32；普通出版保留128KiB，终态仍受总2MiB门。这个保守固定字段预算不代表已经实测输出；实际计数/总字节必须由原 manifest 复核。
candidate_prefix 在失败前保于 active；候选已写时错误行追加原 case，并保存原异常/部分进度。出版本身失败则保原错误与出版错误到普通 stdout；未宣称文件系统写失败也必然取得完整耐久报告。
源 create-only、原输出不覆盖；未知正常作业不能由此静态 peer 自动重启。没有改变原非负参考的成功记录或授权 ROOT 以外主体执行。
本 peer 只支持这一固定 signed-d grid 参考候选的首次有界验收准备；不声明连续根优化、任意一般g、自然模型训练或 native HIA 已通过。
