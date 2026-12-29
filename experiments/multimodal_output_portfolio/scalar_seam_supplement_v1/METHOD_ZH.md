# Carry 接缝的有限差分诊断与独立半步补充协议

## 1. 已观察原件与失败保留

唯一输入是完整原 RESULT：Git blob 32722fe35a582f50d94daf6be2b304ef8dc5c3a9，53860 B / SHA256 065d4fbce38d56c857dd3e7b6567e854972bd7980e6d466d8121ef14cc52816f。完整 JSON 已读取并核原字身份；其源码前后列表与原 SOURCE_FREEZE 15fda58ad7134d70c4ddb0acf3421056e442c432 全部相同。本报告直接依据该 RESULT；原 H、外层与日志由 Root 接合，不将摘要替代数据。

原记录 complete=true、all_passed=false、first_error=null、cleanup_errors=[]。102 项检查中只有 optimal_carry_seam:service_cost:reoptimized_value_fd 失败；原 102 solve、14 envelope、custom value 3F/3B、encoder 1F/2B、0 update 已完成。它们不会重跑或改判。

该检查原 h=2^-16，负端 carry_binding、正端 target_interior：

- analytic = −0.5186421641127384
- central = −0.5186369896764518
- difference = 5.1744362866701366e−6
- f(c−h) = −0.32535033348234943
- f(c+h) = −0.3253661610272004

同原件的35个 profile FD中，恰有5个中央差分方向跨活动集，全部位于 optimal_carry_seam：budget、deadline_probability、dt、discount、service_cost。新菜单固定覆盖这5项，不按原通过/失败结果删选。其余30个原 FD和所有原 Torch/encoder 检查保留；零费用 c、接缝 utility_curvature/risk_weight 的原二阶单侧门保持原字。

原资格设计对这些中央差分没有单独处理仅 C1 的活动集接缝。这是数值对照方法的适用性缺口。解析 VJP 的判断须结合下述证明和另一次固定补充结果；旧 all_passed=false 不因方法解释而被覆盖。

## 2. C1 接缝的严格差分展开

令一维重优化 value f 在0处 C1，两侧分别 C3，记 v=f'(0)、a_±=f''(0±)。Taylor 给

\[
f(h)=f(0)+vh+\tfrac12a_+h^2+r_+(h),\qquad
f(-h)=f(0)-vh+\tfrac12a_-h^2+r_-(h).
\]

若两侧三阶导分别有界 M_±，则 |r_±|≤M_±h³/6。因此

\[
D(h)=\frac{f(h)-f(-h)}{2h}
=v+\frac{a_+-a_-}{4}h+e_h,\qquad
|e_h|\le\frac{M_++M_-}{12}h^2.
\]

只要两侧二阶导不同，中央差分通常有一阶 h 偏差。光滑内点常用的二阶误差解释在这里不能直接套用。

保留原 h 端点，再求预定 h/2 两端，定义

\[
R(h)=2D(h/2)-D(h).
\]

h 的一次项消去，且

\[
|R(h)-v|\le\frac{M_++M_-}{8}h^2.
\]

若两侧三阶导也有单侧极限，进一步有
R(h)=v−[f'''(0+)+f'''(0−)]h²/24+o(h²)。这是接缝下的二阶修正，不称四阶方法。

若四次 value 评估的误差分别有界，误差还会线性放大。每个 value 误差均≤ε时，四点模板 [−f(h)+4f(h/2)−4f(−h/2)+f(−h)]/(2h) 的噪声界为5ε/h。solver 残差与 F64 舍入不能因外推而省略。

真实冻结 profile 由 binary64 构造，精确接缝位置未被区间证明。若中心相对真实接缝偏移 ξ，外推不保证严格消去全部偏差。例如局部 C1 分段二次、二阶跳量 J、|ξ|<h/2 时，修正后仍有 −J|ξ|/2+3Jξ²/(4h)。本补充记录原控制位置、理想接缝的浮点方程残差及两级活动集，仍只作有限 F64 资格；不把该条件 Taylor 界当机器证书。

## 3. 价格两侧二阶导的独立核验

本 fixture 的 risk_weight=utility_curvature=0，令 a=1+dt·discount、w=(1−δ)/a、s=u+v、d=service_cost·B。固定B、α、δ和a；本例B=1。设 T(s)=−(1−g(s))²、M=T'，以及

\[
K(u)=-\delta+2\delta g(u)-(4\delta+3w)g(u)^2.
\]

原根值恰可写为

\[
V=\frac{K(u)+wT(s)-wds-(4-w)du}{a}.
\]

target-interior 分支满足 K'(u)=(4−w)d、M(s)=d。因此

