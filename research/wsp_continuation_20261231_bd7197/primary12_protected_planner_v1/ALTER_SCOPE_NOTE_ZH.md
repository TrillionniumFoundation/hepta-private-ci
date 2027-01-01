# ALTER：后续提案参考，不是本次第五臂

核读作者主页 https://lzrbit.github.io/ALTER/ ，并固定作者仓库 lzrbit/ALTER commit 770e482888011db216801645a3971f4627831254（Git committer 2026-12-10T08:01:32Z）。本次仅读源，不运行作者程序或读取其隐藏评估答案。

已完整读取：
- wsp_cl/ridge_path.py，blob e4d5cbcd739ab11d27495ab5e0016ea31a53c1df；
- programs/session_s0.5/program.py，blob b8f112fe179ae9af54fea9cebabcd5aea9379b56；
- LICENSE，blob c0b01e21bc0e918d606a4f392a2da6e66032dfdf，MIT。

作者模块的矩阵路径是 A_s=A C_n(C_n+sC_g+μI)^−1，固定 μ 并用 C_n+μI 的白化给逐广义方向缩放。条件是对应矩阵分解有定义；不能把该公式当任意奇异矩阵均有唯一逆。主页称同预算机械选择规则表现相近，不能宣称Agent已优于机械规则。

**实际提交程序的边界：** session_s0.5/program.py 对 model.time_mlp_ 前缀另有 B*0.0 分支。其余层才返回原B和编辑A。因此不能把“该整份提交处处B原字不变”写进复现声明。此处仅读这两源码，不复现论文质量或调用数。

对本任务，12个非负posterior系数不是LoRA输入因子。若未来另冻二阶软提案，可先确定同源 C_new、C_guard、s、μ，产生实数提案再求 argmin_(a∈P_wordhull) 1/2(a−a_raw)^T H(a−a_raw)，用原379行和精确KKT独审；随后独立做原parent预算/F32/354读出guard/恢复资格。该投影需扩展当前只支持两种原点目标的实现，当前源码没有偷偷执行它。

软响应损失不等价于逐行硬保护、真实任务质量或完整NDU。不能从已暴露64条流选择其超参数，不因软损失小就删除原保护行。本次四次固定提案仍只有HCSN/EWMA各一L1与一加权L2；ALTER不新增候选、数据或计算。
