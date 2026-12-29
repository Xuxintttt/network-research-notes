# 第九条 SSH 连接值多少？

**Xuxintttt · 工程研究笔记 · 2026 年 12 月**

[**阅读全文**](review.md)　·　[十页 PDF](sensitivity.pdf)　·　[下载离线演示](https://github.com/Xuxintttt/network-research-notes/releases/download/v1.2/ssh-sensitivity.html)　·　[原始数据与脚本索引](DATA.md)　·　[独立复现包](https://github.com/Xuxintttt/network-research-notes/releases/download/v1.2/ssh-sensitivity-v1.2.zip)

假设每多开一条常驻连接，每次请求多付 10 毫秒，按原稿的参考尺度代入，九条比八条每次只省 **5.31 微秒的模型成本**。改变入窗规则，条件解从九条变为六条。这个数字不足以指导部署。

![原稿中的八条和九条只差很小的门槛](figures/boundary.svg)

## 这次增加了什么

- **推导。** 给出八条与九条的稳健决策条件、不可识别性的构造证明和参数区间内的最坏额外成本。另求出两条连接、至多四个不等残余阻塞源下，均匀分配能否使期望等待最小的精确判据。
- **历史数据复核。** 重新读取 [64 对 HTTPS 请求](data/pairs.csv)。严格差分实际使用 41 对，依次删掉一对时，21 次会改变原来 10 毫秒情景的最优规模。[查看各次结果](sensitivity.json)
- **补充实验。** 给原来两种策略加上“独立但预热”的对照。两批本机回环实验共 24 个下载区组、432 次小消息。另有 35 次资源测量和 72 次关闭诊断。[看逐次数据、诊断和局限](DATA.md)
- **复核范围。** 原数据来自手机共享网络，新测量使用 Windows 本机回环和 Paramiko。没有合并这两组样本。资源读数尚未折算成原网络中的常驻连接成本，仍不能推荐实际最优条数。

本文是对[原始 SSH 预印本](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/paper.md)与[后续配对分析](https://github.com/Xuxintttt/network-research-notes/blob/v1.1/notes/03.md)的独立复核。原稿保留，[原稿修订建议](原稿修订建议.md)作为附录单列。复核问题由作者提出，Codex 协助推导、编写并运行实验、核对数据和撰写。未经同行评审。

下载演示后可离线打开。上方改变成本和取样口径，下方固定严格窗口，逐对删除并重算。频数只展示敏感程度，不能当作最优连接数的概率分布。

## 验证留存结果

进入本文所在的 studies/ssh-sensitivity 目录，或进入独立复现包解压出的目录，执行以下命令。使用 CPython 3.12，复算不需要安装网络库，不需要网络或密钥。

~~~sh
python -I verify.py
~~~

[review.py](review.py)使用有理数从原始 CSV 重算。输出 [sensitivity.json](sensitivity.json) 包括口径变动、各成本的删一结果、两个角点的最坏额外成本、最优整数构造、四源非均匀模型枚举。使用[原稿的数据字典](https://github.com/Xuxintttt/ssh-multiplexing-study/blob/ba6706e5f4c2c0e01046895fa690694ae9d7e5fe/data/README.md)。数据文件的 SHA-256 由脚本另行核对。

[summarize.py](summarize.py)按预定时刻与随机种子核对记录完整性、每轮六种顺序、阶段耗时恒等式和全部 432 次小消息是否完整落入下载期。机器复算结果分为 [首轮](timing-summary.json) 和 [复验](repeat-summary.json)。程序核对的是已记录结果的自洽性，无法证明所有时钟事件都没有遗漏。

[summarize_capacity.py](summarize_capacity.py)检查独立的资源观测。结果见 [资源汇总](resources-summary.json)。这部分单独运行，不能把结果当成真实公网实验。

## 设计与复测

本机实验使用 Windows、CPython 3.12.14、Paramiko 4.0.0、psutil 7.2.2。在隔离的 Python 环境中安装依赖。所有数据都是程序产生的固定字节。每轮建立新的本地成对套接字，每批在内存生成一个临时主机身份。不访问外部服务，不读取或保存个人凭据，不修改代理配置和系统服务。下载速率为计划的应用数据速率，协议开销不计入。

~~~sh
python -m pip install paramiko==4.0.0 psutil==7.2.2
python bench.py --out new-initial
python teardown.py
python bench_followup.py --out new-repeat
python capacity.py --out new-resources
~~~

每个 --out 指定一个全新目录。请依次运行各组计时任务，避免彼此争用。不要用脚本重新生成的数据覆盖随稿目录。计时受机器与调度影响，新数据不应逐字节相同。脚本遇到消息不匹配或超时会停止，未完成的批次不能计为全部通过。

- loopback 与 repeat 的设计文件包含随机种子和 18 个计划时刻。rounds.csv 保存接收到的首末字节时刻、累计应用字节和实际平均速率。timings.csv 依次记录区组、三联组、位置、策略、计划时刻、起止、调度迟到、建连或取得已有连接、开通道、收发与总耗时。所有以 `_ns` 结尾的列均以纳秒计。每轮以预定下载起点为时间零点。
- 每个区组有两条预热 SSH。后台只在第一条下载。shared 在第一条上开新通道，separate 在第二条上开新通道，cold 每次另外创建全新 SSH 再开通道。后两者都与下载使用不同的 SSH 传输实例。三者在同一台机器上，共用进程、调度器与协议实现。第一条与第二条的身份和建立顺序没有互换。
- 初测的 stderr.txt 原样保留。单独的 teardown.py 在没有大下载时做 72 次冷连接诊断，见 closure.json。复验改用新随机种子，并记录每条传输的事件阶段。verified_reply 表示最后一个小消息已经校验，verified_block 表示本组也已验完大传输，teardown 表示开始回收 SSH 对象。事件记录不包含会话内容。
- resources/measured.csv 每行在独立进程中产生，先做一次丢弃的预热，再对指定规模串行建连并用每条连接做一次小消息交换。内存和句柄等取空闲结束时与测量前的差值。私有内存为该进程的 private 字节，两个端点均在本进程内。0 条是空对照。关停成本、密钥生成、生产认证与外部链路均未计入。
- 资源中位数按规模分别统计。9 减 8 的差值先按同轮相减，再对五个差值取中位数。不能用两列中位数的差代替。资源价格留空。

## 重新排版

图和论文正文都在本目录内。draw.py 调用从前一版研究手记排版工具调整的 layout 辅助代码。黑白 PDF 使用本地 Noto Serif SC 可变 TrueType 字体。默认位置为 Windows 字体目录，也可通过 CJK_FONT 指定。复算不依赖排版工具。

~~~sh
python -m pip install reportlab==4.4.9 matplotlib==3.10.7 fonttools==4.60.1
python draw.py
~~~

复核演示的模板保存在 layout/explore.template。将其中唯一的 __DATA__ 替换成 sensitivity.json 的 JSON 文本，即可在没有本地服务器的条件下加载。
