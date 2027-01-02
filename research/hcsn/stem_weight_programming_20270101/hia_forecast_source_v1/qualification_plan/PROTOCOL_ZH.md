# Forecast 来源联合资格协议（未执行）

编写基线：2eadb0889d28bdbdb4121770419dedff8b3efcd4。D22 源码组合：96111db3c71bcf8aa056797ef79927b72a317c4c。实际执行聚合：47054355a2590f50ec247c13a787afa886d7c58c；包装提交须保持全部冻结输入。当前只有源码构造、AST、字面逆向和字节读回，source/native/Rust/模型执行均为 0。

## 首轮选择器

| selector | 方法数 |
|---|---:|
| test_gaussian_cfg_source_revision | 7 |
| test_gaussian_cfg_route | 3 |
| test_gaussian_forecast_registration | 4 |
| test_python_consumer_source_revision | 2 |
| test_gaussian_pairwise_registration | 20 |
| test_neuron_phase_belief_registration | 30 |
| test_memory_projection_digest_source | 5 |
| test_memory_projection_digest_composition | 8 |
| test_validation_matrix.MatrixTests.test_current_complete_matrix_covers_core_both_modes_and_sdk_default | 1 |
| test_validation_matrix.MatrixTests.test_current_manifest_modes_cover_the_same_union_and_archive_is_explicit | 1 |

来源组严格 81 方法。独立 reader 文件 test_gaussian_native_reader_contracts.py 严格 5 方法，另一个子进程一次执行，不加入81组再重复。Linux/Python3.12/Git，PYTHONDONTWRITEBYTECODE=1、无优化，PYTHONPATH 指向完整 checkout 的 hia、hia/tests。SOURCE_PLAN.json 固定 argv。

两个退出码均须0，实际计数分别81和5，skip/failure/error/expected-failure/unexpected-success均0；不能凭OK、空选择或0tests通过。无重试。Matrix仅构造临时Git/JSON/XML；ELF为解析器夹具，不装载native代码，不运行HIA/Rust编译或旧科学面板。

## 来源与历史边界

实际库存仍193。forecast存在时，registration_view 核两份完整原始文件和规范JSON值后返回精确历史192视图。三处forecast均不存在时，它保留历史视图幂等性，即便root仍193；该返回不是当前库存准入。后续核原27源、完整frame合同与191两文档。当前native_inputs/validate.manifest/矩阵独立重读actual库存。未登记path在逆像器原样返回，上层完整闭包负责拒绝未知来源。

22条当前完整身份→唯一literal逆操作→完整历史身份；原12条前像及操作尾部保留。Python仍54路径（4项forecast更新+1项reader），Memory仍62输入+2校验器回执=64；回执记录实际字节，不用历史SHA覆盖。旧qualification字段全保持，任何旧43/49源或native结果不转授。ba462 policy两hash不在22/54/62/27闭包，但采集实际8e546580依赖。

## 托管与失败保全

architecture持有唯一联合wrapper；PR8951 synchronize、before703718b8808df99c9e36f888d806ea12d1e6aa20、run_attempt1。此资料不触发或移动ref，root审后CAS。完整真实Git checkout、全部tracked源和工具身份执行前后采集；输出create-only且在checkout外。两组各保留argv、stdout/stderr、退出码、实际计数、时间和源差异；失败不覆盖。输入锁列显式来源及保守eager-import闭包，完整checkout仍是实际源码边界。

即使81+5通过，也只证明来源/规划/解析器合同，不能称193真实产物、owner、任务收益、通用foundation model或RSI全闭合。
