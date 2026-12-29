# 复算与实验指南

[研究目录](README.md) · [开发与证据记录](RECORD.md) · [版本清单](data/sources.json)

v1.2 新增[《第九条 SSH 连接值多少？》](studies/ssh-sensitivity/review.md)的[数据索引](studies/ssh-sensitivity/DATA.md)和[独立复算方法](studies/ssh-sensitivity/README.md)。全仓检查会分别重算历史数据、两批本机计时及资源测量的随稿结果。无需重启原网关。

第十问的 19 份源码快照、函数差异与三组 DNS 复验见[专门的复现说明](history/README.md)。下方的总检查也会核对这组随稿记录，不会启动网络组件。

在本文集的仓库根目录执行。示例使用 CPython 3.12，请保留断言，不要启用 -O。实验无需访问任何实际服务器、热点或配对设备。下载依赖和公开仓库需要网络，拿到文件后可以离线验证。

## 1　先检查随稿结果

```sh
python scripts/verify.py
```

只用标准库，校验文件摘要、配对统计、旧样本年龄、整数成本、两轮 SSH 记录的完整性与统计量。它不重跑计时实验。摘要清单用于发现内容变化，不证明实验发生的时间或作者身份。

- [pairs.csv](data/pairs.csv) 和 [windows.csv](data/windows.csv) 与[原论文数据](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/data/README.md)逐字节对照。前者保留轮次、配对编号、两侧相对起止时间、curl 总耗时与返回码。后者记录各轮下载响应体区间。以微秒计时，返回码 28 记为超时。
- [精确复算](scripts/recompute.py)核对 64 对的起点偏差不超过 250 ms 且区间相交。令整对区间取两侧起点最小和终点最大。严格纳入要求整对被下载区间包含，替代规则只检查最早起点。两种规则用于描述同一批数据。
- 415 种非降残余序列和规模组合，用命中掩码及其分配重数交叉核对排序公式。另查 8,928 次轮转取号、4,092 个部件分段实例、2,400 组同钟预算、55,296 组延迟相容集比较。统计功效按条件检验的拒绝域求和。所有小模型的范围见源码。
- [模型演示](demo.html)下载后可直接离线打开。连接数部分只含等长残余，功效部分保持真实率假设不变，许可部分只演示指定的两状态例子。演示用浮点数，证明与边界以正文和精确脚本为准。

## 2　重复本地 SSH 机制实验

在干净环境中执行，示例输出另存，保留随稿原记录。

```sh
python -m pip install paramiko==4.0.0
python scripts/ssh_lab.py > my-run.json
python scripts/check_lab.py my-run.json
```

本次为 Windows x64、CPython 3.12.14、Paramiko 4.0.0。每次运行创建本地成对套接字与临时主机密钥，不连接外部主机、不保存密钥或应用内容。脚本特意依赖该版本的 Packetizer.write_all 调用位置。发送路径只暂停首次大通道写出，不改密文，不主动制造丢包。换实现或换版本时先重新核对写锁范围。

每次先丢弃一个预热区组，再随机排列 24 组四种条件。[首轮](results/ssh-run.json)和[同种子复测](results/ssh-repeat.json)分别启动，保持相同顺序。send_us 与 receive_us 都从小消息开始写计时，到发送返回和另一端读出为止。gate_us 从大通道进入暂停函数算到放行前。received_before_release 按同一进程的单调时间比较。调度会改变各次微秒值，不能要求重新测得同一文件摘要。

## 3　复演 macOS 与 Linux 的部分函数

```sh
git clone https://github.com/Xuxintttt/MiniGate-Solo.git ../solo-source
git -C ../solo-source checkout --detach 3fe7bc1ea6ae50217a8342c297b821d56f67bbd0
python scripts/policy_replay.py ../solo-source
```

需要含 4.7.3 和 4.7.4 的完整历史。[脚本](scripts/policy_replay.py)从本地 git show 读取三个固定文件，先核对换行规范化后的摘要，再调用纯规则生成函数，或提取服务端指定函数并替换时钟、文件、服务及网络调用。这里 stub 的 active、committed、verify_server 等由模拟状态提供。没有使用系统网络命令。服务启动条件文本、定时器调度、真实文件竞争、互斥锁和突然掉电不在本测试覆盖内。

[policy.json](results/policy.json)中的十个场景都从人工构造的暂存态开始。slow_publish 的时钟跳变、restart_unconfirmed 的易失状态消失、foreign_route 的路由变化均是输入。事件中的 stop 表示调用请求。替身成功时把活动状态置为假，真实系统可能失败。

另在 4.7.4 运行以下离线测试。

```sh
python ../solo-source/tests/test_auto_lease.py
python ../solo-source/tests/test_wifi_transition.py
python ../solo-source/tests/test_lease_recovery.py
python ../solo-source/tests/test_mac_policy.py
```

前三组各为 13、8、7 例通过。第四组 31 例中通过 28 例，当前 Windows 上跳过 3 个需要 POSIX 描述符或时钟的用例。总计 56 个通过、3 个跳过。它们不构成真实 PF 装载测试。

在该源码的 gateway 目录运行以下命令。这次使用 Go 1.27.5 windows/amd64 和仓库 vendor 目录。四个测试各重复三次，[运行记录](results/data-lanes.txt)保留原测试名称。测试用 mock 和 net.Pipe，不访问示例目的地址。

```sh
go test -mod=vendor -run "^TestData(Link|Transport)" -count=3 -timeout=60s -v .
```

## 4　复核 Windows 结果

```sh
git clone https://github.com/Xuxintttt/MiniGate-Solo-Windows.git ../win-source
git -C ../win-source checkout --detach 29bf4a277f4fdac42439b67dd6ab76d8946d5d93
python ../win-source/tests/replay.py
python ../win-source/tests/test_replay.py
```

[两轮回放结果](results/windows-replay.json)来自公开的主机日志和对端记录，11 个回放自测通过。本次未使用私有抓包，也没有启动驱动或重做虚拟机网络测试。

可选的 C 测试只编译用户态程序。本次用 Zig 0.14.1 的 C 编译器，在 Windows 运行后输出 PREDICATE_OK_4194304。其他 C 编译器请按本机语法指定输出文件。

```sh
zig cc -O2 ../win-source/tests/grant_test.c -o grant.exe
./grant.exe
```

## 5　还原图和 PDF

[排版程序](scripts/typeset.py)在原许可论文排版工具的基础上调整。需要 Noto Serif SC 可变 TrueType 字体，默认查找 Windows 字体目录，其他系统可设置 CJK_FONT 指向本地字体。使用同一套绘图指令生成 GitHub 所用 SVG 和 PDF 内矢量图。字体版本和渲染库差异可能改变换行。阅读已发布 PDF 无需这些依赖。

```sh
python -m pip install reportlab==4.4.9 matplotlib==3.10.7 fonttools==4.60.1
python scripts/typeset.py
```

两篇原预印本仍可独立复算，见 [SSH 脚本](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/scripts/analyze.py)与[许可脚本](https://github.com/Xuxintttt/network-isolation-leases/blob/cc7486de0d90146644ba3fb3351bf5fb7418509f/scripts/check.py)。本文集不修改原仓库的版本或实验记录。
