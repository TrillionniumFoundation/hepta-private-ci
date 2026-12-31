# 普通 Owner 固定运行闭包的研究分支来源对齐

## 已实际完成的比对

本轮只读 Git 原文并进行标准库字节/AST核对，没有导入候选、模型 forward、求解、训练、资格复跑或 Git 写入。

比较父提交为 `fdbeffd5cce7ec7d7ad0b186887ea5d02a1e051e`。后来发布 Native Event 77 件的提交 `638c5937cd32247fe52b93d38bf26148196d62ab` 仅作为新派生资格输入的完整正文来源。二者没有被混称为同一提交：

- 原资格声明的 17 项来源均取回完整 Git 正文并重建 Git blob：16 件逐字相同，只有 `tools/hcsn/leased_stem_20261230/model.py` 不同。
- 再纳入原 plan 的 AGENTS.md、R2 model.py、clock model.py，共 20 件上游原件；新增三件也逐字相同，所以仍只有一件不同。
- 原 plan 剩余 13 件是新接口/资格源码及冻结元数据。在 fdbe 的新 namespace 查询得到原始 404；在 638c 的各自发布路径逐件取得完整正文并确认与原资格输入相同。
- 原 plan 共 33 个输入都与恢复的原资格 pin 一致，并且每个输入都具有上述上游或派生映射。32 同/1 异若跨这两个提交汇总，只表示映射结果，不表示 33 件曾同时位于 fdbe。

`CLOSURE_COMPARISON_V1.json` 保留逐项路径、分类、两侧 bytes/SHA256/Git blob 和源 URL；`acquisition/` 保留 34 份完整工具原响应；`branch-fdbe/` 与 `published-638c/` 保存解码原字节。比较器只用 Python 标准库，结果0，未调用任何候选程序。

## 唯一建议源码变更

建议将 `candidate/model.py` 的固定完整 15886 字节复制到原研究分支同一路径，独立提交。它就是实际资格所用的 ce74 主分支原件，没有编辑候选源码：

| 版本 | bytes | SHA256 | Git blob |
|---|---:|---|---|
| fdbe 旧 model.py | 15362 | `9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b` | `8f8a92a1b9516e702660f2f103d491989348666c` |
| 已资格固定主分支 model.py | 15886 | `886f48b9295c16763c3c0e8caa8dd3df5caf86171bf16a3cfc2c595787d9f9b1` | `c3feaf2f06fb22f424b668a4c3076c7284ff2ba9` |

最小 diff 位于 `candidate/FROM_FDBE_TO_QUALIFIED.diff`，增加 10 行、删除 2 行。15 个函数/方法的集合相同，仅 `Stem.edit` 的 AST 不同；将该方法 body 局部替为相同占位节点后，整个模块 AST 相同。原 Owner、NativeEventOwner 及其来源守卫不修改。

差异是在求解器 proposal 转为实际 float32 readout 后，明确拒绝非有限值及超过原 max_norm 的实际 float32 更新，并补充实际更新范数/物化约束报告。原 edit/protect 残差门保留；没有更换 solver、family 切片、更新预算或 model identity 算法。完整原文见 [固定主分支 model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce74c9f0c8a7d09748f91271f39b8fe4f5457853/tools/hcsn/leased_stem_20261230/model.py) 与 [研究父版本 model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fdbeffd5cce7ec7d7ad0b186887ea5d02a1e051e/tools/hcsn/leased_stem_20261230/model.py)。

## 调用与身份影响

`Stem.step`、`initial`、`validate_state`、`replace_readout`、`dumps`、`loads` 的函数 AST 均不变。Native Event V1 实际资格没有调用 `Stem.edit`；因此已有事件资格不能当作新增 edit 拒绝分支的动态覆盖。本次比对也没有产生这类运行证据。

`runtime_id()` 把完整 model.py 与另外四个固定文件、NumPy 版本和机器/端序编码在身份中。按原字节编码仅用标准库重构，在原资格绑定的 NumPy 2.3.5、x86_64、little 环境参数下：

| 来源 | 重构 runtime identity |
|---|---|
| fdbe 旧 model.py | `2ac2d077c6faab3a94c1a9724e9db7ed2f0501d6200e196984524bbb378b5ed0` |
| 对齐后的固定 model.py | `a807389eda3ff4dbb142556dc4803024affc466e92242596dac998093e3e76fb` |

这不是新机器执行测量。上面的旧 runtime 恰与原 HIA NPZ 元数据相同；对齐后，原 NPZ 会按原 `Stem.loads` 的 runtime 检查拒绝。旧 payload 没有因此被证明在研究父版本完成 HIA 执行；它只有该 runtime 元数据相等。

所以此单文件对齐具有明确的持久格式兼容性影响：旧 runtime 的模型、core identity、对应 State/Owner 数据库不能隐式改写成新 profile。保留原 NPZ/数据库/历史版本，不自动重绑元数据，不修改 runtime 算法，不声称旧模型继续可加载。已经实际取得资格的新 NumPy 软件夹具绑定的是 a807…，并且它的来源/数组/模型身份原件已完整保存；不把其软件资格扩大为原 HIA 资格。

原 NativeEventOwner 的 MODEL_SOURCE_SHA256 已严格要求 886f48…；对齐可消除研究分支当前明确的来源守卫不匹配。完整 14 个运行文件仍需与冻结输入一致，解释器/NumPy/平台也仍有原门。文件对齐、来源门满足与在新提交完成运行验证是三种不同事实，本报告只提供前两者的可审阅候选依据。

## 发布范围与保留证据

由根代理审阅后执行一个普通源码文件的独立提交，12 行 changed lines；现有 AGENTS 的复杂变更 <500 行边界内。根代理负责原 just fmt。这里没有改动仓库，也没有为格式化或兼容性问题重跑原三阶段资格。

本次完整比对包单独存 Library。原实际的唯一三阶段终态、21 数组原字节身份、18 软件 case、HIA/runtime 拒绝和 NumPy 夹具边界仍由原 complete-actual 包证明。下一次显式 active Cell / 新租约 / 冷重开事件资格将使用新独立协议，不能把源文件对齐直接计为该闭环完成。
