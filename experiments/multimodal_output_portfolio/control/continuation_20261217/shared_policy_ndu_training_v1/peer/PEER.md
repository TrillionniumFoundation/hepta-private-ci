# shared_policy_ndu_training v1：最终源码窄独审
状态：BLOCKED_ORIGINAL_SOURCE；已确认准入域/容器接口错误。后续数学链的静态审读不是运行通过证明。
作者：runtime_compute_v2。ROOT 是唯一科学/云 launcher 与 ref writer。
## 固定原件
最终 SOURCE 070b41464ae7992d1b91a9ebc4a8806561199619，1066 行、55985 B、SHA256 40488038f1dd91926a5f76f0ee9a8dcc6667aba3d7820327de88e7bfeb4769b7。
INPUT 0230c3fe60f6c0f01d371e831a2ed7769644b528；合同318c99bdef53a53349b68b21778114997fc653e8；预算86780dfb187e90fa94f6a942b735f7762492906f；环境两替换f596442c43b27c112074ddad860f42feafe6cff1，均正常 Git 全文取得。
全文阅读最终1066行、合同91行、预算110行、INPUT81行；精确回放两替换的中间SHA和正反全文；原8999字节 adjoint 12d44ff17840810bf24348e1d89343cb5563cf9f 正常独取并确认完整前缀同字。
## 已确认阻断与审阅时间
SOURCE 的 full_public_observation_lookup 同时要求9个public observation和9个actor-feature observation逐项相等。已有完整CONTROLLER.json 5134783afdd839794434024af0771bb0d59fca6b独立纯JSON读取显示：八根均不相等，72个节点全不相等；public帧192至64314个hex字符，actor帧每个176个hex字符。二者分别编码完整公开history和22个F32特征，不能做同一数组等式。
ROOT从正常失败stdout取得 reason=full_public_observation_lookup、13693 checks、CPU约.166s、0cohort/Adam；这些实际数字由ROOT报告，本peer未冒称另收原stdout。由源码和上述原保存JSON已可静态确定该准入错误，无需重跑复现。
我全文读后起初没有独立挑出此行；ROOT实际错误消息到达后才明确核对并发现。该漏报保留；旧070b不能出具无阻断/可运行结论。control独占新版本修复，本peer不改旧源。
## 准入修复前尚未实际触达的数学接线
1. 固定677d生成器的72个保存节点提供22维特征；forward只消费 h16、remaining/2、(2−remaining)/2、mask4，与115个共享词。上下文、target、列号、J不进入该前向。该归组范围仍取完整公开观察，未把feature等价误当公开历史等价。
2. 所有节点五动作合法；q=1/16+(11/16)softmax(1.5tanh(Wf+b)) 是新的连续参考域。73叶的 root STOP、一次chance、二次chance乘法与原路径顺序一致。原NN D16法则独立报告，没有冒称连续初态同law。
3. 组内权重采用每叶完整mass，根组权重为该组mass之和。evaluate的组weight_gradient已经乘上根adjoint；续叶导数只再加根组weight_gradient。根STOP仅根weight项，没有重复上游乘数。
4. 质量导数按普通physical law加λQ；精确常数行直接恒等为0。叶mass对实际经过动作的导数为mass/q，根STOP独立；再按11/16 softmax Jacobian、1.5tanh Jacobian累加到共同115词。固定八根平均因子1/8恰一次。
5. L=平均_c(U_c+λ_c·C_c)。参数作上升；λ作clip(λ−4C,0,128)，其4是每请求残差单位，等价整体平均L的dual步长32。两更新用同一旧点。没有把该有限非凸原始/对偶迭代称为全局求解。
6. 完整73叶minQ≥κ是归一physical law下的精确充分门，常数行单独处理；其它行只用预声明binary64余量1e−10。未修改κ，也未把数值余量说成真实Torch/backend统一误差界。
7. 梯度功能菜单是两个固定方向、两个步长、两个profile，共8比较/16中心值调用；真实执行通过才可进入两个96步Adam。本文未执行该菜单，不能提供实际gradient pass。
8. 每目标保存初态及96更新后点，按自己的可行/目标值选一次，平手保早。整数后验不重新选迭代。无可行点时明确保最终诊断，不自动采用。
9. 候选先舍入115参数为F32，再做binary64数学forward，舍入softmax p为F32，按Fraction原Hamilton11+min-one分配。它没有将q再送Hamilton；该过程明确是参考F32，不等于真实Torch linear/tanh/softmax。未创建完整checkpoint、未部署。

## I/O、预算与边界
10. 内存ZIP核16固定成员、固定670503B ZIP/4380B合同及成员size/SHA。旧模型/T仅provenance字节；before-attestation、同pid/resource、CPython3.13.18门及完整problem准入都在ADMISSION之前。不能凭调度器H exit0说科学成功。
11. 独立固定整数账：227 cohort、16488节点数学forward、82440 affine/tanh/softmax-exp、1813680标量积、1888递归root、15104 local、7296 implicit local及最多700416二分；192 Adam、6144 dual行、144候选Hamilton。19项纯文本/整数核不是这些调用已经发生的证据。
12. 工作CPU32/墙钟45从子进程起点计；normal CPU45/46、AS1GiB、FSIZE4MiB、NOFILE64、affinity1/nice15为进程限额，不作cgroup或账号/kernel聚合承诺。静读不保证时间内完成。
13. 五输出create-only，每件1MiB、合3MiB。TRACE在两套训练完成后一次保存；失败prefix可以没有中间迭代。成功必须正常exit0、五件和after-child attestation，单RESULT不够。
14. 最终环境两处只增加具体CPython3.13.18与resource receipt版本/可执行文件一致门；数学/配方未变，但未修正上述域等式。双方都应分别检验public完整帧hash和actor22F32原字，不能删除必要身份门后假装原程序成功。
## 结论
原070b在输入域准入处存在确定阻断，实际仍为失败并且没有训练；本报告不是批准重跑。后续固定目标、共享115词链式导数、两套96步菜单及参考F32/真实Torch的区分在所审条件下未发现另一数学问题，但这不替代修后完整准入与功能核对。
没有导入或执行prepared源码、adjoint、模型、优化器、exp/log、AST、H/云任务或ref变更。只做正常Git全文读取、literal正逆、原CONTROLLER纯JSON对比和小整数计数。未改dev/质量floor或科学接受门。
