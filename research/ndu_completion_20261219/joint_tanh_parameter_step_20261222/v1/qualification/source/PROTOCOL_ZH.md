# 原 finite NDU 联合参数单步资格

## 固定目标与唯一提案

只覆盖原 finite_ndu.py 预算3七参有限 tanh 原型。三个原输入按 WORK_PLAN binary64 hex固定，不选初值、不训练、不调用真实模态模型、RNG或有限差分。
主mask=(1,1,1,1,0,0,0)，后三driver参数实际hex不变；仍完整计算七梯度及同一七维盒的L。rho=1/64。
实数目标把源码每个binary64字面常数作精确有理，再按原公式运算。它不是逐条F64位函数；原Float的数值误差由严格梯度和值区间承担，Float residual或FD不能替代。
每例原Float solve一次取π0，reverse一次取ghat；PointAlgebra固定π0给值/七梯度区间，optimal_value只给最优值区间、不称梯度。DomainAlgebra在共同七维盒沿同π0给L。
ε_i=max(|F(ghat_i)-lo_i|,|F(ghat_i)-hi_i|)。d=mask*ghat；A=Σd²,E=Σε|d|,G=A-E。
A=0或G≤0记录NULL；否则λ为≤min[rho/(2Σ|d|),G/(LA)]的最大正2整数次幂。L=0只用半径项。无回溯、减半重试或替换初值。
一次精确dyadic和转实际binary64；s=F(new)-F(old)，重新核全部|s_i|≤rho及后三hex不变。舍入NULL保留。LB=ghat·s-Σε|s|-LΣs²/2。
即使NULL，也仅作预定一次新点Float solve；这不是第二提案。新π1由该实际solve选出；新Point图分别算固定π0、π1及最优。
δ0=max(0,old_opt.upper-old_π0.lower)，δ1=max(0,new_opt.upper-new_π1.lower)。不从Float decision_gap假定δ=0。

## 事前主终点

主接受固定为actual_coordinates_changed且LB-δ0-δ1>0，比较新实际π1与旧最优envelope。无必需接受数，三个阴性/NULL允许保留。
LB、LB-δ0、LB-δ0-δ1、LB-δ1分别输出；末项仅比较新旧实际policy，不代替主终点。
独立区间差保留固定π0新旧、新π1减旧最优、新旧最优、新旧实际。若理论下界大于对应独立差上界，失败；独立差下界不正不自动否定更强已证下界。
物理排序用已证全域结构且逐节点对照原Float实际选择；完整策略含25个公开history的action/delivery。P与continuation伴随权重分栏。
Taylor只作用固定π0；不假定旧policy在新点仍优，不对max求导，不宣称V*全域Hessian、全局训练或大模型能力。

## 固定检查与工作账

原8 primitive例/22项原字节保留；新增6合同例/75项：大盒不闭合2、全域排序18、独立r/W/C及alpha交叉44、政策切换4、两缺口遗漏4、偏好假改善3。
三原案例每个32项共96；完整17例/193命名检查/210行记录。域/身份等内部失败门不混入该计数。
主工作固定6 Float solve、3 reverse、6 Point图、3 Domain图、9 Point固定fold、6最优值fold、3 Domain fold。每图25节点、12动作边、95 STOP组合。
主Point根至多135次（9*7+6*12），解析例另3根；原Float共72 event_operator，reverse至多45节点。真实循环/根迭代、七梯度和Bound事件均保存。
每事件budget1/2/3精度120/112/104位、最多192迭代；超域/停滞/超时保留失败，不改精度重试。没有策略穷举、FD或救援更新。
每阶段计算和完整wall/CPU单列；新规划费用不免费，不擅自混入原终端资源费或声称BP提速。

## 来源与执行

源目录恰为gate.SOURCE_NAMES加SOURCE_FREEZE和唯一references子目录；该子目录恰含五个原代码依赖。多余源或symlink拒绝。
原CPython/libpython/venv pin、692 stdlib/11 RNG身份和新实际NumPy三个目录全部首末核同。NumPy元数据须真实H0/双EOF；读取RNG模块身份不表示调用RNG。
-I -S -B -X freshcache、optimize=0且__debug__。显式source/references/stdlib/site顺序，不消费.pth/usercustomize/sitecustomize；首次NumPy导入后再核所有加载模块文件已绑定。
这是已列运行时的字节门，不声称覆盖OS全部共享库、微码或硬件。源码及执行实际出版回执也必须先核。
科学绝对120秒含来源/导入/写出，115秒工作闹钟留末端写出余量，所有输出仍须120秒内。外层实际Owner仅等待剩余120秒并拒绝迟返，独立5秒wait与5秒ECHILD清理；H180秒/CPU100/512MiB。
bootstrap/初次输出失败可能仅有外层stderr及实际退出；最终RESULT/MANIFEST/stdout写失败也由真实OS/H失败和partial说明。内部passed/SystemExit不代替实际退出。
Float旧/新树、旧Point与唯一提案分阶段fsync。首错、取消和未知状态不自动重跑；普通非正/NULL不是实现失败。全部3原案例保持，不删除负项。
精确有理记录用有界hex numerator/denominator（每整数最多2^21bits）；不修改Python全局4300十进制位限制。
源码阶段只AST/字节检查；root统一发布，实际结果须后续唯一受管执行产生。


