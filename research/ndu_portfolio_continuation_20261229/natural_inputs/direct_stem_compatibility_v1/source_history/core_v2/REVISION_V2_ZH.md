# V2 实际导入来源门

V1 完整目录和 peer 保留，不覆盖。唯一科学源变化是 native_renewal.py；program.py、consumer.py、source_profiles.py 和其他8依赖逐字不变。

V1 的文件 SHA 门不能证明 sys.path.insert 后使用了同一 source_root 的 Python 模块；已缓存父包的 __path__ 与 sys.modules 可能仍指向另一 bundle。这个问题仅静态发现，没有执行失败或被改写的历史结果。

V2 在 optional upstream comparison 的任何新 FFI 前完成：
1. 核选择 profile 的 config/model 完整文件 SHA。
2. 对已载入 tools、tools.hcsn、direct_stem 和 upstream 的 __path__ 与 __file__ 做严格单根匹配，拒绝其他根；不清除 sys.modules、不替换缓存对象。
3. 实际 import model 后，核 module.__file__、spec.origin、两个比较入口函数的 __module__/code filename。
4. 在同一解释器以 optimize=0 编译已钉 model.py 的代码对象而不执行它，逐属性和递归常量比较两个入口函数的实际 code；不把 inspect 读取当前文件当作旧 live code 的证明。
5. 回读源 SHA，再允许 NativeRenewal 构造；真正 compare 前重复来源门。

报告只列被核的 affine_coefficients 与 renewal_scan 两入口 code，不能扩大为任意动态 globals、恶意解释器内 mutation 或 authenticated runtime 证明。源与模块须在整个受控资格过程中不可变。相同数学或形状均不作为跨 profile 许可。

本次仍只 AST/源字节。新 smoke 六前向资格不调用 HIA，因此本修订的实际跨根缓存拒绝属于后继独立准入测试，不冒充已经执行。当前 V2 无模型、FFI、编译候选或数值实验；源码中 compile 仅是未来 admission 实现。
