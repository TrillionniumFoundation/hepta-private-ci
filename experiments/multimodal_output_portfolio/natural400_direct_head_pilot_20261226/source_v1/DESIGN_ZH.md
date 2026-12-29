# 真实 natural400 固定单坐标 head 编辑：源码候选

## 1. 本片闭合的接口

本片把已经完成第一次 37 项资格的单行数值 QP，接到原 natural400 的真实所有者、输入、完整 400 状态 readout、硬媒体生成和完整训练八行 CE。它不是新的通用训练器，也不替代运行代理负责的完整自然训练。所有新函数尚未执行。

入口为 `nhp_study.run_pilot(owner, kernel, baseline, bank_root, adapter, meter)`（全参数按关键字传入）。owner/kernel 来自统一成功 C 恢复器的原字，不调用原 sin 初始化。baseline 是同一份 C 的训练初态记录；公开 Python dataclass 不构成认证边界。根代理须先核实际正常 host exit0、完整外层归档、原 science manifest/frames、全部 47 项及存储/终态门，并冻结输入 binding。恢复器不重建旧 Tree，本片也不重新封存一个伪造 Tree 以通过 Bank。

`Recovery.load("train")` 的五个原记录是 observations、actual_static_tree、actual_complete_emissions、actual_hard_scores、actual_static_objective。只展开 train typed 数据。完整归档或目录哈希可能读到包含 eval 的字节，不能写成“从未读 eval 字节”；本片不展开 eval 特征/目标/目标值，不以它们选候选。

实际成功 C 的 B 是自然 static15 的原 external CE 返回词，绝不借用旧 digits/full885/Gram 数值。根报告 C 已通过不等于本候选已经读取或运行恢复器。当前源码准备为零 bank 读取、零 QP、零模型/codec。

## 2. 为什么付两批 static8

原 `Bank.reward_targets` 要求一个真实 `core.Tree`，且 observation、embedding/missing、全部节点和每行四个 payload 必须对应完整生成。已保存的 typed 字段不能冒充这个 live Tree。因此第一批用恢复出的原 owner，在本次新计费调用中完整生成八行 static，逐算子返回先持久化，再调用 emit_all 生成 32 个实际 payload；此时新目标读取仍为零。

完成后才允许原 Bank 打开训练 8..15 的 32 个原目标。它们只进入离线 QP/硬评分，不进入 core/input/readout/head/compose。第一次完整硬评分和原 actual objective 用来核对 C：八行 readout F64 字、32 payload SHA、八个 exact gross 全部相同；CE/NDU 记录逐字相等与各自绝对差，使用预先固定的 1e-12 容差。不相同且超门即失败，不能看结果再放宽，也不以本次值替换历史 B。

第二批是候选新 owner 的完整 static8。它仍走相同真实 input→initial full400→readout→四 head→硬 compose→score→actual objective。原代码 static15 是真实独立入口，不包含额外 dummy cubic、不做16-tick refinement，也不把未调用的 actor/innovation/C0 宣称为实际工作。本片有真实 400 状态，但不是动态 21 节点树性能实验。

## 3. 唯一的固定编辑

在新 bank 读取前固定 row0，即原训练 index8，image mode1、flat offset792。原 damage-mask 定义为中心16×16 RGB；792=96×8+3×8+0，来自观测合同，不由目标推断。若该位置不是当前输入允许的 missing，直接拒绝，不选择另一位置。目标值是完整生成后才读到的原 RGB 整数。

只允许第792行的16个权重和1个bias变化。其余 825310 个词保持原字；原825327参数包含812736 head词、12409输入词及182控制词。已有 materializer 重建 canonical QP 和 exact KKT；新 core owner 通过原 constructor 建立。不存在“把新 head 偷换到旧 owner”的路径。

增广 feature 是当前真实 root readout 的16个原 F64词和精确bias1。目标码通过 guard=1/1024 的严格内部量化单元及96bit有理 atanh 外包围，得到 inward-safe raw slab。原单行投影解
`min 1/2 sum_j (w_j-w_old_j)^2`，17词盒为±4。metric在本次固定为全1。构造、求解、生产者证书检查和消费者 canonical 重建/证书检查全部保留；同一 Budget 上限250000次显式有理运算，32768中间位，原存储 Fraction 合同仍4096位。

