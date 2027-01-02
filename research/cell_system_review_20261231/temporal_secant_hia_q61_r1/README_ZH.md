# HIA v5：双时间常数 Q61 有限响应

## 结论

本轮完成固定输入前缀上的精确有限编辑恒等式、Q61 原生内核、Q24 输出误差界和实际执行。原源码在固定自举编译器中被拒绝后，修复了四返回值声明；失败记录完整保留。修复版通过 5,490 次主调用及另外 10 次原 observer 子进程调用。

这是参数响应的数值资格。真实任务收益、生产 Cell 持久接纳、下一任务采用和 RSI 闭环仍需单独验证。

## 方法

F=2^37，M=2^64，T=86400000000。输入为 |d|≤2^27 的 Q24 字；固定 t,u∈[1,T]，每个共同时间增量 h∈[1,2^64−1]。令 a_t=t/(t+h)、a_u=u/(u+h)，y_t'=a_t y_t+(1−a_t)d，z'=a_u z+(1−a_u)y_t'，r=z−y_t。

同一 fresh seed、同一完整输入及时间前缀下，**y_u−y_t=((u−t)/u)r** 精确成立，不需要 Taylor 余项。t=u 时 r 为 log-τ 响应；t≠u 时它是缩放有限差响应。这里没有对量化程序求导。

HIA 维护 S、R 和 H=S+R：S'=trunc0[(tS+hFd)/(t+h)]，H'=trunc0[(uH+hS')/(u+h)]，R'=H'−S'。实现采用避免大中间乘积的等价形式。联合域 |S|≤M、|R|≤2M、|S+R|≤M 闭合。transition 两次 102 轮除法；seed 直接 S=H=Fd、R=0，不做除法。

回复保留 N=(u−t)R、D=Fu，估计 E=N/D 不额外投影。实际 Q24 输出差相对 E 的向外半径为 rho=B_t+B_u+2+|u−t|C/u，其中 B_t'=a_t B_t+1/F、B_u'=a_u B_u+1/F、C'=a_u C+a_u(1−a_t)B_t+(a_u+1)/F。全域 rho≤706877906943/137438953472<5.144 个 Q24 字。只有 E−rho>0 或 E+rho<0 才确定符号。完整证明和失效反例见 proof/PROOF_ZH.md。

## 原始执行

| 项目 | 原值 |
| --- | --- |
| 失败 / 成功 ID 后缀 | local-001 / local-002 |
| 完整 ID 前缀 | cell-rsi-d053-secant-q61-r1- |
| 固定编译器提交 | dc7c2d68440cc030426054e19665b6f20a85290a |
| ABI | wire 5，88 B 请求，192 B 回复 |
| kernel | 22,715 B，15 函数 |
| kernel SHA256 | b94076cd09ec32e6eef2a5ce75edee5a1e470e7b62809af0dc302a1e7e6ee667 |
| native image | 16,664 B |
| image SHA256 | caf5b0b1036637a27e99a7831e2fa2c14c1aeb2c34999ab4bca459f3f01f7a9b |
| 主账本 SHA256 | 0493d25dbeb4827e321043b3dd4c95c03e20940c2f4652e73c33f4655c337324 |

两次 build 的 B1/B2/B3 均实际复现固定编译器字节；257 份源和 42 份实际加载模块固定核验。ELF 无外部重定位和未定义符号。local-001 在 finite_ratio 第四返回类型处拒绝，未执行新 kernel。修复只改为返回分子双 limb，并由 emit 使用原 drive_state 构造分母；见 RETURN_ARITY_REPAIR.diff。原 divide_102 有三个返回值，不能误称编译器最多支持两个。

local-002：5,460 成功、28 invalid、2 short；成功中 204 seed、5,256 transition，共 1,072,224 源码逻辑轮。10 次另列 observer 为 8 成功、1 invalid、1 short。主调用 FFI wall 161,394,720 ns、CPU 175,533,965 ns；整个 build/验证 wrapper 40,111,682,888 ns。这些宿主时间没有填入生产 Cell/NDU 成本。

## 实测比较

| 集合 | 比较数 | Q24 差非零 | 方向确定 | 未定 |
| --- | ---: | ---: | ---: | ---: |
| 原历史，Taylor | 2,016 | 950 | 4 | 2,012 |
| 相同历史，v5 | 2,016 | 950 | 950 | 1,066 |
| 新增合成历史，v5 | 512 | 325 | 321 | 191 |

原历史为 7 条合成历史、4 个时间常数、84 个有序异参数配对、每对 24 前缀；950 个非零差全部确定，1066 个零差全部未定，327 个非零估计但量化输出零差保留。新集合用种子 0xD0535、16 历史×32 前缀，确定方向为162负/159正，未定为187零差/4非零差，另有171量化平台。

3,712 个完整前缀由独立乘积权重核对，672 个同 τ 数值回复等于原 v4 保存账本。各统计有包含关系，不相加为独立样本。方向是输出差符号，不能直接解释为任务改善；未证明比直接候选重放更省计算。

## 证据

evidence/secant_q61_original_executions_r1.tar.gz 为 4,132,165 B，SHA256 7fc368d88c763a31b5a49861eea43e43d945d902fab19dd17cefdbe20bd34dd2。含423份文件、25,779,413原始字节及逐文件manifest，覆盖两次执行、主账本、observer原文件、编译产物、257编译器源、原v4 kernel/账本及Taylor分析。归档逐成员已读回。独立checker、原结果及中文报告另列 evidence/independent_readback/，不执行归档程序、不导入原runner、不追加native。

纯数学 R0 的逐历史结果曾在临时环境重置后丢失，原 checker、完整打印摘要和 provenance 保留；未重建旧执行身份。后续 local-002 原生账本是新的实际证据。原证明末尾“尚未重跑原面板”描述其冻结时状态。Taylor三文件恢复时多附一行尾LF，已按原大小及SHA精确恢复，记录在 BASELINE_RESTORE_READBACK_R1.json。

新复现须提取归档，在 Linux x86_64 下用 python3 -I -S -B 执行 runner/execute_all.py，传入 --compiler-root inputs/compiler_source、--parent-native-ledger inputs/v4/NATIVE_CALLS.bin、新的 --execution-id、实际 --execution-site 和不存在的 --output 目录；不得复用原执行身份。

## 后续接线

接纳层须绑定两τ、完整echo、joint checkpoint、source/image、完整共同输入/时间前缀、seed来源及精确N/D。合法请求数值不能证明前缀来源；中途改u、seed或候选影响后续输入会破坏本恒等式。下一步是typed接纳、真实owner持久记录、head/回滚一致性、下一任务采用、完整实际成本与未来任务收益的联合验证。
