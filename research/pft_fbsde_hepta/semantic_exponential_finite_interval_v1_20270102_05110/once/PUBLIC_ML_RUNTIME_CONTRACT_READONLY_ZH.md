# public-ml-600s-work1g-art32m-v1 实际安装合同只读记录

## 1. 范围与身份

本记录只读rog上安装入口和源码，辅以固定hepta-runtime公共源码。
没有执行help程序，没有调用evaluate/plan/execute，没有申请或启动runtime，
没有运行新科学代码，没有更新Git refs。
公共仓库固定于0625f5ce50d15d9442e49bd4a8ef78227c1c9793；
其README明确可能存在目录外协议扩展，不能用公共默认runner代替实际命名profile。

安装根：

- router：/home/qian-qi/.hepta-kaggle-adoption-releases/v24-route-history4-282018-v1/
- 当前科学release：/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2/

| 文件 | SHA256 |
|---|---|
| /home/qian-qi/.local/bin/hepta-compute | fdc148535f04abdcc9af402f17fe0ba97f2221a18688ed13b7a30fbda14c82d4 |
| router bootstrap_fixed.py | ca3d290f2921f95e1c5a1e47ab2eb68fcf26d7c7fa354786ae1af77710a0856a |
| router runtime-files.json | a5601dec477468d185f56263c8dfa00789ceda192676d3517110a17a0f3e5fd2 |
| router hepta_compute_adoption.py | 577806530f4428a47b3fd2e6349cbfc2584a4951ec94e4228d194c260e15de2d |
| router hepta_compute_base.py | ba053395e4c481d50105f973ac07de2e69434d09ca89d5cf895217a16a22d229 |
| 两侧同字节resource_profiles.py | c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa |
| 当前科学hepta_colab.py | 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756 |
| 当前科学remote_runner.py | 2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3 |
| /home/qian-qi/.local/bin/hepta-colab-account | d0e4e36713dfd261a6d5fbfc7dec19c532afbb69967b1a656e535c5025d226aa |
| current_bind_dispatcher.py | 5fd33143320d42331a8a1a26ada26919f8ec89fa8c75b04e909163861c2b17f8 |
| release-map.json | 16a018d9d102060a60e89f18d3b68315778d1d86cca9d40d9bee7176b0cab9d9 |

release-map的current为current-contract-base-282018-v24-r2。
历史job仍按其原runner路由；当前指针不授权重启历史任务。
adapter/router大文件读前读后file_info的摘要、大小及version token相同。
仅相关函数块被阅读，不声称整份大文件全面审计。

## 2. 命名profile的准确限额

resource_profiles.py定义schema=hepta-colab-resource-v2：

| 项目 | 值与含义 |
|---|---|
| max_wall_seconds | 600；实际任务要求1至600秒 |
| max_artifact_bytes | 33,554,432；每件声明产物的终态大小 |
| max_output_bytes | 8,388,608；stdout与stderr分别检查 |
| max_work_file_bytes | 1,073,741,824；子进程RLIMIT_FSIZE单文件限制 |
| 源码 | 最多262,144 UTF-8字节 |
| 声明产物 | 最多32个，不重复；stdout/stderr保留名 |
| 产物相对路径 | 最多512 UTF-8字节；拒绝绝对路径、反斜线、NUL、空段、.、.. |

work1g不是内存限额，不是work目录总量，不是CPU/GPU资源保证。
公共分支没有私有CPU600 profile的AS/CPU/NOFILE配置。
输出是轮询及终态检查，不是每次write恰在8MiB截断；
最终输出超限，即使子进程退出码0仍失败。
普通public分支逐件检查artifact；owned-encoder分支的aggregate规则不属于本profile。

必须显式provider=colab，禁止private input manifest与private protocol flags。
不能拼接公共profile名称与另一私有协议。

## 3. 实际CLI形状

以下只展示源码确认的接口，没有执行：

```text
/home/qian-qi/.local/bin/hepta-compute plan
  --request-id FIXED_REQUEST_ID
  --provider colab
  --account SELECTED_ACCOUNT_ALIAS
  --accelerator cpu
  --timeout 600
  --colab-resource-profile public-ml-600s-work1g-art32m-v1
  --source /absolute/path/to/frozen_wrapper.py
  --artifact pft_finite_interval_v1_05110_artifacts.zip

/home/qian-qi/.local/bin/hepta-compute execute --request-id FIXED_REQUEST_ID
/home/qian-qi/.local/bin/hepta-compute inspect --request-id FIXED_REQUEST_ID
/home/qian-qi/.local/bin/hepta-compute collect --request-id FIXED_REQUEST_ID --max-bytes 67108864
```