实数 slab/KKT不认证F64矩阵乘法、NumPy tanh或实际ties-even整数输出。转换后的机器词、rounded slab slack 和实际硬像素都保存。选定像素没有命中就是正常候选拒绝，不能把QP证明当作硬输出证明。闭合内部 QP 不可行也不证明原开放量化单元或所有 head 不可行；不再求外放松、不换坐标、不搜索第二候选。若数学/资源/存储过程报错，保留失败前缀，不自动重试。

## 4. 共享头冲突必须在全部八行暴露

一行17维约束的最小改动是条件凸子问题；同一17词会改变其它训练行相同图像坐标的输出。因此必须重新完整评估八行。源码保存八行真实 feature字、八个原目标码、共享同特征/不同目标的碰撞诊断，以及每行原/新整数、四模态质量、joint gross、费用和质量退化标志。

full400状态、输入 tape、readout的原字必须与本次初始树相同。所有非选定参数词不变；所有八行除image792外的硬坐标不变。可允许其它行在792上出现取舍；本协议没有额外要求逐行Pareto不降，不能事后偷偷加此条件。所有退化行公开列出，不只报告被编辑那行。

正常接受必须同时：
- 选定row0的实际硬整数等于原目标；
- 完整八行的实际 external CE 比本次初态严格高于1e-12；
- 候选实际 CE 不低于固定历史 C train B；
- 所有权属、完整输出、费用和状态不变的核验都通过。

CE比较取返回binary64词所表示的精确有理数，不声称严格外包理想实数或整个IEEE图。静态 NDU/CE等价误差仍另核2e-12。此片的科学主张仅是静态 decoder 编辑；没有新动态 NDU gate，因此不能拿它宣称 query/继续/actor 优势。同一候选 generator 的 static 比较就是这里真实评估的候选；未来动态训练还必须另算同代 static，并保持历史 B。

## 5. 费用、原件和失败语义

正常 materialized 路径有2批、16行生成、64个完整模态head及64硬payload，32个训练目标读取，1个QP。每批八行均各付 static15，加原 setup=1/1024 与可见 sample copy/2^24；离线抽象路径工作总240。新QVI ticks/C0/VJP/foundation forward均0。强制static actor函数仍有两个实际元数据返回，不能把其调用数误写成动态控制器实际收费。

固定共享指标会记录16个conditional target exp和16个actual objective追加 exp；这不是整个NumPy/C0/检查代码的全部exp算术。QP、owner复制、hash、读取C、codec、读回、存储和归档另计实际CPU/wall/bytes。不能把新生成基线或拟合工作当作部署免费工作。以后若真采用已接受头，单次部署仍按该静态入口收费，不重复扣离线240。

每次原算子由原 Patch/Meter记录真实request/return，再断言。生产数值返回和存储确认计数分别保留。银行postcheck、Budget最终账、failure marker各独立尽力执行。输入 owner从未原地修改；候选直到完整计数与最终结果 capture后才返回。经济拒绝正常返回原owner；异常不返回可采用新owner。外层完整success/close/manifest/归档由实际root-reviewed wrapper负责，callable结果不等于部署许可。

## 6. 执行前尚须完成的具体部分

本包有可调用科学桥与固定接口检查/成本合同。统一恢复器及实际 C 输入 binding 由运行代理提供；metadata adapter只映射其已验证返回，不复制初始化或原矩阵。实际外层需固定此完整源码闭包、恢复器完整身份、真实 C 原件/输入SHA、解释器/NumPy环境、fresh输出目录、唯一operator key和本协议资源。它必须在启动前以原成功37/47和根授权作门；结束同时核RESULT/PROCESS/manifest、原始stdout/stderr、完整archive与正常host终态。未冻结的入口不能直接执行本callable。

原train8/eval8均已经暴露。此处只用train8，不读取新bank，不接517，不把首次编辑后指标当独立泛化。


## 最终执行器与输入绑定补充

早期callable草稿后的本候选已补 run_pilot.py、nhp_success.py、execution/supervise.py；实际方案以PROTOCOL/PLAN_FIXED和README为准。根binding原2637字节与canonical身份分列，不硬编码聊天CE。原C ZIP完整验收是根冻结binding的前提；共享loader重新核指定控制、全science成员和frames，不宣称另跑原ZIP全CRC。新pilot自身原档由child保全及outer逐SHA/EOF CRC验收。父I/O/调度不宣称硬实时。
