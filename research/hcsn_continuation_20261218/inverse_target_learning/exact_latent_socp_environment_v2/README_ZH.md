# ENVIRONMENT_V2：补齐依赖，保持数学资格原样

V1 的唯一正式尝试在导入 cffi 时停止，0 solver calls、0 已执行案例、12 个案例全部未执行。原失败的完整归档和 47 项只读文件审查已保留。本目录只定义环境补齐，不改变数学结果或选择参数。

## 冻结边界

- 数学源仍为提交 `032e6bc920dbe1d3811bfc7d98e325ec35ebd568`，manifest 仍为 `28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c`。
- 原 14 个数学/协议/说明文件和导入依赖原样保留；12 个案例、预算、γ_floor、回溯网格、容差及后端均不变。
- 新增独立 supplemental vendor，原 runner 仍在自己的 qualification_v2/vendor 中解包其原 Clarabel wheel。
- 没有模型训练、heldout、调参、换 solver 或旧 V3 重跑。V1 没有数学案例结果可用于结果驱动修改。
- 本目录冻结准备时只下载并读取了两个补充 wheel 的 metadata；没有解包安装、导入其模块或执行新资格。原生导入和资格必须在本目录发布后另行记录。

## 两个精确官方 wheel

| 包 | Wheel | SHA256 |
|---|---|---|
| cffi 2.0.0 | cffi-2.0.0-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.whl | afb8db5439b81cf9c9d0c80404b60c3cc9c3add93e114dcae767f1477cb53775 |
| pycparser 2.23 | pycparser-2.23-py3-none-any.whl | e5c6e8d3fbad53479cab09ac03729e0a9faf2bee3db8208a550daf5af81a5934 |

准确、机器读取的 SHA256 以 ENVIRONMENT_V2.json 为准。完整原始 METADATA 和 WHEEL 文本各自保存为独立文件，其哈希也固定于该 JSON。

cffi 是普通 cp314 ABI 的 Linux glibc x86_64 wheel；没有误用 cp314t。实际主机 Python=3.14.4、SOABI=cpython-314-x86_64-linux-gnu、Py_GIL_DISABLED=0。cffi 原始 METADATA 的依赖为 `pycparser; implementation_name != "PyPy"`；当前 CPython 满足该条件。pycparser 2.23 的 METADATA 没有额外 Requires-Dist。它们分别要求 Python >=3.9 和 >=3.8，均与已观测主机匹配。

官方来源：

- https://pypi.org/project/cffi/2.0.0/
- https://pypi.org/project/pycparser/2.23/

MATERIALS_V2.json 保存完整 URL、下载实际哈希、文件列表、原始 metadata 与 6.556497796 s 的收集成本。收集任务 `1a28cfff893-774e-7947` 只读包内容，没有导入第三方包或调用 solver。

## 独立 wrapper

run_with_environment_v2.py 按固定次序：

1. 校验环境 manifest、自身文件、原数学 manifest、原协议和原 Clarabel wheel。
2. 校验主机 Python/ABI；在全新 output_root/vendor 中安全解包两个精确 wheel，核对完整 METADATA/WHEEL。没有 pip、依赖解析器、联网或系统写入。
3. 验证 pycparser/cffi/_cffi_backend 的真实导入版本、来源及文件哈希。因正常传递导入已加载的模块仍必须满足同一 vendor 身份。
4. 给子进程设置唯一 supplemental PYTHONPATH，调用原 runner 的原入口和原参数，仅使用新的 qualification_v2 输出目录。
5. 保存子进程原始 stdout/stderr 与退出码，再校验环境源、数学源和 supplemental vendor 前后未变。

wrapper 的原生导入预检不会调用数值求解器。资源仍为 600 s / 1 CPU / 1 GiB；wrapper 的准备时间计入同一个 600 s wall 预算，子进程只得到剩余时间。原 runner 的任何失败继续原样保存，不换后端，不扩容，不自动重试。

## 发布后的入口

以下是接口说明，当前没有执行：

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 /usr/bin/python3 -B run_with_environment_v2.py \
  --environment-commit PUBLISHED_ENVIRONMENT_COMMIT \
  --environment-manifest-sha256 PUBLISHED_ENVIRONMENT_MANIFEST_SHA256 \
  --source-root /tmp/hepta-exact-latent-socp-20261219-b963-032e6bc9/src \
  --wheel-directory /tmp/hepta-exact-latent-socp-20261219-b963-env2-materials \
  --clarabel-wheel /tmp/hepta-exact-latent-socp-20261219-b963-032e6bc9/clarabel-0.11.1-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl \
  --output-root /tmp/hepta-exact-latent-socp-20261219-b963-environment-v2
```

output_root 必须不存在；原资格失败目录不会被覆盖。最终资格结论以新的原始输出及独立保存数组审查为准，不能因为补齐依赖就预先宣布 12/12 通过。
