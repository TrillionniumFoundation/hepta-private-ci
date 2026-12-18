# HIA formal jsonschema 安装顺序窄审

结论：本次两个精确文本改动无静态阻断；未执行、未安装或触发任何工作流。它修复已观测的依赖顺序问题，不声称后续完整 HIA 工程门已经通过。

原仓 TrillionniumFoundation/Hepta，固定 a4a87186313f4fbc180702b8977ea5827d979536 的 .github/workflows/hia-formal.yml 原 blob 40837cb3fd8837285e4ea28b41ffd6511166e4a0 已正常从该仓取得并全文读取；11619 B／212 行，SHA256 420e9ac3f87262ed0fe0850215c29f62eee052bb8feb02ff58de875f874093e4。
候选仅保存于研究仓 blob 00faf4a057ee895949a7517a27c8d70bec8aa306，11587 B／211 行，SHA256 2921143ce510b8daadfe1ceeb7f7eaaa0edfdb045b11c065666ce3ff31708ed2。
精确差分 8fe787e8221b3dbd4dac391043bbe7a0bbda2b91 两块正／逆重放全字相同，原版本与候选字节数／SHA256 均独算吻合。

实际 formal log 266f4aaf856c890e4cbafaa4837a7d0ebdac88b5 的原字已取得；本窄审读取相关错误上下文：test_actual_smt_result_fits_the_issued_verify_output_schema 在导入 Draft202012Validator 时 ModuleNotFoundError: No module named 'jsonschema'。不据本窄审外推该完整 run 的其他测试结果。
原 workflow 早先执行包含该测试的 scalar-call equivalence 门，直到其后的 ARM64 Agent proof 步才安装 jsonschema==4.26.0。候选将同一已声明版本合并到前置 z3-solver 安装命令，并删除后续重复安装；导入所需模块因而在前置依赖步骤被请求安装，安装非零仍由原 set -eu 拒绝继续。
所有后续测试命令、阈值、原 15 分钟 job、checkout、Python 3.14、证据上传目录及 always 条件均原字未动；未跳过或重排测试。
未核新的网络安装结果、wheel 完整闭包或真实运行后果；仅说明依赖前置因果正确，不能保证完整门成功或原始程序的数学／安全性质。

本审只做 Git 只读、原文与错误上下文审阅、哈希和纯文本差分，并用 create_blob 保全意见。0 候选 AST/import/编译/测试/SMT/VM/native/H/ref。
