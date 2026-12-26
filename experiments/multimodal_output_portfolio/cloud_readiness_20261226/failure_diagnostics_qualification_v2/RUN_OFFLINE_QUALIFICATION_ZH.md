# 隔离的26项纯故障资格

本包保留 a4a912c03 原45文件；4个 overlay 原字不变。新的 qualified_driver 只补全返回保全边界，原26断言不变。当前尚未执行资格。

## 固定正常入口

```text
/usr/bin/python3.14 -I -S -B /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v2/source/executor/execute_offline_once.py --source /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v2/source --publication /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v2/ROOT_ACTUAL_PUBLICATION.json --output /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v2/first_offline_qualification_v2
```

normal h 固定key `ndu-cloud-readiness-offline26-29c21622-20261226-v2`，90秒/1CPU/256MiB/nice15；唯一child30秒、CPU20/25秒、AS192MiB、单文件1MiB。原候选所述30秒对应资格child；新增外层90秒用于隔离准入/复制/完整归档，不增任何case或外部调用。原件总输出1MiB，ZIP4MiB；源码单独2MiB/128文件。

正常成功固定26 CASES行及64 RAW_RETURNS记录。RAW记录中有26 intent、16 Colab原stdout/parsed返回、6 Kaggle原as_dict、6投影返回、8 Launcher原provider/error返回、2 Router.probe返回。每一返回先写入并fsync，再读取派生字段；记录失败同样使资格失败。失败时计数仅覆盖已保存的prefix，缺少记录不等于函数未执行。

注入完全在独立子进程的内存中；不导入完整SDK/provider模块、不使用已安装launcher、不碰production目录。child禁用site/user包，HOME为空，Python audit边界拒绝真实socket/process/ctypes活动并限制文件读写；该边界不是对恶意代码的OS沙盒声明。真实outer只创建一个已拥有child，不能把“0真实云调用”误写成0进程。

ROOT_ACTUAL_PUBLICATION.json须由根代理在实际Git发布和逐字回读后写入；本包没有伪造收据。字段schema为cloud-readiness-offline26.actual-publication.v2，含commit/tree/git_prefix/source_manifest_sha256/files。每个files项为relative_path、git_path、bytes、sha256、git_blob_sha1，覆盖SOURCE_MANIFEST自身及全部payload。Git前缀固定为experiments/multimodal_output_portfolio/cloud_readiness_20261226/failure_diagnostics_qualification_v2。离线程序只验证传入实际收据的字节绑定；不声称独立联网验证了Git状态。

先进行允许的create-only源码物化与AST/compile-only。26资格必须等根主审/发布后首次启动。旧六对failure原字保留。此包不安装overlay，也没有云可用性恢复声明；新release及每平台一次正常观察仍是后续独立授权阶段。
