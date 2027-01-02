# Clock4 R3 交付与最终绑定说明

本包为未派发的 source-only 修订。运行 capsule 位于 `frozen_r3/capsule/`，manifest 为 `db8bd3c43a1a6c2979f1ea5172c04240c071c238`，SHA256 `04b01cbb10ea7a6b2d22ddf51047c2e62f85d11c5a1dc40348a5b1dfeadc509e`。

完整 R2→R3 差分保留旧件。固定 setup-python3.12.16 在 UNBOUND admission 之后执行；解释器及共享库实际身份须本次取得。原完整 stdlib namespace、192MiB/4096、普通文件/O_NOFOLLOW 和失败 prefix 守卫全保留。entry 的严格谓词不变，作者输出状态改为其原要求的 root-reviewed-bound。

17 个控制 Python 中15个全文件相同；顶层函数107个逐字同、4个修改、1个新增、0个删除。四份 Rust 输入、七个测试、14个 worker 阶段、普通默认lib、Bazel门及所有资源保持。新 setup 步使工作流有17个必需步骤，总 workflow 仍240分钟。

## 最终绑定

root 核过本包、实际 fresh main 与整个待发 commit 的 changed-path 列表后，运行纯文件作者：

```sh
python3 -I -S -B author_publication_r3.py \
  --reviewed-root /absolute/path/frozen_r3 \
  --output /absolute/path/create_only_publication \
  --trigger-parent ACTUAL_FRESH_PARENT_COMMIT \
  --changed-paths /absolute/path/COMPLETE_CHANGED_PATHS.json \
  --operation-key hepta-linux-clock-r0-UNIQUE_ORIGINAL_KEY
```

占位符必须换成实际已核事实。reviewed root 内要求精确40载荷+manifest及 disabled workflow。作者只改 BINDING/PROTOCOL/manifest、启用条件和 manifest literal；38份非binding载荷不变。它不安装、不编译、不调用服务、不写 Git ref。生成字节仍由 root 复核后 CAS。

生产来源继续固定 R70 `4ef693bc37ca94730c9626cc913f6c5f910d0e20`。若实际生产父像改变，需要明确新修订；仅更新trigger parent不能替代源码审阅。

## 恢复与边界

DELIVERY_R3.json 给出精确 bytes/SHA256/Git blob。14份新源对象已远端全文读回，31份复用R2完整读回且逐字相同的对象。R3私密包保留全部新源、旧作者输入、源作者实际终态及静态结果；R2 Library 仍保存完整R70元数据/父像。

固定 action 源 `reference/SETUP_PYTHON_FIND_SOURCE.original.ts` 的 MIT 许可在 `SETUP_PYTHON_LICENSE.txt`。这些是来源记录，不是运行产物。

Clock shell 不使用失败后依赖关闭-errexit的 rc 赋值，不使用continue-on-error；原step outcome、完整custody和最终authority分别验收。旧ACT失败及R2未派发状态保留；新系统stdlib观察不补写旧run缺失原因。本包没有Rust/Cargo/Bazel/clock/service/CI新执行结果。
