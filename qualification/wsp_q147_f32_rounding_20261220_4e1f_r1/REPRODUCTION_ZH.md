# 输入恢复与执行顺序

本目录属于新的单次表征消融。执行前须校验新SOURCE_FREEZE、PROTOCOL、137项原INPUT_MANIFEST、6项ROUNDING_INPUTS与原runtime身份，然后将准备包保存Library并核实回执。新driver强制要求该回执后才写RUN_STARTED和转换模型。

输入来自三个此前保全包：

| 原包 | 字节 | SHA256 | 需要的内容 |
| --- | ---: | --- | --- |
| R3 Private Evidence | 23396976 | 36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f | 原33世界、原Actor/law、基线、已编译比较与trust输入 |
| 四事件 Private Evidence | 21245248 | 577971aaaf086283d252248b262ce5e4a70961241637373f159ba44523b4bec1 | events/01_reference_advantage 中4项及 events/02_target_screen 中5项 |
| 成功独立验证 Private Result | 7270540 | 2a8f821d18ba3a3955e61590e2195c5286a78257c7cda273dc0e9d27b1c2b820 | 原成功F64点、原RESULT、源码、runtime快照及其绑定 |

准备包包含新的转换器/driver、原辅助源码、6项额外输入、四事件恢复的9项小输入，以及5份原runtime快照。R3的128项只读输入由已保存R3包恢复并按原manifest核对，不重复打入小准备包。原来源的恢复映射和实际路径存在私有INPUT_RECOVERY及EXECUTION_REQUEST中；原绝对路径不是任意解压后可以直接执行的保证。

调用参数为新事件的protocol/source-freeze哈希、保存准备包的真实回执与archive，以及137项来源的r3-root/diagnostic-root/screen-root。原始数据、模型、逐字转换表与未授权旧辅助源码不发布Git；公开交付使用显式白名单。

没有执行新的SLSQP、HiGHS、Dykstra、网络反传或训练。为保持原数值合同，预检仍导入并核对原SciPy/BLAS和5个历史solver实现文件；导入身份核对不等于调用优化器。
