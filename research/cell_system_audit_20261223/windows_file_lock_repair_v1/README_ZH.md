# Windows 文件锁测试修复：实际 Linux 验证与完整原件

产品提交：[0344d651807de6ec41f0d91bec474e8bea93b807](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0344d651807de6ec41f0d91bec474e8bea93b807)，父 ae3eabdeea4cd5cb2df8d5667d0cbff3ff7c4862。仅四个测试文件变化。此文件记录既有操作，不发起新测试。

## 原问题与修复

旧 blocking-ci 51470288349 的实际 merge 为 2c859b801c7dd70e68b675c2a9ed811db267c2bd；Windows 两个 shard 分别报告 worker 五项和 neuron 一项 Os33。生产文件锁未改，数值断言、恢复断言和原错误材料均保留。

修复使测试在锁定前取得原文件的 duplicated handle；快照与单次 fault injection 使用该原 handle 并保存、恢复共享 cursor。必须按路径读取的快照移到 owner 关闭之后，或使用已有 witness snapshot 接口。原文件锁在 owner 生命周期内持续存在。

四个路径及最终 Git blob 见 ROOT_FINAL_SOURCE_REVIEW_V1.json。旧 wiremock 的一次非最终失败没有纳入修复；V8 的 BuildBuddy 能力查询失败也另列。

## 实际验证

| 阶段 | 实际结果 | 身份与限制 |
|---|---|---|
| 定向六项 | 6/6 通过 | 原 h 1a2a6b47d03-d253-18e45 外层 exit 1；just 原命令0，observer误找共享target下JUnit。原源码树实际JUnit未丢失；没有为找报告重跑六项 |
| 两crate完整 suite | 545/545，通过，0 skipped，0 retry | h 1a2a6c49d7a-d253-19049 权威0；原保守deadline延续；实际JUnit UUID 764cf293-b18c-4513-be95-72078c790822 |
| scoped fix、fmt、diff | 三条原命令均0 | h 1a2a6c82370-d253-190c7 权威0；11,124个源码守卫只允许四候选路径变化 |
| 最终与tested源码 | 三文件逐字相同；另一文件只有两处方法链换行 | 最终patch及逐字差分保留；fix/fmt之后0新测试 |
| 实际 Windows CI | 未在本次 Linux suite 中运行 | 0344 的 three workflows 于2026-12-24 06:53 UTC仍queued；以其后原CI结果另验 |

完整 suite 的实际命令 wall 为158.058673123 s；定向原命令409.624710409 s；scoped fix216.099774555 s、fmt0.195514231 s。命令CPU/墙钟与外层h是嵌套观察，不能相加形成重复计费。

定向JUnit：1989 B，SHA256 7e14277e9ad73ac19180d9fca7560984ab85c75674206bd34cbbb45f9f9223f9。
完整JUnit：113662 B，SHA256 688f1d28681095623ffc88ac4c40f6b4a8e656bbbcf6f31c51b83e4e188142b1。
完整RESULT：142776 B，SHA256 a214621649cfd22dea1815a4782d8c0a60e93f449a6c1cfce0eed961ed9d387c。
最终四源manifest：1904 B，SHA256 5c3437d5410074134bd39ff2cb7952101e8a5245c05ba7dfbede0465dd8fff8b。
最终vs tested差分：1026 B，SHA256 7f18b96d61204dce3e3b2827c00b698b7c330ac7c8fb3318cde0e54652ae6196。

## 完整保留与重建

original_evidence 含六个按次序连续分块、成员清单、分块清单和原收集结果。按 evidence.part000 至 evidence.part005 顺序拼接，得到 EVIDENCE_V1.tar.gz：
2,860,293 B，SHA256 4a0ac810edade87f9c4a74472ee7d238966a65fb83dd37981649e2311c17c57c，403成员。

归档保留任务根所有当时普通文件、13个枚举原运行记录、两个完整Windows CI日志、原源码诊断、测试/格式化返回和源码守卫。原准备exit1以及原target observer exit1完整保留，没有把它们改成成功。MEMBER_MANIFEST_V1.json 为144517 B，SHA256 6a72bac970ebfec1cca16c74d8016df615f27a06866fe2f61cb0252eb1d0a1f4；每成员含实际bytes/SHA/Git blob。

收集本身h 1a2a6cf0e1e-d253-191b8权威0，0新测试/编译/native；其运行时12原件在终态后一次保存到独立 collector_runtime/COLLECTOR_RUNTIME_V1.tar.gz，共13成员（含manifest），12801 B，SHA256 5fff0e1a75bac91f9a6d86162edc2f431019eb3c5a1ee309ecdfbeea77ab42ae。该增量没有重包原403件归档。增量packing job 1a2a6d1e3a2-d253-1921e权威0。

根代理逐块通过版本固定读取与完整SHA校验，再核Git返回blob等于原清单；六块与成员清单完整上传。以上是文件锁测试修复及对应实测证据，不登记为原CJ04五次取消的full闭合、正式HAR收益或RSI。
