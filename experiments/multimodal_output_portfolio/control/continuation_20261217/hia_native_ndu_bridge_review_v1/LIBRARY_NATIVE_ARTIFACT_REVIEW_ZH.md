# 已保存 HIA 原生工具包的身份核对

通过 Library 技能读取并物化已知的 `Hepta_HIA_4873208_Native_20261214.zip` 当前版本 2，完整包 2,127,871 B，SHA-256 `2ab924779408778a07ce301e1c2d6983467900f1fd00d2da65d519a44f96c096`。官方物化 helper 已应用并验证 Library 元数据，工具原件 `5621e9` 正常 exit 0。只读检查 `a4bcad`、`489e67`、`5e4757` 核对 ZIP 成员、README、嵌套归档及 ELF 头和完整字节身份；没有执行归档内任何脚本或程序。

归档包含 186 个成员，`portable113.tar.xz` 中有十个历史原生程序和相应 manifest。例：`hia-native-distribution` 为 703,337 B / SHA-256 `24d4a15066a14c19b819176b6bfea41e5fe320a164c0b3d14817bf85ba07b1a4`；`hia-seed-assembly` 为 2,253,647 B / `671a968198e651e79e87a17a1ca3cf2fddcfaaf37572666479b9057ff670968c`。另有独立 subprocess、cold build、projector 和 backend 工具。程序存在是已验证事实，归档文字所述历史资格结果保持其原有范围。

本次 NDU PR 的 toolchain 配置固定 Hepta revision `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` 和 bootstrap SHA-256 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`。上述十个程序的实际完整 SHA-256 都不同于这个 bootstrap 身份；归档 README 对 4873208 原生分支与 R2 工具链也明确区分。因此，该包可以作为历史原生实现的可取证材料，但不能直接代替当前 PR 的固定编译器，也不能计为当前 NDU 的原生构建或安装验收。

后续应取得匹配当前源码配置的编译输入和实际 compiler，或明确另立版本并完成兼容性验证；本次没有改变信任身份、共享服务或原 toolchain pin。
