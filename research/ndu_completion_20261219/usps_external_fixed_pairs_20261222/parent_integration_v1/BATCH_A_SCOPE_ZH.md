# 外部固定三候选：父端第一批接线

本批是 SOURCE ONLY 的父端局部接线。它不含可直接派发的完整 outer/child 冻结；不读取或执行任何模型。
原三点固定为 7103/k4、8207/k6、9301/k4，每点比较原 STEP600 与同一已保存 96 字候选。
新域输入必须是实际 archive 与实际 known-exposure index 冻结后的首 512 行；本批不填未来身份。

## 新计算的 baseline

external_saved_baseline.Checker 只接受 fresh_external_forward。
它要求三点固定顺序、每点 512 行与 16 卷、原 full21 模型身份、完整当前公开输入行哈希。
不存在旧 origin/hit 分支；原历史 forward 不加入当前计数。
row_public_sha256 必须由后继入口从固定 cohort 实际 x 原字节计算并首末核定，不能由 child 自报替代。
完整工作账由后继 parent 使用原 SavedWork 独立重折，不以此类的行数代替 dense/节点/MAC 证明。

## 保存数组与角色

external_saved_arrays 是固定 saved_hard_mac_arrays.py 的有界副本。
37 个选中成员、完整 NPZ 库存、实际 q+ count words、全部叶 MAC、奖励 word 和 CE payload 核对保留。
新 child 没有历史 origin 的 physical_arrays 字段；因此不能调用旧 origin 等式或补造该字段。
父端对 26 个当前 baseline 数组每行哈希并保存完整 pins；这是当前保存数组身份，不是历史缓存一致性。
每行实际 count tables、MAC 与 staged reward payload 仍必须与同一 TRACE 对应。
三点固定为 48 卷；1776 个 NPY 返回、39936 数组哈希、264118272 哈希字节、3072 payload 与1443840整数乘积。
原整文件 4GiB、解压3GiB、单行1MiB、原父数组证据16MiB帽保持，不通过增帽改变旧程序语义。
新增完整 pins 计入原证据预算；实际写入仍逐次受原门约束，超限失败不称完成。

external_saved_roles 先核 external 两项注释，再将不含这两项注释的字典交给未改 e96_saved_roles。
两注释说明 analytic_proposals=1 是沿用候选定义，new_analytic_proposals=0。
每点 2069 次角色赋值、4138 次参数 copy、完整21角色和最终原模型恢复不变。
注释剥离只作用于新字典，不修改原 MODEL_ROLES；旧 checker 的完整字典等式保留。

## 后继闭包与失败

仍需下一批完整512行/CE/鲁棒父端、实际 cohort/候选来源、完整 caller/collector 与 source/runtime 冻结。
该批不赋予旧资格对新来源分支的覆盖，不产生实际通过记录。
旧源码、旧实验、原复制/恢复合同与 raw 获取失败均不修改。
全局 scientific 返回依旧须完整正常 H 终态与所有原始输出；负指标也是有效评估结果，不能改为选新候选。
无新模型、AD、exp/log、概率编译、优化、采样或生产采用。
本次作者只做字符串编辑、字节摘要和不可变 Git blob 全文回读；0 import/AST/H/模型执行。
