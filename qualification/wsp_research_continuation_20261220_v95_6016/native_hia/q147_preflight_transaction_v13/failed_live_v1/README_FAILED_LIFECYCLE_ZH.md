# V13 原生命周期失败：合成准入输入调用了生产中心检查

原唯一 lifecycle 权威 failed / exit 2，wall 2.2614803072065115 秒，parent CPU 1.3554337170000001 秒；所有子进程已观察 user 0.434616 秒、system 0.071826 秒。参数核的正常代码准入已完成两次 VM 和两次 native。第二个范数核的合成准入输入尚在 host 构造阶段，就被 original E6 center bytes differ 拒绝。

错误在保留源码 admit_preflight_code_v13.py：全零 synthetic admission 使用了 pack_original_center_image。该函数明确要求原 E6 的 147 字中心 SHA；零值样本不应取得这种生产中心身份。现有 pack_fixture_image 才是纯合成字节包装入口。后继修订必须只修正这一调用，不改生产 NativeQ147Preflight 的原中心门。

完整原 trace 124,728 字节已全部取回并核完整 SHA，32 行组成 16 对 intent/response，最后一对是 hia_adopt。三个 batch 事件依次为参数代码准入 intent、完成、范数代码准入 intent。参数与预检原生 intents 都为空，owner endpoint 尚未建立，fresh Actor/PMF 均为零。因此本次没有实际质量判断，也没有参数 inverse；不能把它算成质量拒绝后的回滚成功。

正常 admission 的已观察 native child wall 为 124,668,948 ns。原完整 cost ledger 明确仅覆盖已观察请求前缀，full_search_cost_complete=false，不能据此宣称全历史费用或净优化收益。已经获得的代码 lease 原件保留，本失败不声称完成正常 lease release，也未以新请求重放原 lifecycle。

RESULT、batch events 和 cost ledger 原字发布；trace 包含私有参数输入，公开仅给完整身份、计数和范围。host 12 项资格仍然有效，但当时未覆盖此实际 admission helper 接合；新增单接口资格与后继新 namespace 将独立报告，不覆盖本失败。
