# 三根视图不等式修正：模型与数学接口独立窄审

固定包 97f035d069b357ce2d106a8a46630d618df3d2e3；模型 51e8c4b80df465cacc44ff2edecbdcd6e32762f7（497 行、25,092 B，SHA256 739e5586cc18e4747626c7cb633cfc8bc723a3d8440392215d7af8ce6ecbb288）。
结论：本模型及所列数学/调用接口未见静态阻断。没有执行模型、求解、AST、H 或 ref 操作；不以本审阅冒领实际成功。
ROOT 已另行通知唯一科学任务 1a28de0c911-774e-83f3 启动；本件不是其执行前批准或该任务结果验收。

## 实际阅读与差分

完整读模型497行、合同 bbbf41d8dbaf7f50758e173a89d620d9e2b9f695 的31条及三替换 c749814d5ada2b952d4f18bf0e476122e87677ba。
相对 d04a0e3519fa555361b0de2bdd6708120834cbaa 三块双向原字恢复；原 initial/head/flow、全部 soft objective 和原 propose soft step 原字保持，仅 cost_scope 描述跟随新增修正。
另读原 codec1e6ede 的合法UTF8/step/decoder/emit相关正文、tree a7a224 的完整 build_tree、worker c6eb7 的实际调用/准入与单线程 deterministic 设置。
worker/parent/总输出资源由独立 peer 5d3a0e15c868cfedef75263a5c4dc1bd9e20e8fd 覆盖；本件不重复冒领全534/490行监督审计。
设计原件 de176f0dc96cfa9efd558ab1dcaec83084b78124 固定同一模型SHA、24视图/顺序/半径/门槛。未据本次观察新增或选择 eval 参数。

## 候选生成的数学含义

post-soft 八个实际 initial h 冻结，三个 private views 与实际 head 的 sigma=0,−1,+1 公式相同；z=[private,1]，17维且1≤||z||²≤17。
123个目标槽×3=369组、22,009×3=66,027合法竞争者，固定目标只用于训练约束/验证，不进入实际 decoder 或树 actor。
选最大竞争分数、最小token并列者；违约量δ>0时，目标行加δz/(2||z||²)、竞争行减同量，是实数单半空间的正交投影公式。
逐行盒投影与每扫合并球投影可能使其它约束重新违约；F64近似及有限64扫没有QP最小范数、收敛或不可行性结论，源码明确如此。
不再要求24×17矩阵满行秩；rank≤17不自动拒绝，但也不证明全部不等式有解。真实同特征冲突仍可能失败。
R_gen=8191/1024、γ_gen=1/128仅为固定生成参数；最终R8/γ1/256另由实际F32检查，不能把新R称原STEP1/8或总soft+repair半径。
work/center为独立F64副本，候选生成不就地修改原soft权重。只有全部最终门通过才返回trial；明确有限stop返回原soft candidate。
共享check错误或非预定Torch/合同异常仍传播原失败路径；4CPU/8wall是setup+循环的协作检查窗口，before/after probes另入repair成本，不是硬native操作时限。

## 实际 F32 和字节终检

全部25槽先暂存后一次F32转换；全64槽finite且在[-4,4]，之后不clamp。尾39槽和所有非文本参数保留，八个initial再逐tensor相等核。
109,225个实际改动词用2^-149整数表示，合并平方差≤64·2^298；整数比较避免浮点范数验收误差，但不证明本生成器是最小编辑。
每个实际F32头64×257先全finite；目标token对全部合法竞争者的整数差≥2^141，精确对应γ=2^-8。
验证沿固定完整目标前缀建立合法集，并再次调用同一不读取target的真实UTF8 decoder/emit/decode，完整payload须等目标，包含EOS位置。
严格正裕量排除合法竞争者并列，按位置归纳可保证这些固定视图的完整目标字节；这不推出其它反馈h或另一平台运算等价。
before/after实际head各24，最多48/提案；initial8或16，lstsq0。worker检查实际字段，再运行原完整tree CE与固定μ四增门，修正applied不替代接受。

## 路径保证与保存边界

73个canonical路径中，初始文本保持的1+3×2×7=43条，加首text的两个根创新随后不再text的2×7=14条，合57。
剩16条最后一次text在反馈状态，不由根约束覆盖；57/73是固定μ的路径比例，不是实际policy加权质量或CE保证。
要推出相对旧模型的文本严格增益仍须旧μ_text<57/73；不能只因soft下降、root通过或本轮applied就声称B通过。饱和、其它模态下降或CE失败仍应HOLD。
所存feature/head SHA、payload、最小margin和整数范数不是全logits/soft checkpoint；仅这些hash不足以外部重算全部约束和半径，合同已明确。
32项独立文字/身份/计数核为06d34bdf487315f20fa4b161f9c5756d53d70927；不新增数值实验、测试框架、轮数、旧门修改或预算。
