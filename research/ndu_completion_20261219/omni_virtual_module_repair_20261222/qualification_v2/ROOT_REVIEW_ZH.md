# 虚拟模块修复根审阅

已全文审阅115行差分、174行有限测试及协议，核对实际 imports.rejection 与原 stage 顺序。候选只给两个固定官方 ModuleType 实例建立真实 owner 映射；未知相对文件继续拒绝，原来源/native/device/预算门不改。

18项合成绑定测试仅验证两个提取方法的有限输入，真实文件检查用披露的fixture stub；不替代完整LoadedClosure、真实Torch、ABI或checkpoint验证。RUNNER固定候选/测试/三份官方字节与解释器，保留失败及首末身份；其publication参数仅格式验证，真实Git读回仍由外部根完成。

在全部源码远端读回与实际ref一致后执行单次30秒/256MiB有界测试；此刻仍为SOURCE ONLY，不预写通过。

根审阅在首次执行前把passed条件显式包含解释器首末相同；v1未执行并保留，v2仅此收口谓词及对应路径/冻结更新。
