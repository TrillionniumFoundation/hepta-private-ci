# Schur 单工作集缓存及原字证据独立源审

结论：源设计通过；实际执行准入仍为 false。审查固定 65 件源树 cfc30219012f4ad04cb6e524bc454becfbf354ab 与 freeze abe7d5f5c664048d6abc1745e2a7e56db5df9261d7466500a3b643b27e06b1b1。65 件 / 423584 B 已从 Git 原字读取并逐 SHA 核定；64 个 freeze 条目全部相符。32 个运行 Python 中 21 件不变、7 件修改、4 件新增。没有目标 import、AST、编译、Fraction/solver/codec 运行、私有数组读取、H 或 Git ref 更新。

## 精确等价范围

原行方向为 c+A*x>=0。投影 Q=I 的 saddle 系统是 p-A_W^T λ=-g、A_W p=0。满行秩给 S=A_W A_W^T 正定，因此 Sλ=A_Wg 与 p=-g+A_W^Tλ 是唯一解。它的 λ 与原 checker 的非负乘子相同；若改写为 p+g+A_W^T μ=0，才有 μ=-λ。不能因记号差异改变 drop 符号。

空 W 给空 Gram/LDL/乘子和 p=-g。非空的新因子必须先通过全部 k² Gram 与 LDL 独立重算、unit-L、上三角零及正 D；因子事件 fsync 返回后才安装。每次使用核 exact Q=I、全部 379 行的 name/constant/coefficients、同 Arithmetic、同有序 W 和全部因子 canonical bytes。W 改变就丢弃，不保留多面缓存；origin 没有被当作数值系数。

rhs、λ、p 和当前梯度每次重新求出。新独立 checker 反序核全部 A_Wp=0 与 12 个 p+g-A_W^Tλ=0。原 blocker/drop/tie 规则、64 次迭代限制及每个返回点后的 379 行 primal/complementarity、12 stationarity、非负 dual 和 SPD 检查均未变。

所以，在相同冻结输入、相同实际 scalar-F64 后端、两版都完成的公共前缀内，迭代点、gradient words、投影目标和工作集次序一致。不同消元顺序的中间有理数和执行成本可以不同；这不保证位宽、时间、证据空间内完成，更不证明提速、一般 BP 上界、F32 格全局最优或质量改善。

## 新增成本的手工闭合

k=12 时 Gram 下三角 78 个长度 12 的点积，共 1872 次原 Arithmetic 二元运算。LDL 对角 210、严格下三角 792；独立 Gram 3456；全部 LDL 重构 650 个三因子项各 3 次运算，共 1950。新建并验因子总上界 8280。

每次新 rhs 288、前代 144、对角除法 12、回代 144、方向 300；独立切向残差 288、stationarity 312，总计 1488。最坏每个方向都重建，(8280+1488)*8192=80019456。这些运算与原所有运算共用 300000000 cap，不新增预算。JSON、摘要、比较、逐引用读取、fsync 的实际时间也计原时限，只是不冒称 Fraction 二元操作。

128 个 BP 投影与 1 个 DIRECT 各最多 64 轮，共 8256；BP 方向最多 8192，strict-warm 消费最多 127。两个优化路径都完成时仍要求 129 个独立 KKT 返回。DIRECT 默认通用 saddle 路线保持原字。

## 证据编码与失败

canonical rational.wire 原逻辑字节保持。仅长度至少 128 B 的完整 JSON string token 进入对象仓；没有数值截断或分数重算。每条对象记录在引用前写入、fsync；每个引用从已绑定 regular 单链接文件的固定段重新读取，核 inode/稳定属性、完整记录、完整 token 原字。最终每个 envelope 由独立 decoder 重构并逐字等于当前逻辑记录。哈希只定位；不同原字即使同摘要也会被逐字门拒绝。

RESULT.private.json 和二进制文件保持原格式。字典、envelope、checkpoint 全部计入原 20 MiB science/480 files/20000 records，而不是另开免费目录。每 8 个已保存投影闭合文件并写 checkpoint，最终 close 再写一件；上限 18 件。检查点不是成功终态，也不表示已上传 Library。

中断可留下对象而无后续 envelope、部分物理记录或缺最终 manifest。原失败目录与完整前缀必须保留；EvidenceLimit 沿 worker fatal 路线，不转换为完成的优化 arm。旧 35 投影的字节模型没有证明新 128 投影一定可容纳，已丢失的 warm96 大包也没有被重构。

## 实际资源和权限

RESOURCE 字典与 predecessor 完全同字。worker CPU 480/488s、AS512MiB、work515s/退出观察525s；owner CPU20/22s、AS256MiB、成功540s/alarm570s；Root 外层600s及1s清理，单CPU、nice至少15。新增持久根强门及 owner/worker 各64MiB当次空间门不构成空间预留。

原 spawn 信号屏蔽到 child 注册、worker handler 安装后 unblock、WNOWAIT 后仍持 leader 清理进程组并 reap、退出后日志检查、manifest 自身计入最终大小等路径保持。source/input/runtime AFTER 保存与检查保留。ROG typing 仅改两个已报告的字节 pin，alias 身份检查没有放宽；其当次实际 runtime metadata 必须由 Root 单独确认。

本审只签 source/metadata eligibility。65 源以外的运输附件不在本审逐项准入范围。Root 仍需新真实 metadata、五输入/外层请求/准入绑定，以及唯一真实执行的 external exit、reap、完整 archive。INCOMPLETE_IDENTITY 不能被排序为质量失败，两个优化路径没有共同完成就不形成预声明完整比较。
