# Fixed critic / actor：三文件独立源码窄审

结论：在冻结的三状态、八动作、一次critic更新及四个预定actor尝试范围内，未见确定的正常路径或证书方向阻断。此结论只来自源码、手算和固定父接口核对；没有调用候选/旧资格/模型/H。新98断言的实际结果仍由Root单独保全。

## 来源和覆盖

最终索引626447105c8480d7e8045d947a584c31b9006250；三个新核完整读：
- finite_critic_update.js：51c7d06d8650a44d9b2a97f7333ab78cc91322a2，1613B，29行。
- fixed_critic_actor.js：4b2845d2c930ac294c42ebf9496006ff10e51869，13298B，220行。
- fixed_critic_actor_checks.js：b2b384f3006887019674588c522a09a0917e863e，7380B，106行。

同时完整读proof/PLAN/DEPENDENCIES/MF/index和三实际依赖ndu_rational、finite_ndu_control、approx_ndu_bounds。共11对象68548B；完整pins及首末字节等同性见READS。旧控制器source_v2的引用仅作来源；本轮没有重跑其20/42/74旧检查，也未独立接收新的执行RESULT。

## 数值与真实调用关系

fit只接固定weights/targets/rate/bounds，严格plain/dense/canonical rational gate由原q提供。梯度w−t，next=w−rate(w−t)，loss为半平方和；0<rate<=1且两端在盒内给凸组合仍在盒内。源码再次核loss不增。固定(0,0,1/4)→(1/2,3/4,1/4)，梯度(-1/2,-3/4,0)，13/32→0一致。target_gradient_stopped表示这里的固定有理target没有更新依赖，不是调用自动微分后测得的属性。

每一行step实际调用原engine.execute(operation=step)，保留完整request/response。原正概率、中心增量、协方差、盒内、比较性、Z和Z_F/残差门都仍由该父实现执行。没有旁路换成单纯终值均值；也没有调用solve/全策略枚举。固定root的driver为z/4+ReLU(y−1/2)/8，两个括号下界(3/4,5/4)、上界(7/8,11/8)，L=9/8。旧child备份43/64，新child61/64，z均1/8；与原step和检查源一致。

resources完整处理确定terminal及每条正Refine支。Refine增量成本1，child.path_budget=parent−1，四维child allocation保留原同一状态预算；负质量的有符号上界没有被错误取绝对值。坏L/R动作仍被付费求值，每次菜单3/3/2项，随后按conditional_feasible筛选。不是通过漏掉坏动作来凑最优。

## 证书与四个结果

incumbent残差和optimal-menu残差分开。前者经原policyError给旧策略误差；选中动作经原incumbentRow给保守局部优势和可能损失。alpha只在动作可行时定义，坏资源时为null，首拒绝优先为conditional_resource_violation；没有允许负alpha掩盖违约。

手核四条固定结论：
- no_update选(1,1,0)，根仍1/4、下界0，no_strict_gain。
- trained_greedy选(1,1,1)，局部下界(1/4,1/4,27/64)，根真实61/64，对旧1/4收益45/64，下界27/64；根资源(1,-7/8,1/8,2)。
- bad_resource选(2,1,1)，值17/16、收益13/16，但L pixel3/4及根7/16违规，拒绝。
- wrong_actor选(1,1,0)，root gap27/64，argmax_gap拒绝。

每条尝试在提交前再付费truth遍历；gain_lower与真实gain矛盾或资源证书与truth矛盾会令整个run rejected。out.accepted的早期true是临时判断；只有global checks complete、98项都过、core complete及actor_commits=1/committed_actor=(1,1,1)才算本迭代接受。后续对照不改变incumbent或已提交actor。原说明已正确标明这一边界。

## 工作账与断言覆盖

从代码路径独立计数：初始truth3，四菜单32，四truth12，固定TD3，共50 step；其中6次2-atom Refine、其余44 Emit，得56atoms/12ReLU。资源行不包括TD，为47；其中6 Refine，故53resource atoms/53正支检查。每step一次epoch加初末两次=52；critic update1、actor选择12、四attempt、单commit。

98断言的源码计数为前18＋四尝试各16（64）＋尾16。检查覆盖状态顺序、criticloss/梯度/targets、所有四尝试的策略和拒绝原因、残差/alpha/误差、完整菜单/条件资源、真实值/两根备份、导数界、50/56/12及原caps。没有把这些期望当作已执行回执。

三父上限未放宽。50个step的小帽加一份reduction账给PLAN的integer_ops3000000、gcd1500000、rational350000、comparisons300000、input7296上界；结构循环均固定。各step错误返回保留response，外层保留calls/phase/attempts/当时工作。审阅没有把JavaScript有界操作数解释为硬墙钟，也没有验证宿主性能。

## 非阻塞限制及不可扩张的结论

1. 只训练三维one-hot critic，且旧策略三个动作全为Emit，因此本例TD目标没有非平凡bootstrap链；不能由loss归零推一般神经critic、生成器或两时间尺度收敛。
2. 第一风险资源列是声明常数1，未与一般递归目标或eta5 moment绑定；四维接口存在不等于生产四指标已接通。
3. 物理cost是固定合成0/1/2单位，零模型缺陷只因真实参考就是同一冻结有理表。未知机器、dispatcher、decoder或外部模型误差不能填0；根risk和cost余量均0，无法自动吸收正误差。
4. 固定完整可拼接菜单中的一次严格策略改进，与一般非矩形same-mu根约束/全模态部署/神经全局最优分开。
5. 98例没有故意触发低层q超帽或任意输入profile拒绝；这些父能力未因此获得新的覆盖。当前限定正常固定实验未见需改源码的问题。
