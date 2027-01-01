# V61R1：§7 单处源码映射措辞更正

本修订仅将 §7 的一处“删除两列皆零的字母”改为“拒绝两列皆零的字母（调用方须省略）”。

依据为固定 failure_aware_finite_v1r1.py 的 Outcome.__post_init__：第 88–89 行在 p0 == p1 == 0 时直接抛出 DomainError("globally impossible outcome must be omitted")。构造器不会自动从字母表删除该项；调用方须在构造前省略。

完整 after 仅作这一处 UTF-8 字节替换。逆替换逐字等于 V61 原稿；标题、数学公式、假设、来源、原失败状态和其他段落均保持原字节。本文没有重跑旧文件核验、候选、参考、qualifier、supervisor、Owner 或 Provider。

## 保留身份

- V61 原稿：24,660 B，SHA256 7338258725882ebcf79ba454d6cc6f426fe75bf94eb1af549d900ff95a87451f。
- V61R1 完整 after：24,684 B，SHA256 75aae669ada0a24262e70aa2f32332dd84016d25bad83978766f7934acaceefe。
- 原 V61 ZIP：71,852 B，SHA256 0c3ef7f45750a8bb923d73cc1771e7825ab88f2f0a370b516eeb286e68741b4e，保留在 retained_archive/，原 Library ZIP 不覆盖。
- 原证明 Library ID：libfile_fde3_f-8548f0d2bf6c8191beb5414574760720_8da960a3c0b48191a74898256d846263。更新以 expected_current_version=0 执行 CAS，实际结果另附。

原唯一资格仍为外层 a83dc4 / exit 1，whole qualification passed=false；内部保存算术记录不升级为完整通过，原缺三个终态不补写。该修订是文案与源码语义一致性纠正，不是新证明验证或新科学实验。
