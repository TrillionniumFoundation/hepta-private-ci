# R12 固定输入包构建记录

源码包冻结于 8f002e40209b849d55f56a33a35f3e006a63bf70；科学资格源为 0db0566a3bc844420d91b080091f115829db0f46。执行清单 SHA256 为 028add7630ca68aa22b6ba628fdaf8c2c46f512771360e810b11c62e716538ad。

本次只复制和核对原有输入、生成运输源码、执行 AST 语法分析。没有运行生成的 inspect/execute payload，没有导入 editor/core，没有新的金融求值或 ODE。

## 实际构建

HeptaRuntime ROG 构建作业 1a2cc9aeb37-13a23-4eb2 正式 succeeded、exit 0，stdout/stderr 完整。构建 UUID 为 8c2ddbcd-893b-4cfa-a6f9-362bd6f801f8；内部构建 0.395990051998524 s，实际 CPU affinity=[0]，RLIMIT_AS=256 MiB，峰 RSS=43905024 B。所有复制源/数据和 manifest 字节均相符。

原 PACKAGE_BUILD.json 为 3741 B，SHA256 ed437fc96acc378b01ce7fda973775ef6dd776e57ebdcc81e053a85d9e4e78a2。原件与终态另保存在同目录，不以本说明替代。

构建根为 /home/qian-qi/work/hcsn-joint-rate-fano-r12-package-20261231-v1：

| 运输源码 | 字节 | SHA256 |
| --- | ---: | --- |
| r12_colab_inspect.py | 1936372 | 13198835a1289fc9da0784b072e647a499633868893fb6c84746a5bdccf01d15 |
| r12_colab_execute.py | 1936372 | c95d3d745e7342f56d26e9df093c9b04e33b1d12244bb9f70d896988a542005c |

这些源码中的 provider 是未来运输目的地标签，不表示已经在 Colab 执行。正式科学执行仍为0，cloud allocation为0，资源审阅及执行准入尚待根节点完成。

## 复现输入与构建

使用该冻结源码树，按执行清单在 inputs/ 放入两个原件：FIELD.json 与 FINITE_INVERSE_RESULTS.json。FIELD 可从已发布的 R11 原始 ZIP（2f5e9bfb4125e63c248d6b618b731c9e47c8b473、4011107 B、SHA15750192e8026bb689d11daf117eae1371a3aff8ee8fa14195bcefe87408713a）取其固定输入快照，须再检查展开后 6858811 B 与 SHA46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6。

小域结果直接使用 f51ea3a1647c65c5e98db6de00784f14e757a8ac 下 rate_variability_20261231_r11/finite_inverse/run_v1/RESULTS.json，87413 B、SHAbb31ab2c609893e95478488d87712ab40f9eba5c5b85e2506e0425151e9f9ac8。不得替换为后续更大域或向外显示摘要。

固定 builder 的 CLI 接受 --root、--manifest-sha256、--action inspect|execute、--provider、--output。运行 builder 只生成相应 Python 运输文件，内部解析 AST，不执行该运输文件。科学运行须另按根节点准入及正式 HeptaRuntime 路由执行。

## 分开的 AST 身份

修订 editor 的本地 AST UUID 为 a3be4210-df23-4871-a0de-bf5056dac5db。完整四源 AST UUID 为 b55ac935-2805-46fe-b0b9-4aa969d481f6，0.19371807100105798 s、1 CPU、128 MiB，四源均语法通过且 0 源模块导入。

较早旧源 H AST 请求 1a2cc842b97-13a23-4df7 的启动返回 UNKNOWN。随后同身份只读查询超时，再查询出现远端 job metadata 缺失；未重派该请求，亦不能凭缺失断言从未执行。该历史与当前修订源本地 AST、当前已成功包构建明确分开。它没有被当成科学成功或包装执行回执。