当前adoption parser不接受公共旧README的全局--state-dir。
plan冻结源、账号、意图、限额与产物，保存source.py；
同request-id改变意图拒绝。unknown只按原身份观察，不能新请求重跑。
本次没有核验账号alias、云资格、余额、资源可得性。

## 4. 源码与云端路径

公共路径不单独上传private输入ZIP。
adapter把冻结code写入_HEPTA_PAYLOAD，再附固定remote_runner源，
通过官方ColabRuntime.execute_code发给固定endpoint/kernel/session。
SDK timeout为wall_seconds+90，不是额外科学时长保证。

runner独占领取remote_dir并写：

```text
<profile.remote_root>/<job_id>/request.json
<profile.remote_root>/<job_id>/code.py
<profile.remote_root>/<job_id>/status.json
<profile.remote_root>/<job_id>/stdout.bin
<profile.remote_root>/<job_id>/stderr.bin
<profile.remote_root>/<job_id>/artifacts.json
<profile.remote_root>/<job_id>/work/
```

remote_root默认/content/hepta_jobs；提交后以原回执remote_dir为准。
科学脚本由Python -u子进程运行，cwd为该job的work/，不继承notebook变量。
once的相对工作目录和ZIP因此位于work/内。

本次约42KiB源ZIP可base64嵌入一个源文件。
必须测最终wrapper UTF-8总大小，不仅测模板。
这里没有推定额外的公共输入上传API或安装步骤。

## 5. stdout、artifact、收集与回收

submit建立durable queued job；run才尝试派发。
payload绑定源SHA、runner SHA、profile和原endpoint/kernel/session。
重复云端claim只读取原request，不再运行子进程。

runner终态计算原stdout/stderr和声明产物的长度与SHA256，
写artifacts.json，并将manifest长度/摘要写入status.json。
adapter read支持stream/offset/limit，页limit最大65536，
返回data_base64、sha256、next_offset、verified、eof。
UTF-8 text只供显示，原字节以base64为准；终态manifest验证后才verified。

fetch只允许原声明产物或stdout/stderr。
它通过认证Jupyter Contents download取回真实字节，核对路径、大小和摘要。
已验证缓存可供runtime释放后读取，不能重构从未取回的文件。

router collect先确认终态身份，逐页验stdout/stderr，
写outputs/logs/{stdout,stderr}.log；下载产物写outputs/artifacts/；
保存outputs元数据和路由回执，再按原key释放本任务拥有的runtime。
默认state为~/.local/state/hepta-compute，
任务目录为state/jobs/SHA256(request_id UTF-8)，源为source.py。
真实路径以实际回执为准。

## 6. 失败产物关键边界

已读collect明确允许：compute_succeeded=false且manifest缺少声明产物时，
把名称加入missing_expected_artifacts，随后仍可能release。

因此ZIP缺失时不可自动collect后清理唯一远端work。
应先inspect/read保全原job证据并确认现存work如何取回。
不能用换request-id、重新执行wrapper或伪造空ZIP补原科学轨迹。
这也是一次性包装器硬中断的恢复边界。

## 7. 固定公共来源与覆盖边界

- https://github.com/TrillionniumFoundation/hepta-runtime/blob/0625f5ce50d15d9442e49bd4a8ef78227c1c9793/tools/cloud-compute/colab/README.md
- https://github.com/TrillionniumFoundation/hepta-runtime/blob/0625f5ce50d15d9442e49bd4a8ef78227c1c9793/tools/cloud-compute/colab/remote_runner.py
- https://github.com/TrillionniumFoundation/hepta-runtime/blob/0625f5ce50d15d9442e49bd4a8ef78227c1c9793/tools/cloud-compute/router/README.md

命名profile的直接证据是第1节固定SHA的已装源码，不能伪称与公共默认文件同字节。
本记录固定本次观察对象，不证明未来部署不变，也不代表申请、提交或执行成功。
