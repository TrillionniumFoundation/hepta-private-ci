# Windows ACL hosted 候选：未执行交付

## 固定底座与当前状态

- 底座：703718b8808df99c9e36f888d806ea12d1e6aa20 / tree 4e8f397e96b81357c87bfa9a314ec0df5c4bc759。
- 完整执行源冻结：800103b029f6c4f45c544bd1cad95c3dee66e124 / tree ca0bed9ef53eeaf83b1c3c7b0225014edb740c94。
- Git compare 确认 PR8950 前像 23cdc787b1e17e3c3566d6f343c2692159392406 是底座祖先，ahead=186、behind=0。
- 本提交仅保全静态核验与说明；不移动 ref、不触发 CI，不改变冻结输入。
- Windows、原 Rust 用例、新 CI 的执行计数均为 0。

## 独立小阶段

| 阶段 | commit | Git 实际变更行 |
| --- | --- | ---: |
| 原拒绝诊断与既有只读发现 | 81e6b8a6432b21ea84bee0c37154b78e2d634863 | 252 |
| 已审两脚本原字节 | 9c6534fce56ebf4b1d72be8b4075eaf404dc554b | 460 |
| 窄 map / 一次入口 / 日志判定 | 53fea290da9db47ec964346cd3001fcdf76e38ae | 214 |
| 协议 / 33 项冻结 / 有界读取 | 800103b029f6c4f45c544bd1cad95c3dee66e124 | 382 |

每阶段均小于 500 行；未声称任一中间阶段独立可执行或已通过。

## 关键文件

- .github/workflows/windows-sqlite-acl-diagnostic.yml：84 行；只接受指定 PR8950 的 synchronize/before/attempt1。
- scripts/read_windows_sqlite_test_evidence.py：126 行；只读原日志并区分命令尝试、用例启动、用例完成与一次孤立通过。
- scripts/windows_acl_inheritance_probe.py 与 scripts/run_windows_sqlite_acl_diagnostic.ps1 沿用已审字节。
- HOSTED_PROTOCOL_ZH.md：本次单次托管边界；PROTOCOL_ZH.md 保留原独立诊断冻结语境。
- SOURCE_LOCK.json：33 项，覆盖 workflow 和全部本地 setup 直接入口。

## 已实际完成的静态核验

- SHA256/字节数：33/33。
- 新日志判定器 Python AST 解析；未 import 或调用该候选。
- YAML BaseLoader 解析及精确触发/真实 PR head/固定 action pin/换行设置核对。
- 两个实际 mapped blob：security f09a888c…；hia-native/build.rs 63ac0a85…。
- 原 map 仅三个值变化；84 路径、sourceBase、exact_blob 不变。
- 部分本地审阅副本没有 .git，未伪装成实际 checkout。
- 当前主机没有 pwsh；没有 PowerShell 解析、Windows API、Rust 编译/格式化或目标测试运行。

SOURCE_LOCK SHA256：32231a28e5e58cbc2e013bb3c96c8535a3458e001766a223edd56ef01af63d55。
HOSTED_STATIC_PRECHECK.json SHA256：f140c55d459bf8562d6d034c5f90188861dc8ac103fb79f4187c0a1132f668df。

最终执行必须由根代理审阅后正常 CAS 触发一次。
若工作流未调度、准备失败、编译失败或日志不能证明恰好一个原测试，应按实际边界保留原件。
历史 DACL 根因仍是待验证推断；孤立测试通过也不能据此宣称历史并发 blocker 已闭合。
