# Source-memory 域合同：恢复版本 v2

这是基于已发布 v3 提交 `a3a815667c206f30037da16428f2eb8fa4db3adb` 的新实现，
不是丢失的未发布 `a3fcd451ab719b45e4baee3ecd1bc98a80f4d478` 的原字节恢复。
原 ROG Git 对象库没有后者；GitHub 按完整 SHA 查询也返回未找到。
原 48 次程序反例的晚期提交 `e3c496946897a07e9517a18d1a76614fab441fce` 同样未恢复，
本版本不把对话中的历史数字计入当前可审计观测，也没有重跑这些程序。

## 恢复范围

v1、v2、v3 的远端分支和原 origin 读回一致，没有同前缀 v4。
143,880,272 字节原 bundle 保留在 ROG，完整 SHA256 为
`8670db4c173e1e7f99a602b7611995f11aa37115c48b87363bab589db0e8abdc`。
该 bundle 含旧 `d15fcc8d` 基线前置条件；ROG 原 bare repo 是部分克隆。
本次先恢复原 v3 commit、全部树对象、97 个 Python 文件以及需要的 767 个原生源码路径。
当前本地基线仍是 v3 的部分浅克隆，完整历史和未物化的证据继续保留原远端。
没有创建替代历史，也没有把工作区清理解释为用户删除。

原冻结 checkpoint 231,929 字节已恢复，SHA256 精确等于
`53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99`。
四个核心源码身份、原 TRAIN/DEV 数值、checkpoint 以及 978 云端冻结任务保持原身份。

## 新合同的含义

`finite_test_failure` 表示在指定分布与输入域下，有限测试中至少一个输出失败。
`universal_semantic_claim` 是关于整个语义域的命题；有限测试反馈不能自动提供它的证书。
公开合同只接受事件、参数类型与范围、分布标识及版本，或明确的 `unknown`。
不接受输入实例、隐藏测试、标签、预期输出或 `owner_verified` 等字段。

私有绑定覆盖完整 checkpoint SHA、估计器 SHA、完整校准 mapping 的 canonical SHA、
TRAIN 数据集 SHA、校准数据集 SHA，以及原 TRAIN/DEV 域声明的摘要。
mapping 的 `data_sha256`、`source_groups` 和旧 `sha256` 字段均参与完整对象摘要；
旧 mapping 的自摘要和完整对象摘要具有不同含义。

原 53d 数据没有当时的域声明。`legacy_binding` 因而把原 TRAIN/DEV 域保持为 null，
其结果是 `UNBOUND`。不能通过检查旧值、重新读取生成器或填写当前声明来补造历史来源。

Ed25519 使用实际公钥与签名验证规范化 statement 的字节，同时核对预期完整身份。
签名只能证明当前给定公钥对这些字节的完整性承诺。
有效本地签名和相同域声明只得到 `CONSISTENT_UNANCHORED`；新生成的调用方密钥亦如此。
模块没有注册原生可信签名方、调用方提供的可信布尔开关或授信回调。
所有结果均保持 `qualified_risk_scope=false`、`qualified_risk=null`、
`native_authority=false`、`NO_ADOPTION`。

## 验证和下一接缝

19 项测试覆盖公开字段隔离、数值与长度边界、层级上限、事件区分、真实验签与错签名、
原模型和数据集身份错配、各 split 域错配、缺失原始域，以及自签名不能取得授信。
其中直接读取并恢复原 53d checkpoint 的 60 条 TRAIN 记录；没有执行候选程序、
模型 forward、训练或新的校准 fit，不增加科学独立样本。
测试源代码、实际测试输出和冻结源码摘要与本报告同目录记录。

下一步把该合同接入真实恢复服务。估计器描述符先绑定 mode、完整 checkpoint、
完整 memory snapshot、完整校准 mapping、递归相对路径源码清单、runtime 语义和固定选择规则。
随后才生成域绑定与最终 Policy artifact，从而避免估计器摘要引用最终 artifact 的自指。
PID、时间、请求、最终 artifact 和域评估不进入估计器描述符。
这一步关闭身份接线问题；独立原生授信与持续任务净收益仍需各自的证据。
