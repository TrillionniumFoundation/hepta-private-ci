# 复算和调用

需要 Linux x86-64、同版 HIA 编译模块、Python 3.12、NumPy 2.3.5 与固定源文件。工程目录下已有 tools/hcsn 和 research 时，将工程根加入 PYTHONPATH。运行完整复算用到 [旧意图模型](../hcsn_intent77_20261228/README.md)、[首个传感器子体](../hcsn_motion_20261228/RESULT_ZH.md) 与 [第二个子体](../hcsn_motion2_20261228/RESULT_ZH.md) 的公开指纹与代码。它们的 Python 模块使用原仓库名称导入。三档发行物需要独立的原始模型目录、各档包含 body.json 与 factors.npy 的 drive 目录、BANKING77 的 patch 目录。驱动和时钟的父体摘要及子块摘要均会核对。

命令在本目录执行。REPO 指向原工程根，HIA 指向可导入 hepta 的编译模块目录。MODELS、DRIVES 指向上述三档的共同上级目录，BANK 内含 banking_data 和 patch。OLD 下有 test 目录，NEW 下有 train 目录，后两者可以相同。这里读取公开数据只为验证原任务数值，不按标签改变任何路由。原始数据不在交付中。

```bash
export PYTHONPATH="$REPO:$HIA"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
set -o pipefail
python -B -m unittest -v test_route
python -B image.py "$MODELS" "$DRIVES" "$BANK/patch" | cmp - images.jsonl
python -B independence.py "$MODELS" "$DRIVES" "$BANK/patch" | cmp - independence.jsonl
python -B check.py "$MODELS" "$DRIVES" "$BANK" "$OLD" "$NEW" | cmp - replay.jsonl
python -B admission.py "$BANK" "$OLD" "$NEW" | cmp - admission.json
python -B serve_test.py "$MODELS" "$DRIVES" "$BANK/patch" | cmp - checks.jsonl
python -B serve_test.py "$MODELS" "$DRIVES" "$BANK/patch" --latency
python -B fixture.py "$MODELS" "$DRIVES" "$BANK/patch"
rustc --edition=2021 --test wire.rs -o wire_test
./wire_test
```

第一条测试只需要仓库模块与本目录记录，无需模型和语料。Rust 测试单独可用。fixture.py 重发合成输入的已嵌入 Rust 样本。计时每次都会变化，浮点字节核对也受平台和 BLAS 版本影响。原复算三档混排峰值 313,436 KiB。默认的 image.py 分档写临时目录，按形状、长度和摘要检查后释放。要保留一份首层二进制镜像，给出全新目录。

```bash
python -B image.py "$MODELS" "$DRIVES" "$BANK/patch" --size 0.1B --output /path/to/new-route-image
```

镜像只包含两个融合矩阵、两个偏置、记忆读出和分类输出行索引。它的身份是固定次序下各数值数组的摘要组合，不能代替对运行代码、请求来源、调用权限或署名的验证。以下例子从已核查父体重新构建运行时。

```python
from pathlib import Path
from runtime import Route

r = Route("0.1B", Path(models), Path(drives), Path(bank) / "patch")
reply = r.submit(r.envelope(memory=0, motion1=window, motion2=window, intent=query))
```

window 为形状 (128, 6) 的 float32 或 float64 数组，前三轴为总加速度，单位 g，后三轴为角速度，单位弧度每秒。固定采样率 50 Hz。query 为一条字符串。四个输入角色均可省略，至少提供一个。分类结果编号从 1 开始，旧记忆地址从 0 到 732。返回值只能作为候选供检查。此入口是本地同步计算，不含客户端鉴权、持久化、调度、外部执行或跨请求学习。旧模型对常量地址和数值边界的语义约束仍然适用。
