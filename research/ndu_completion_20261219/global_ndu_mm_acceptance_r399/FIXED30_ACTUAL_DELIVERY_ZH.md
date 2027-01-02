# 固定 local30：一次实际与完整证据交付

## 实际结论

按已审 EXECUTION_REQUEST 原字只执行一次。外层原会话 57905 已终结：启动 chunk 42908e，终态 chunk 4eae7f，exit 0；child terminal known / exit 0。8 个测试方法的 30 次真实比较全部完成并通过原断言。它们包含 15 次正常返回（13 次 core 完整返回、2 次 unknown hold）与 15 次预期拒绝（14 次进入 core 前拒绝、1 次 core 拒绝）。两份最终报告的 first_error 为 null，secondary_errors 为空。

原 86 件文件完整保存，合计 1,322,925 B；每件包含原内容、SHA256、文件身份。完整 30 INPUT / 30 OUTCOME 在断言前逐件保存，typed wire 保留原 Fraction、bytes、binary64（含被拒 NaN）而不将输入替换成展示小数。保存结果读出合计 2,869 次受检算术操作；这是 journal 计数，不是机器全部运算或实际费用。

共同随机费用回归显示两个不同目标的差异：第 6 次 net_terminal 接纳下界为 5/96；第 7 次 quality_only 的下界为 -1/16。不能凭共同费用 digest 删除随机费用。新增第 27/28/29 次均有相同数值下界 63/1024，但 candidate policy version 或 execution declaration 改变后完整比较 freeze 均改变。

## 唯一执行与原件身份

- Run ID：ndu-r399-cell-mm-fixed30-local-282018-v2
- 精确请求：1,811 B / 67b78cd1fb967c1358538f516bc75bd0f5e768da2abe65961dac12ed7b1ca4f3
- CONFIG：4,262 B / ae515033c9563c4cc178d03b9f65b2059151eabf2adf48d3b94027ea896259c4
- 启动意图在实际调用前全 Git 回读：1781b4a684c74dcf54f9722e49767d7be1c71551，5,772 B / bb74d69ca2389c2593b57f800d493834a198c7efa4bd4498fc10377ba3f84cf2
- 已审 owner 包：a19bc494e942844c5fb6c304fcf7560be4e9d8ba，147,963 B / 162ad206a541d1aeae4d06021f956e7f4559023b7bf82f4b83467a11bcfd709a
- V2 freeze 修订：33f77304eea61297b9fd09b407f75c473ac5ef7d，113,494 B / bd5bfbff09b716d30409a3d3b2e1f4c1483757899bed39b6a77dc9ca74c6a190
- 完整 actual 包：4888fdca8d14719a4a0da9f80858841dee1db1f6，1,555,244 B / ddf47e4139a92b8620e92fa2fa3a3c5133846913fb8291989d07c8870bc7a7d1
- 无损 86-member tar.gz：103,811 B / 0422d8fa65cc19e2eed99767ac4d1644d41338199461e031fd8a3258b49acfc6
- 保存结果读出：18,948 B / 65dc2d4b5dd215e7f5c41e128251fdbc7035b8c715bc620775b50ea8b3892e52

完整 actual 已 Git 全字回读并逐 86 件 pin 校验。actual、readout、archive、source packet、metadata receipt 五件均已 Library 保存，原本地 bytes/pins 与返回 xattrs 已核。具体 Library 身份在本包原回执与验证结果。

## 已满足的物理前件

create-only 安装未修改旧目录。8 份运行源、CONFIG、请求和 freeze 全字回读；3 个新控制模块及 installer 共 4 次 AST，仅作语法解析。实际 Python 3.12.16 二进制为 13,363,368 B / ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796；这是一项明确的新本地 profile，不继承旧 ROG 3.12.3 环境。CPU 0 在当时允许的 0..8 内；启动前实际可用空间 3,176,476,672 B。原 CONFIG 的 CPU、AS、wall、文件总账及逐件 cap 全保持。

source/Python 的 before 与 after 原字分别相等。原 child stdout 为 426 B / 4ab02a906f77591e1c46a04dfffe0474d7e4c6631df8720bf7b49f9e10f8802a；child stderr 为 0 B。外层 exec 工具返回合并 output，本报告不伪造外层独立 stdout/stderr 或字节计数。

## 留证勘误与边界

原 V1 27 次菜单与错误 freeze 仍是历史 SOURCE_ONLY / UNRUN；本次不会把 V2 的结果回填到它。实际完整包的本地分页恢复有一次收集程序控制错误：第 1 页原 session 已恢复，第 2/3 页因初批返回对象未保留而只重读本地已静止的 packet 文件。这不是重放 H、模型、比较或任何原科学执行；完整 48 页 whole SHA 已一致。原中间勘误与最终闭合另存，未删除失败事实。

本次是声明有限 law 的确定性数值与绑定接口资格。所有 actual coverage、真实费用账本接纳、owner/currentness 授权、policy activation、parameter update、global optimality、实际输出混合及生产可部署性均未由此授予。没有 H / Rust / 模型 / provider 调用，没有普通 Git ref 更新，也没有增加 canonical source 覆盖信用。真实 LearningArtifact / ParameterBundle owner 的准入与当前性检查仍是独立必要前件。
