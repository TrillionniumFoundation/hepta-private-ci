# NDU83 normal PUBLIC_ML90 v2：Root 交接

状态：SOURCE_ONLY；没有 H process、CLI、病例、模型、SDK、VM/native 派发。原 r1 tree a902516b2e2c4d15c801234c06213b9a01dac4cc 未执行，原字历史保留。

## 最终源身份

- 新外层 execution_id：wsp-bd719729-ndu83-public90-tomas-v2
- 新 ROG 根：/home/qian-qi/HeptaRuntimeTasks/wsp-ndu83-public90-bd719729-v2
- CONTROL_SOURCE_FREEZE：10441 B / f2fca3fd168dd5117464950a90c079447c301eb8d147a564c2dbd57b6677a72d；57绑定，原字来源总677361 B。
- 原24科学来源与原独审共25件完全未改；原内部ID、83病例和所有数学/资源计数未改。
- 三新源及完整逐行差：见 source/、CONTROL_SOURCE_DIFF.patch、MECHANICAL_CONTROL_EQUIVALENCE.json。当前实际256KiB门在原 base 与原 adapter 两处均存在。
- false许可模板的纯字节渲染154124 B；真正Root许可加入后仍须由metadata重新核最终完整源≤262144 B。模板不是可执行许可。

## 补齐真实许可，保持源包原字

requests/MATERIALIZE_REQUEST.template.json 含完整17KB stager原字、58个文件的精确base64及全部H参数。其stdin为929046 B，原false模板SHA dd88af5f10c2e1f1ba1e7f17adcb1e02bc4b432d0b73d3aeaf598bf5bd8d3bc8。

Root获得本v2正式独审后，只替换stdin顶层的source_review、scientific_admission、transport_admission三个base64值；58文件列表、每文件SHA、source_freeze_sha256、原stager args均不改。保留包内false模板原件。最终stdin必须≤1MiB，记录完整请求digest后唯一派发。

1. source_review必须是本v2的hepta.ndu83-public90.source-review.v1，review_pass=true，绑定本control freeze、cloud template SHA8a59e7f685e8a73a921e5bbeb1de4f14a46c2c43883f3a384e291985632248ef、chain SHA62dcd491764f42b31f955ccff46af5b1a388993ac3b9ddeeda2ef6d691617f4f。原r1 findings不能替代。
2. scientific_admission继续绑定原inner ID wsp-bd719729-ndu-moment-control-finite-v2、原freeze37728332b663af6f854fbbc62ff80c67af92128f77c75208e9b67404f15a2614、原review0e1126134e98db84388109c99f13080b7a89d642d74cbef4b8e1077f9e0668a4和83病例SHA；仅Root可设科学true，生产false、COLAB_PUBLIC_ML/90不改。
3. transport_admission绑定新外层ID、tomas、本control freeze、本正式review和实际scientific_admission原字SHA；normal_execution_admitted仅Root设置。自动重试false。

metadata35秒H请求/内部25秒只做原字、AST/compile-only、render、route前后散列、create-only/fsync；不执行正常CLI或数学。真实metadata成功后从METADATA_RESULT填requests/NORMAL_CONFIG.template.json的实际descriptor与两个许可SHA，再替换NORMAL_CHAIN_REQUEST.template.json.stdin；固定chain原字、610秒H/1CPU/1GiB/nice15不改。

## 原正常路径与边界

保持tomas新key，不借已有专用key、不改sidecar/账号配置/授权、不自动转Kaggle。真实normal plan仍须完成账号、profile、源缓存、原ledger、ownership检查；源码存在不等于已分配资源。release只用真实receipts/effects合同，不能要求不存在outcome.resource_released字段。

实际PUBLIC_ML fresh-process代码原字随包，cloud entry先核主线程与/proc唯一线程再设signal/RLIMIT。完整normal CLI日志可能含capability，应私有保存；发布仅明确投影。完整actual_once目录、stdout/stderr和外部终态按原31MiB+1MiB联合32MiB合同保全。异常或UNKNOWN不重放，也不手动释放他人runtime。

Kaggle只做正常新任务代码路径静读；认证/配额/实际ready未查，不提供自动回退或新派发。详情NORMAL_KAGGLE_SCOPE_REVIEW.json。

全部Git仅不可变blob/tree，没有更新refs。新源仍需Pocket增量独审及Root实际metadata/normal plan，完成后才可唯一科学调用。
