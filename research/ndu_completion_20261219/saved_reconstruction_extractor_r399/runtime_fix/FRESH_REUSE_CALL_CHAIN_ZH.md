# V3：首调 fresh 与同对象 reuse 的完整调用链

V2仅prepare/bind完成：rog job 1a2d3a06541-5600-2c93，H0、完整持久化双EOF，20输入原字复制回读。V2 extraction从未派发。Root在执行前发现pipeline会第二次调用torch_runtime；V2新加入的fresh-only条件会误拒绝，故该版本停止在绑定后且保留所有原件。完整包c790568d63c40708a77dafca57b6f82734e5bab5（216075/ae00b2ae03555297d2e70098414bc58f36d9334fc05ca83e9aefee7ee142b7a6）。

V3相对V2只有两个逻辑hunk：codec将fresh-only拒绝换成existing_runtime两布尔值的实际记录；pipeline为第二次验证传入caller-owned runtime_recheck。worker在任何7模块编译前已有torch/numpy不得在sys.modules的原门，完全保留。因此正常链是：worker首调记录false/false，完成五源码before/after、已加载模块路径及两个默认对象身份核验；随后pipeline第二次记录true/true，完整再做同样核验，并保留其全部成功/失败前缀。

没有清空sys.modules或safe-global集合；复用不省略任何默认身份或文件读取检查。import缓存返回同一已加载模块；每次调用的规范路径与精确导出对象匹配仍是准入条件。这里只允许固定独占进程的受信无写调用图，不声称能够抵御任意同进程反射篡改或重新证明整个第三方传递闭包。

原GLOBAL/OPS、inspect_archive、load_words、binary64精确提取、optimizer V3、validation选择并持久化后test固定评价等全部原字不变。pipeline仅增加第二次runtime检查journal；torch_import_entered/returned仍是旧入口字段，不表示cached import重新执行了库初始化。当前第三版的完整两次运行时链将由新唯一实际提取观察；本源码静态对接不冒充已执行。

两个默认对象的本安装来源和实际身份已经由只读诊断07ccd3bb3ed55e2817a840d585ef8567ac2cc93c证实。V2的_default_globals六个stdlib小检查仍单独保留；该helper在V3逐字不变，未重跑该菜单，也不称V3完整Torch路径已经资格通过。

新source/input/execution独占根分别为/home/qian-qi/ndu-saved-output-source-282018-r399-v3、/home/qian-qi/ndu-saved-output-inputs-282018-r399-v3、/home/qian-qi/ndu-saved-output-extract-282018-r399-rog-v3。新prepare key=ndu-saved-output-bind-282018-r399-rog-v3，新extract key=ndu-saved-output-extract-282018-r399-rog-v3。旧两个prepare及V1失败均不重派，不覆盖。

20原输入名称/path/pin和原训练receipt保持不变。新manifest只关联本版源码及独立执行身份。原CPU900/960、AS4GiB、单CPU nice15、worker1200秒、parent1215+10秒、H1260秒/2GiB、FSIZE64MiB、RESULT64MiB、256MiB free floor保持。成功两次runtime journal仅增加固定5×2 metadata；失败时首次runtime已成功后，第二次最坏原始源码prefix上界仍24MiB/hex48MiB。完整结果超帽仍保实际文件前缀而失败，不删字段争取PASS。

本地环境offline导致新增本地写入失败，因此以本不可变完整Git对象为本版权威原字；没有把缺失本地收据补造为成功。实际调用仍沿正常H process_start及原receipt链，先freeze再唯一执行。
