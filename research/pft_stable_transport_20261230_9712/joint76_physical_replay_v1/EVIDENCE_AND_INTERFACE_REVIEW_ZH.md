# 76列精确编辑的同版本四物理块重放与 WSP 接口审阅

## 结论

最小可实施增量已经落实为一个415行、纯标准库的 source-only 模块，以及逐字复用的 affine_actual_spec.py。它不重解 Gram 或 Schur 系统，而是从已完成实际 witness 取同一 Λ，生成四个32坐标块，并在完整合并时独立核验全部228项精确约束、能量和候选身份。当前没有运行这段源码，未生成真实分块packet，未作多机或原生权重发布。

真正尚缺的接线不是另一个权重求解器，而是：原数据一次完整读取与packet冻结；有限实测的四块生成/完整合并；F32存储与原生门；与实际F32父文件、受支持owner以及质量证据解释器绑定的最终发布。新的源码解决了前两步所需的数据协议和计算接线，不能提前宣称后两步完成。

## 1. 理论与原实际接口

已完整读 hepta-papers 固定2492b603c3731dd0de75b9986ae7cf504d490770的 shared-static 附录。其物理坐标分块定理适用于同一父权重、特征、目标、坐标metric和公共乘子；它不允许每个owner各自解一份完整目标再相加，也不把constraint列分片当成互不耦合的物理坐标分片。[附录原源](https://github.com/TrillionniumFoundation/hepta-papers/blob/2492b603c3731dd0de75b9986ae7cf504d490770/papers/LLM_theory/source/appendix/13_shared_static_realizability.tex)

原 Schur driver 直接保存 joint_dual、candidate、minimum_half_energy、joint_dual_lower、original_context、input_lineage 和 all_228_constraint_residuals。其 joint_dual 由旧44列共同乘子 ell−L Aᵀ 与新增32列乘子L拼接；candidate 使用全128维 lift。source中的“physical_reconstruction”是各块的限制公式，实际调用是同进程全128维重构，不能改写成原来已有四个worker。[原实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7dd45d79122ae19cdd0793598ee369973e0c912a/research/pft_stable_transport_20261230_9712/joint_schur_actual_v1/run_schur_extension.py)

本轮读到的完整ROOT_METADATA报告rank76（旧44+新增32）、compatible=true、7次solver均返回、2706082项登记工作、10496个F32值解码、零模型/NPZ/checkpoint读取与零F32 cast。其原whole-child CPU为100.879166+1.365289=102.244455秒，观察wall133.41996437000034秒、RSS34080 KiB；parent cutoff另列，不能合并成全环境成本。最小半能量约0.4889282325638791，新增半能量约0.2114884011335833。这里是在读取作者已保存metadata，未重新核算完整真实有理数组，也未把metadata当作新replay成功。[固定元数据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3410669fb1644bd9ce782752f5fca8aef176e9d7/research/pft_stable_transport_20261230_9712/joint_schur_actual_v1/actual_observation_v1/ROOT_METADATA.json)

原目标仍为固定D合同：Q=[0_32,Dᵀ,0_32]。新增32点已经曝光且原先失败，属于新增拟合保护。旧Y的stored-f32身份保留在历史context中，不表示Y对原44条D等式精确可行，也不能用它的能量当精确预算。

## 2. 新源码具体做什么

prepare只接收四份硬SHA原件bytes，验证原终态、witness/summary链接、原零残差和公共能量，然后从同一capsule切出四个局部packet；不执行数值求解，也不调用模型。每个packet包含32×76个F32特征值的原bytes和3×32个F32父行的原bytes。raw局部payload为9728+384=10112 B；JSON/hex实际更大，源码按最终wire计数。

公共context包括完整来源、原问题语义身份、共同Λ、Q、76列顺序、三行ID、四个物理区间、四个packet SHA及sealed候选块SHA。worker必须接收独立固定的expected_context_sha256，不能把自己传入的common再hash一遍就当成“当前版本”获得授权。

worker s计算：
U_s=ΛX_sᵀ，W_s=P_s+U_s，C_s=U_sX_s，e_s=||U_s||²/2。
它既核共同context，又核本块W_s的规范序列与原sealed候选块一致。回复不携带“全局已可行”主张。

merger拒绝重复、缺块、错坐标、旧context、错packet、非规范有理和伪造回复；从每块W_s−P_s独立重算C_s/e_s，再核ΣC_s=Q全部228项、Σe_s=原能量，并按物理坐标拼回3×128候选。回复乱序可以接受；owner ID 与坐标区间必须一一对应，不以网络到达顺序决定坐标。

证明不依赖重新求解：U=ΛXᵀ且UX=Q，使U与所有可行核扰动正交；完整合并就得到同一Euclidean最小更新。每个W_s又精确匹配已封存的原候选，因此这是原求解结果的数据重放与接线核验，不是第二次优化，也不是新的模型质量实验。interval_verify已独立纯符号核对这一分块条件，特别指出F32 cast后不能沿用该stationarity；本源明确不cast。

## 3. 现有 runtime/WSP 能承接到哪一层

以下均固定在 hepta-runtime e8ae5b5fd2dbf8ced7c7a443581cf4556198efed。源码存在不等于本会话工具可用，也不等于已部署给当前模型。

| 实现 | 可复用的真实接口 | 本次不能推导出的能力 |
|---|---|---|
| src/mcp/weight_artifact_cohort.rs | request_id、完整父checkpoint SHA、五项identity SHA；1..32个唯一tensor，合计≤1024元素；调用全局/成员norm门；durable intent、owner lock、candidate/manifest目录原子发布与完整readback；未知只原identity reconcile | 不拥有production incumbent，不执行推理/质量评估，不做活动模型CAS；norm算法依赖closure不是本次独立全文证明 |
| src/mcp/weight_artifact.rs | 对一个tensor最多1024项精确F32/F16/BF16 byte编辑，stream source≤2GiB；完整旧bytes与source SHA；独立不可变artifact及reverse patch | 不能自动绑定本次共同dual和列合同，不能把artifact创建视为训练或部署 |
| research/wsp_native_chunks_20261230_a9c0/weight_artifact.py | bounded F32 safetensors整tensor替换、既有native chunk核、before/after固定时点source checks、保留pending/intent/uncertain | 16MiB适配器上限；production_cas=false，production_adoption=false；不是命名空间完整活动版本锁 |
| experiments/weight/hia_wsp_owner_integrity_20261222_a467_v2/wsp_parameter_owner.py | 规范typed wire完整head比较；generation/epoch/artifact/state/reservation；SQLite事务；intent/UNKNOWN不重放；quality_pending后外部质量解释器接受或精确逆向恢复 | 是F64研究参数owner，未自动接入当前F32 Pythia loader；production_applied=false；质量回调新请求不保证全局exactly-once |

[cohort源码](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed/src/mcp/weight_artifact_cohort.rs) · [immutable artifact源码](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed/src/mcp/weight_artifact.rs) · [F32 inactive publisher](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed/research/wsp_native_chunks_20261230_a9c0/weight_artifact.py) · [完整head owner](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed/experiments/weight/hia_wsp_owner_integrity_20261222_a467_v2/wsp_parameter_owner.py)

一个具体接线限制：cohort validate明确拒绝同一tensor的多个member。因此四个lm_head物理坐标块不能直接伪装成四个cohort成员分别发布。完整merge后才可形成同一tensor的最多384项编辑；如果最终字值有不变项，可少于384。这仍须真实、封存且dtype/name/完整SHA匹配的父safetensors文件，以及独立F32/native门。

另一个具体限制：科学父head的F32 payload为25755648 B，单head已经超过研究F32 publisher的16MiB cap。该限制不适用于Rust2GiB artifact API，不能把二者混称“runtime无法保存模型”。1536 B选中行的独立artifact可以验证数据交换，但不等于25.8MB完整head或全模型安装。现有checkpoint完整SHA、科学内存F32 parent head SHA、一个可直接发布的完整F32 parent文件SHA，是不同身份；本轮没有把它们等同，也没有导出新模型文件。

当前工具目录只观察到 weight_artifact_patch/restore，没有观察到cohort专用工具入口；没有调用这些工具。owner README中的196个F64、native进程及质量拒绝回滚，是另一历史对象的作者记录，本轮没有读取其私有原回执或重复执行，不能充当当前76列候选的质量接受。[历史owner说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e8ae5b5fd2dbf8ced7c7a443581cf4556198efed/experiments/weight/hia_wsp_owner_integrity_20261222_a467_v2/README.zh.md)

## 4. 费用和“高效”尚需什么证据

源码不把共同dual当免费广播：prepare同时给出common唯一字节数和四次单播字节数；四个原始局部feature/parent payload各10112 B，加上规范JSON开销。reply包含96个候选有理数、228个局部响应有理数和一项能量，其精确有理表示可能远大于1536 B的最终F32三行。没有运行packet编译前，不能预报真实包大小或通信加速。

固定计划的四次生成登记117892个有理操作，独立merge登记60668，总178560；hash、JSON、分数约分/内部整数、源/数据读取、进程启动/收尾、复制、传输、归档和失败成本都另计。该数不能与原求解器2706082计数直接相除报告speedup，两个计数对象和位宽分布不同。

首次只需同一已有输入的prepare→四块生成→完整merge。可先一个进程保全真实wire，之后若研究独立进程或多机，另立真实route/所有权/失败协议，而不是在日志里把四个函数调用改名worker。共同Λ仍来自一次全局求解；这项结果可以证明分块应用正确，不能证明权重学习过程已经完全去中心化。

无需重算原Gram、原七次solver、F32后处理或模型forward。最有价值的新增观测是：同版本四块能否独立产生原精确候选、旧版本/缺块/错位是否明确拒绝、全量wire实际多少bytes、每方实际费用，以及完整合并之后是否仍能通过既有存储/原生准入。未齐块仅保留局部记录，不能据候选的某个局部成功更新活动模型。

## 5. 交付与证据范围

执行源只有 physical_replay.py 与逐字复用 affine_actual_spec.py。没有新增求解器、RNE算子、长任务wrapper、网络服务或资格框架。PROTOCOL_V1_ZH.md给出函数参数、数据布局、caps、建议一次有界资源和有限新增负控制；全部仍待审/未运行。READ_SOURCE_IDENTITIES_V1.json精确列每个原文件的完整SHA和本轮语义阅读范围，目录枚举不算全仓审计。

本包不包含私有State、实际数组值或外部绝对路径。它作为既有Git研究工程的source-only未引用tree保全，不写commit/ref，不重复存Library。最终实际packet/context SHA、worker回执、独立merge结果、完整进程成本、F32/native与owner接入结果，均保持未取得。
