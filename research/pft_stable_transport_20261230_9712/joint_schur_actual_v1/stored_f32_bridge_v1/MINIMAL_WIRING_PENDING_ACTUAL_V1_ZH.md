# 最小接入清单：待结果返回后才能冻结

当前仅纯函数草案 joint_storage_step_draft.py；无main、文件读取、资源wrapper、测试或准入请求。它复用已审RNE函数作为显式参数，不重新实现舍入，不运行旧22 controls。完整I/O/lifecycle沿既有一次postprocess的模式，只更改下面有限来源和科学body；不新建分层runner。

## 必须等待的三个身份

1. 接受的Schur实际终态与SOURCE_FREEZE。计划对应tree aaf36dea9a2b21f1845205390297c1368a916830，freeze017ea2d51e1833d03d798545ecbaec3f750f837a98fedad1e784ec74970bff45；实际执行结果尚无，不能只靠计划freeze填成功。
2. 该次SCHUR_WITNESS.private.json完整bytes/SHA和SCHUR_SUMMARY.json完整bytes/SHA，均pending。只接收completed_compatible及完整228个零残差、共同dual已验、source前后同、明确exit0的组合。
3. 原INPUT86,463B/SHA1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316须与新witness.input_lineage中的身份逐字段一致。读取这一原件不需要再读旧witness、summary或重解原优化器。

若新结果不相容/失败/未知，记录无候选，RNE调用0。没有备用候选和自动再求解。

## 既有真实字段到纯函数

- optimum = 新witness.candidate，严格3×128规范Fraction，每个≤32768bit；绝对权重。
- ideal_half_energy = 新witness.minimum_half_energy。不能拿旧Y的objective代替。
- parent_raw = 原capsule.original_rows，offset22528/1536，SHA c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab。
- H_units：原protect_hidden32，再teacher_hidden12，再parent_new32_hidden32，各行按原F32位值解码为2^-149单位。六段capsule SHA、segment元数据、行hash、head IDs和旧/新call顺序都核原件；不取新hidden。
- q_units = [0_32,Dᵀ,0_32]的2^-298单位整数，D仍由已发布affine_actual_spec.py（1bfb7eef…）的36个固定hex精确转换。纯函数的shape/零保护检查不能替代这个外部D身份核验。
- rounder = 原round_binary32_exact，完整源SHA59b22bce…逐字节绑定。函数参数不是任意第三方rounder，也不是malicious-Python安全边界。
- trace为空caller-owned dict，异常留下partial动作数量；实际进程与文件写失败由已有外层记录。

原capsule整体base64解码一次；数值输入只需K5632+F4096+P384=10112个F32、3个I64、36个D。oldY在capsule全SHA内保持，但本步骤不再次数值解码，也不计算旧Y残差/旧problem hash；原语义绑定继承被接受的新Schur接线。新RNE输出384词再做位值核验，和10112原输入词分列。

## 最小输出和计数

纯函数返回raw_rows1536B及诊断dict。实际适配器必须先取出raw_rows写唯一新行文件，再用原exact(hex分子/分母)模式递归编码Fraction，并将残差/envelope整数写hex；不能把包含bytes/Fraction的原dict直接json.dumps。

完整3×76 R、3×76保守β、每坐标half-ulp指数、每行最大实际error、Q、精确Cstored与Cjoint带符号差、严格可行时才有的gap、192保护比较及parent词位差全部保留。teacher容差和native margin/argmax/protection均null，除非后续另行冻结真实证据与gate；不能自动用历史γ补值。

固定科学body：384 RNE（遇失败可提前停）、384精确error核验；228×128个残差乘加及同数β乘加，共58368个dot product和58368个dot accumulation；228 residual subtraction；384 update subtraction、384 energy square/add、384 b²/add。这些是登记动作，不是全部Python/整数位复杂度。无solve、model、NPZ、旧controls。

预计最终结果JSON可用原1MiB上限，另1536B行文件；实际新witness可能较大，读取/解析AS门须待其真实size确认，不能凭旧2.5MB witness成本预报新成本。可先评估原CPU29/30秒加单进程/单核模式；任何资源不足都是该新任务的真实失败，不重派或自动扩大。本文未设实际请求、未承诺该预算能成功，也没有运行任何控制。

## native剩余门

当前raw42008 capsule不包含全词表outside分数，也没有可对新行引用的已验证Torch误差合同。可沿既有完整native结果/冻结模型输入使用前文条件界，或另经root授权观察新候选实际native输出。本步骤既不创建该native实验，也不把stored-real保护成功等同native或自由EOS成功。