\[
u_d=(4-w)/K'',\quad s_d=1/M',\quad
V_i''=-[(4-w)^2/K''+w/M']/a.
\]

carry-binding 分支 s=1−3u，根值分子为
K(u)+wT(1−3u)−wd−4(1−w)du。所以

\[
u_d=\frac{4(1-w)}{K''+9wM'},\qquad
V_b''=-\frac{[4(1-w)]^2}{a(K''+9wM')}.
\]

两式在同一接缝状态评价。令 A=−K''>0、C=−M'>0，直接通分得到

\[
V_i''-V_b''
=\frac{w[A+3(4-w)C]^2}{aAC(A+9wC)}>0.
\]

这给出了差值的独立正平方形式。原低价侧为 binding、高价侧为 interior，故价格中央差分的首项偏差是 +(V_i''−V_b'')h/4，与原保存差值的正号一致。对一般 B，service_cost 坐标二阶导另乘 B²；对改变 B、law 或clock的其他方向，不能直接套用固定价格方向的二阶式。

新入口会且只会计算一次这个 F64 诊断，曲线只在预定 u0=1/32、s0=29/32 两点评估，保存 K''、M'、两种跳量表达、leading bias 及原误差减去 leading。该新数值由 Root 统一派发；本 SOURCE_ONLY 阶段没有执行它。

## 4. 固定补充菜单与判定

只读原件中的 seam baseline 和原5个 h 方向，按原源码顺序固定为 budget、deadline_probability、dt、discount、service_cost。逐方向仅新增 −h/2、+h/2 两次求解，共10 solve。40次 early 二分、H 容差4e−14、原 Profile/完整风险/core 原字均保持。

先对原35个 FD做保存数值的简单算术回核，要求原活动集列表恰好给出上述5个跨区方向；不自适应增删。原三项 forward_order2 保留原值和判定；不对零风险/零curvature方向使用域外负扰动。

每个新方向保存两端完整 core trace、profile、value与hex、u/v、活动集、原检查原字、D(h/2)、R(h)、解析梯度来源和正负差值。要求新半步两端活动集与原同侧相同；否则保留失败，不另选 h。R(h) 使用原阈值
abs(error)≤2e−7+2e−6·abs(original analytic)。
没有扩大容差或调整原 analytic。

price 二阶导的差值形式与正平方形式另用原 chain 门2e−12+2e−11·abs(expected)核同值。这个诊断不强制 leading 项恰等于原有限步误差；centering、三阶项和F64误差均需保留。

新的 all_passed 只描述这一次 supplement。输出同时保存 original_qualification_all_passed=false、全部102个原检查、唯一原失败、原计数及原未选30个FD。旧结果始终101/102，不被新成功重写。

## 5. 工作与失败前缀

固定新增：1 scientific entry，10 Profile 构造/10 core solves，5半步方向/10端点，5 Richardson值，1曲率诊断/2曲线点。另做35个保存 FD算术回核和5条菜单接合；0新 envelope、0 Torch import、0 neural F/B、0 encoder、0更新、0 warmup、0RNG请求。

37项新检查=1曲率同值+5活动集接合+5修正FD+16实际事件计数+7core计数+2root计数恒等式+1检查数。core 上界为 reduced attempts/completions各430、implicit roots/completions各440、implicit updates28160、residual evaluations28600、early updates400。正常成功的10个结果均须为 interior，因此前述两对次数和early更新共5字段精确核430/440/400；implicit更新与残差尝试保留上界。保存实际计数，不将未执行的上界当作已发生。

采用原首因保留逻辑：先登记异常再清理 diagnostics；已有 primary 时 close 只能记 cleanup。负数值检查继续固定菜单；真实异常或资源拒绝立即停止并保存当前方向、当前 profile、已完成半步、原失败、完整已观察core前缀。RESULT计数不含自身最后写，stdout给其精确原件身份。

## 6. 来源、执行与资源

采用 core blob a59274ac959d18b63229b4a6a2065436dac16f27，11850 B / SHA256 1275ec18a835694e23a1108ae8acc595fad50be01bc327fb7f4b4f0ce3884d34。原 VJP、evaluator 和全部旧菜单都不修改。本候选未 import/运行；本阶段仅源码、AST、保存JSON的身份与结构核验。

建议独占 ROG root/key：ndu-scalar-envelope-seam-282018-v1；同现有 venv Python，-I -B，从部署后直接一次 runpy，无子进程。具体请求300s/CPU100/2GiB；内部60s仅合作门，全生命周期由外部300s硬帽覆盖。完整请求与payload各≤256KiB。

部署5个Python、METHOD、RESOURCE_PLAN、INPUT_FREEZE、SOURCE_FREEZE和原RESULT，共10个只读文件。源/输入前后metadata与hash全部接合；source/inputs目录只读。新科学产物为PLAN≤64KiB、TRACE≤1MiB、RESULT≤1MiB，单事件≤64KiB，另有≤256KiB launcher结果。Root为唯一派发者；本作者不H、不安装、不复派旧key、不写普通ref。

这是接缝数值验证的独立补充，不是新的训练结果、生成优势、全域梯度区间证书或完整forward资格。
