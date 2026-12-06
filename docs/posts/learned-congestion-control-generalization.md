---
title: 学习型拥塞控制的泛化能力：决策树、深度强化学习与大语言模型引导的演化
date: 2026-12-06
slug: learned-congestion-control-generalization
authors:
  - ihsin
categories:
  - 计算机网络
draft: true
---

# 学习型拥塞控制的泛化能力：决策树、深度强化学习与大语言模型引导的演化

原文为斯坦福大学 CS244C（2026 年冬季学期，加利福尼亚州斯坦福）课程论文。本文为中文译文，原文及图表的权利归原权利人所有。

Duy Nguyen、Andrew Grant、Armaan Abraham

斯坦福大学（Stanford University）<br>
联系邮箱：`duynguy@stanford.edu`，`agrant27@stanford.edu`，`armaana@stanford.edu`

Remy [12] 证明了由计算机生成的拥塞控制算法（CCA）在其训练分布内能够超越数十年来的人工设计。然而，Remy 的决策树 CCA 在训练范围之外的网络条件下泛化能力较差。尽管这一现象早在十多年前就已被发现，但据我们所知，目前尚未有工作在 Remy 的泛化图谱上——即在相同的环境、相同的观测空间与动作空间下进行训练——评估由其他学习方案生成的 CCA。我们在 Remy 的仿真与评估框架内实现了另外两种 CCA 学习方案——一个深度强化学习（RL）智能体和一个由大语言模型（LLM）引导的代码演化系统——并将它们在训练分布之外链路速率上的性能与 Remy CCA 进行了比较。我们发现，不同 CCA 学习方案的泛化优势取决于链路速率是高于还是低于训练链路速率范围。最终，我们所评估的所有 CCA 学习方案中，没有任何一种在分布内和分布外性能上同时优于其他方案，这可能意味着这两种特性之间存在更根本的权衡。

<!-- more -->

## 1 引言 {#introduction}

我们在 Remy 的泛化设定下评估另外两种策略表示方法。在保持观测空间不变的前提下，我们提出如下问题：神经网络和大语言模型（LLM）引导的代码演化系统在分布外泛化能力上与 Remy 的决策树相比表现如何？

我们比较了三种表示方法：

1. **决策树（Remy）**：使用一棵 `WhiskerTree` 将观测区间映射到动作，通过对树结构进行演化搜索来优化。
2. **神经网络（PPO）**：使用神经网络将相同的观测映射到相同的动作，在 Remy 的 C++ 仿真器中通过近端策略优化（PPO）[10] 进行训练。
3. **源代码（AlphaCC）**：由 LLM 生成将观测映射到动作的源代码策略，在 Python 仿真器中通过变异进行演化，并翻译为 C++ 代码用于最终评估。

## 2 相关工作 {#related-work}

Remy [12] 开创了自动化 CCA 设计的先河，其底层模型类为决策树。Sivaraman 等人 [11] 进一步研究了其泛化能力，发现在窄范围内训练的决策树在更广泛的条件下性能会退化，而更宽的训练范围则是以牺牲峰值性能来换取鲁棒性。

随后涌现了多种基于学习的方法：PCC [5] 采用在线学习进行效用最大化；Aurora [7] 将深度 RL 应用于拥塞控制；Yan 等人 [13] 构建了用于系统性 CCA 对比的 Pantheon 基准测试平台。这些工作证明了神经网络可以学习拥塞控制，但并未在同一仿真与评估框架内系统性地比较不同学习方案的泛化能力。

CCAC [2] 引入了使用 SMT 求解器对 CCA 进行形式化验证的方法。CCmatic [3] 将其扩展到带有形式化保证的自动合成，但仅限于固定的窗口调整模板内。

AlphaEvolve [9] 展示了用于数学优化的 LLM 引导代码演化。我们的方法将这一范式适配到拥塞控制领域，使用基于仿真的适应度（fitness）替代数学验证。

Copa [1] 和 BBR [4] 代表了手工设计的 CCA，分别编码了关于基于延迟和基于模型的拥塞控制的领域知识。

## 3 方法 {#methods}

### 3.1 仿真设置与评估 {#simulation-setup-and-evaluation}

**仿真设置。**我们采用与 Remy [12] 相同的哑铃型（dumbbell）网络拓扑，包含两个随机启动和停止数据流的发送端。每条流的持续时间从指数分布中采样，在流活跃期间，发送端决定何时发送数据包以及发送多少数据包。对于我们评估的每组 CCA，在给定时刻是否发送数据包的决策由拥塞窗口以及已发送数据包之间的最小时间间隔共同决定，而这两者由每个策略所选择的动作直接更新。为了比较每种 CCA 学习方案的泛化能力，我们固定了仿真器的所有网络条件，仅在学习和评估过程中改变链路速率。

| 物理量 | 设计范围 | 分布 |
| --- | --- | --- |
| 最大发送端数量 <i>n</i><sub>max senders</sub> | 2 | 均匀分布 |
| “开启”（on）过程 | 均值 5 s | 指数分布 |
| “关闭”（off）过程 | 均值 5 s | 指数分布 |
| 链路速率 | 可变 | 均匀分布 |
| 往返时延（RTT） | 150 ms | 均匀分布 |
| 队列容量 | 无限制 | — |

*表 1：用于训练和评估的网络条件。*

**效用与归一化得分。**Remy 和 PPO 均使用如下效用函数进行训练：

<p style="text-align: center;"><i>U</i> = log(throughput) − <i>δ</i> · log(delay), &nbsp;&nbsp; (1)</p>

在我们的实验中取 <i>δ</i> = 1，因此训练直接优化吞吐量与延迟之间的权衡。由于评估跨越了很宽的链路速率范围，原始效用值在不同容量之间无法直接比较。因此，为了进行跨速率对比、绘图和汇总，我们采用归一化得分：

<p style="text-align: center;"><i>S</i> = log<sub>2</sub>(throughput / capacity) − log<sub>2</sub>(delay / min_rtt). &nbsp;&nbsp; (2)</p>

该得分保留了与训练效用相同的吞吐量-延迟结构，但以相对于链路容量和最小 RTT 的方式衡量性能。得分为 0 意味着完美的链路利用率且无排队延迟。

**Whisker Tree 表示。**Remy 将拥塞控制算法表示为从发送端状态到三参数动作的查找表。一个 RemyCC 由分段常数规则组成，每条规则将状态空间中的一个矩形区域映射到一个固定动作。在优化过程中，Remy 会反复细分高频使用的区域，生成一个类似八叉树（octree-like）的划分，从而在保持控制器紧凑的同时将表示能力集中在最关键的区域。

**观测空间。**在原始 Remy 建模中，发送端状态由三个变量组成：`ack_ewma`，即 ACK 到达时间间隔的指数加权移动平均（EWMA）；`send_ewma`，即回显的发送端时间戳间隔的 EWMA；以及 `rtt_ratio`，即当前 RTT 与该流上观测到的最小 RTT 之比。该状态在每次收到 ACK 时更新，并在新流开始时重置。

**动作空间。**每条 Remy 规则输出一个三维动作 (<i>m</i>, <i>b</i>, <i>r</i>)，其中 <i>m</i> 是对拥塞窗口的乘法更新，<i>b</i> 是加法窗口调整，<i>r</i> 是最小发送间隔（inter-send interval）。三者共同控制窗口增长与发包节奏（pacing）。

**评估协议。**所有结果均使用 Remy 原始的 C++ 仿真器（`sender-runner`）。除非另有说明，我们在 0.1–100 packets/ms（1–1000 Mbps）范围内按对数均匀分布的 99 个链路速率上进行评估，参数设定为 RTT = 150 ms、2 个发送端、平均开/关持续时间 5000 ms 以及无限缓冲区。

**训练与评估。**所有三种方法均在同一个 C++ 仿真器中进行评估。Remy 和 PPO 直接在 C++ 中训练。AlphaCC 在 Python 中训练，但在评估时会被翻译为 C++：通过固定提示词将 Python 源代码和 C++ 的 `Rat` 类接口提供给 GPT-5.3-codex，由其生成可编译的 `AlphaCCRat` 子类（与 PPO 的 `NeuralRat` 集成方式相对应）。如果生成的代码编译失败，翻译将最多重试三次，若仍失败则拒绝该候选方案。

### 3.2 PPO：深度强化学习 {#ppo-deep-reinforcement-learning}

对于我们的 PPO 智能体，我们考虑在每个发送端本地执行同一个神经网络，最终将本地观测映射为关于何时发送下一个数据包的决策。该神经网络的参数对每个发送端都是相同的，并且在单次仿真过程中保持不变。神经网络接受与 Remy 决策树相同的输入，并在每个动作维度上使用相同的离散化动作空间。

#### 3.2.1 将 PPO 智能体接入 Remy 代码库 {#slotting-our-ppo-agent-into-the-remy-codebase}

我们在原始 Remy 代码库中实现了一个新的 `NeuralRat` 类，作为 Remy 决策树所使用的现有 `Rat` 类的子类，从而将决策算法与外围的智能体接口及仿真基础设施解耦。该子类继承了相同的数据包发送逻辑、记忆追踪（memory tracking）和仿真接口，仅重写了将当前记忆状态映射为窗口增量（window increment）、窗口乘数（window multiple）和发送间隔（intersend）的方法。基类 `Rat` 通过在 whisker tree 中查找来获取这些值，而 `NeuralRat` 则通过神经网络执行一次前向传播，并从其输出所描述的分布中进行采样，具体方式如下所述。

#### 3.2.2 网络输入与动作选择 {#network-inputs-and-action-selection}

神经网络以四维观测 <b>x</b> = (`sewma`, `rewma`, `rtt_ratio`, `slow_rewma`) 作为输入，输出一个未归一化的得分矩阵 <b>Z</b> ∈ ℝ<sup><i>K</i> × <i>N<sub>k</sub></i></sup>，其中 <i>K</i> = 3 为动作维度数（窗口增量、窗口乘数和最小发送间隔），<i>N<sub>k</sub></i> 为维度 <i>k</i> 的离散分箱（bin）数量。每一行通过带温度缩放的 softmax 独立归一化为概率分布：

<p style="text-align: center;"><i>π</i>(<i>a</i><sub><i>i</i></sub><sup><i>k</i></sup>) = exp(<i>z</i><sub><i>k</i>,<i>i</i></sub> / <i>τ</i>) / ∑<sub><i>j</i></sub> exp(<i>z</i><sub><i>k</i>,<i>j</i></sub> / <i>τ</i>), &nbsp;&nbsp; (3)</p>

其中 <i>τ</i> 是控制每个输出分布熵值的温度参数。在每个决策点，对每个维度 <i>k</i> 独立采样一个动作索引 <i>a<sub>k</sub></i> ∼ Categorical(<i>π</i>(<i>a</i><sub>1</sub><sup><i>k</i></sup>), …, <i>π</i>(<i>a</i><sub><i>N<sub>k</sub></i></sub><sup><i>k</i></sup>))，从而为每个动作维度选定一个具体的离散值。

#### 3.2.3 训练概述 {#training-an-overview}

为了学习神经网络的参数，我们采用近端策略优化（PPO），它属于更广泛的策略梯度方法家族。从抽象层面来看，在每次训练迭代中，当前唯一的神经网络会被加载到固定数量仿真（即轨迹展开，rollout）的所有发送端中，并记录每次 rollout 的最终效用。由于动作是从网络在给定输入下定义的分布中采样的，这会自然地在每个输入处产生动作多样性，进而可用于生成梯度信号。

随后，网络参数通过如下方式更新：对于最终效用高于当前迭代所有 rollout 平均效用的轨迹，略微提高其中所选动作的概率；对于效用低于均值的轨迹，则降低其中所选动作的概率。由于动作分布的整个定义域都由策略网络决定，我们可以通过增大得分向量中对应该动作的元素 <i>z</i><sub><i>k</i>,<i>i</i></sub> 并减小同一动作维度上 <b>z</b><sub><i>k</i></sub> 的所有其他元素，以完全可微的方式提高从策略网络中采样某动作的概率。这种对动作进行加权提升和抑制的过程，会基于每次 rollout 的汇总最终效用平等地应用于该次 rollout 中的所有发送端。

#### 3.2.4 训练细节 {#training-the-specifics}

在每次 rollout 期间，每个发送端将其经验记录为一个事件序列，每个事件包含：一次观测、采样的动作、当前策略下该动作的对数概率、该次 rollout 的最终效用，以及该次 rollout 中所有发送端的事件总数（我们称之为 rollout 事件数）。我们假设动作上的联合概率在三个维度之间可分解，因此联合对数概率为 log <i>π</i>(<i>a</i> | <i>s</i>) = ∑<sub><i>k</i></sub> log <i>π</i>(<i>a<sub>k</sub></i> | <i>s</i>)。

为了计算更新，我们从当前迭代收集的经验中均匀采样一个批次的事件。通过在批次内的所有事件上将效用归一化为零均值和单位方差，为每个事件得到一个“优势值”（advantage）<i>Â<sub>i</sub></i>。对于每个采样的事件，在记录的观测上重新评估网络，以生成所采取动作的新对数概率。新旧策略之间的概率比 <i>r<sub>i</sub></i> = exp(log <i>π<sub>θ</sub></i>(<i>a</i> | <i>s</i>) − log <i>π</i><sub><i>θ</i><sub>old</sub></sub>(<i>a</i> | <i>s</i>)) 用于定义 PPO 裁剪代理损失（clipped surrogate loss）：

<p style="text-align: center;"><i>L</i><sub><i>i</i></sub><sup>PPO</sup> = −min(<i>r<sub>i</sub></i> <i>Â<sub>i</sub></i>, clip(<i>r<sub>i</sub></i>, 1 − <i>ϵ</i>, 1 + <i>ϵ</i>) <i>Â<sub>i</sub></i>), &nbsp;&nbsp; (4)</p>

其中 <i>ϵ</i> 为裁剪阈值。每个事件被赋予一个权重 <i>w<sub>i</sub></i>，等于整个批次中 rollout 事件数的均值除以该事件所属 rollout 的事件数，以防止事件数更多的 rollout 在损失中占据过高权重。在大小为 <i>B</i> 的批次上最小化的总损失为：

<p style="text-align: center;"><i>L</i> = ∑<sub><i>i</i>=1</sub><sup><i>B</i></sup> <i>w<sub>i</sub></i> <i>L</i><sub><i>i</i></sub><sup>PPO</sup>. &nbsp;&nbsp; (5)</p>

| 参数 | 取值 |
| --- | --- |
| 优化器 | AdamW [8] |
| 训练步数 | 432 |
| 每训练步的 rollout 数 | 72 |
| 隐藏层维度 | 256 |
| 隐藏层数量 | 2 |
| 激活函数 | GeLU [6] |
| 学习率 | 3 × 10<sup>−4</sup> |
| 权重衰减 | 1 × 10<sup>−3</sup> |
| 梯度裁剪最大范数 | 1 |
| PPO 裁剪阈值 <i>ϵ</i> | 0.2 |
| 批次大小（事件数） | 4.5 × 10<sup>6</sup> |
| 每训练步的梯度更新次数 | 5 |

*表 2：PPO 超参数配置。*

我们最初发现使用原始观测进行训练的效果较差。为了改进这一问题，我们为每个观测维度 <i>d</i> 维护了在迄今收集的所有经验上持续更新的运行均值 <i>μ<sub>d</sub></i> 和标准差 <i>σ<sub>d</sub></i>，并在输入网络前将每个输入归一化为 <i>x̂<sub>d</sub></i> = (<i>x<sub>d</sub></i> − <i>μ<sub>d</sub></i>) / <i>σ<sub>d</sub></i>。这一改动提升了最终性能，我们报告的所有结果均采用了此归一化方法。表 2 列出了所有与 PPO 相关的超参数。

### 3.3 AlphaCC：LLM 引导的代码演化 {#alphacc-llm-guided-code-evolution}

受 AlphaEvolve [9] 启发，AlphaCC 直接演化 Python 源代码。候选策略在 Remy 事件驱动仿真器的 Python 重新实现版本中进行评估，该实现已针对 C++ 的 `sender-runner` 校准至平均误差 ≤ 3%。[^1]每个候选策略都是一个 Python 函数 `evolved_policy(memory)`，将相同的四维 EWMA 观测映射到相同的动作三元组。与 Remy 的无状态树查找或 PPO 的前向传播不同，这些函数可以通过函数属性在多次调用之间维护持久状态（例如阶段变量、带宽估计等）。

#### 3.3.1 演化循环 {#evolution-loop}

演化过程从六个手写的 Python 策略开始，涵盖基于丢包（AIMD）、基于延迟（Copa [1]）、基于速率（受 BBR 启发 [4]）以及极简（常数）策略家族。在总共 15 代的每一代中，生成五个新的候选策略。对于每个候选策略，以相等的概率从归档库（archive）中选择一个父代——要么选择适应度最高的策略（利用，exploitation），要么随机选择一个成员（探索，exploration）。父代的完整源代码、其适应度得分以及其他高性能策略的源代码会被一并提供给 GPT-5.3-codex，由其返回一个完整的修改后 Python 函数。

在正式评估之前，每个候选策略都会经过一次双调用合理性检查（sanity check）：分别在 `rtt_ratio = 1.5`（中度拥塞）和 `rtt_ratio = 1.05`（接近空闲）下运行。如果策略未能返回有效动作，或在低拥塞下从未增大其窗口，则被视为退化策略并予以拒绝。通过检查的候选策略将在 Python 仿真器的训练条件（15 Mbps、150 ms RTT、2 个发送端）下进行评估。如果候选策略的归一化得分 <i>S</i> 优于其父代，则将其加入归档库。整个过程共包含 75 次候选评估（15 代 × 5 个候选）。

#### 3.3.2 多点训练 {#multipoint-training}

在基线配置中，每个候选策略仅接收来自单一网络条件的单个适应度得分。这为 LLM 提供了标量信号，但并未提供关于该策略在不同链路速率下表现如何的任何信息。在初步实验中，这种单点设定生成的策略表现不佳。为了提供更丰富的反馈信号，我们评估了一种多点（multipoint）配置：每个候选策略在跨越 Remy 10× 训练范围的六个链路速率上进行测试。所得到的按速率划分的得分向量会被包含在变异提示词中，从而向 LLM 传递哪些条件导致性能退化的信号。我们在第 4.3.1 节中结合一组多样化的初始种子对这种多点配置进行了研究。

## 4 实验结果 {#results}

### 4.1 主要对比：各方法在不同链路速率下的表现 {#main-comparison-all-methods-across-link-rates}

<figure markdown>
  ![三种 CCA 学习方案在 Remy C++ 仿真器中的归一化得分对比](../assets/learned-congestion-control-generalization/fig1-main-comparison.png){ loading=lazy }
  <figcaption><strong>图 1：</strong>三种 CCA 学习方案生成的 CCA 在 Remy 的 C++ 仿真器中的评估结果。上方水平条（单速率训练则为垂直线）标示了训练所使用的链路速率范围。</figcaption>
</figure>

图 1 展示了所有三种学习方案生成的 CCA 在 Remy 的 C++ 仿真器中、跨越 1–1000 Mbps 的 99 个对数间隔链路速率上的归一化得分。与文献 [12] 中观察到的规律相呼应，我们看到在 4.7–47.4 Mbps 链路速率范围上训练的 Remy CCA（10x）在该范围内的整体表现优于在 15 Mbps 单一链路速率上训练的 Remy CCA（1x），但 1x Remy CCA 在其单一训练链路速率（15 Mbps）处表现更好。

PPO 和 Remy 1x CCA 在训练链路速率处取得了相当的性能，其中 Remy 1x 略胜一筹（在所有 CCA 中取得了最高性能）。有趣的是，在训练链路速率附近，PPO CCA 的泛化表现似乎略优于 Remy CCA。

虽然 AlphaCC 在训练链路速率处落后于其他 CCA，但它在更高的链路速率上展现出极其出色的泛化能力。同时，它在较低链路速率下呈现出所有 CCA 中独有的尖峰状（spiky）性能波动。

### 4.2 PPO 专项分析 {#ppo-specific-analysis}

#### 4.2.1 PPO 训练进程出现平台期 {#ppo-training-progress-plateaus}

<figure markdown>
  ![PPO 在 15 Mbps 训练过程中的未归一化效用曲线](../assets/learned-congestion-control-generalization/fig2-ppo-training.png){ loading=lazy }
  <figcaption><strong>图 2：</strong>PPO 在训练过程（15 Mbps）中的未归一化效用变化。</figcaption>
</figure>

在我们的 PPO 学习方案中，我们观察到初期提升较慢，随后迅速提升，最终性能进入平台期（图 2）。最终由 PPO 生成的 CCA 与最终由 Remy 生成的 CCA 在性能上非常接近，这一事实表明该性能水平可能是跨越所有 CCA 类别的一个更根本的极限。另一种可能是，我们为 PPO 智能体观察到的平台期实际上只是缓慢上升的阶段，若有更长的训练预算则仍可继续提升性能。我们推测，针对 PPO 学习方案的效率仍有大量优化空间，这将有助于未来开展此类分析。

#### 4.2.2 PPO 策略采样温度以出乎意料的方式影响泛化能力 {#ppo-policy-sampling-temperature}

<figure markdown>
  ![不同采样温度下 PPO CCA 在各链路速率上的性能对比](../assets/learned-congestion-control-generalization/fig3-ppo-temperature.png){ loading=lazy }
  <figcaption><strong>图 3：</strong>PPO CCA 在不同链路速率下的性能与采样温度的关系。更高的温度意味着动作分布具有更高的熵。</figcaption>
</figure>

我们将在采样温度为 1 的条件下训练得到的 PPO 智能体取出，并在不同温度下对其进行评估。我们的假设是：更高的温度——即熵更高的动作分布——可能会带来更好的泛化能力，因为从某种意义上说，这会使策略不那么“固执”（less committal）。除了评估高于 1 的温度（10）之外，我们还在温度为 0.1 的条件下进行了评估，从而得到比训练时熵更低的策略。结果发现，更高熵的策略在所有链路速率上的表现都更差。然而令人惊讶的是，更低熵的策略虽然在训练链路速率处表现不如基础策略，但在更高的链路速率上却优于基础策略。

### 4.3 AlphaCC 专项分析 {#alphacc-specific-analysis}

#### 4.3.1 单点失败与多点训练 {#single-point-failure-and-multipoint-training}

在单点训练（仅提供来自 15 Mbps 的单个适应度标量）下，LLM 在 15 代内未能相对于任何种子基线取得改进。单一标量无法提供梯度信息——LLM 无法判断哪些速率出现了退化以及原因何在。

切换到跨越 6 个链路速率的多点训练（匹配 Remy 10× 的训练范围）后，变异提示词中包含了每个速率对应的得分向量。这种更丰富的反馈使改进成为可能：每个种子家族都在 1–3 代内取得了提升。

为了测试对初始化的鲁棒性，我们从四个结构迥异的种子出发，运行了 8 次独立演化（每个家族 2 次）：

- **Minimal**：无任何拥塞控制逻辑。
- **AIMD**：基于丢包；在超过 RTT 比值阈值时执行乘性减。
- **Copa**：基于延迟；将窗口向 1 / (<i>δ</i> · <i>q</i><sub>delay</sub>) 调整。
- **BBR**：基于速率；根据接收速率 EWMA 设定发送间隔。

```python
# From constant_r1 (started from scratch):
bdp_pkts = max(1.0, min_rtt / rec)
scale = max(1.0, min(12.0, math.sqrt(bdp_pkts)))
intersend = 1.0 / max(1e-6, target_rate * pace_gain)
inc = int(max(1.0, round(0.55 * scale + ...)))

# From aimd_r1 (started from AIMD seed):
bdp_est = max(0.2, min(600.0, min_rtt / rec))
bdp_scale = max(1.0, min(18.0, math.sqrt(bdp_est)))
intersend = rec / boost
inc = int(max(1.0, min(36.0, 1.2 + 0.95*bdp_scale)))

# From pacing_r1 (started from pacing seed):
bdp_pkts = max(1.0, min_rtt / rec)
bdp_scale = max(0.7, min(6.0, math.sqrt(bdp_pkts)))
intersend = 1.0 / max(1e-6, target_rate)
inc = max(1, int(1 + 1.4 * bdp_scale))
```

*图 4：从演化得到的 Python 策略中摘录的核心机制（每个种子家族一个）。所有策略均通过 `min_rtt / rec_ewma` 计算 BDP，按 √BDP 进行缩放，并依据接收速率进行 pacing。*

**主要发现。**没有任何演化策略在 50 速率均值上击败 Remy 1x（最佳演化策略为 −0.44，Remy 为 −0.63）。不过，每个种子家族都相对于自身基线取得了显著提升，其中 Minimal 种子的增益最大（适应度提升 +2.22，仅用一代就从零拥塞控制逻辑演化为 BDP 缩放 pacing）。基于 Minimal 种子演化出的策略取得了最平坦的泛化曲线，在 39–1000 Mbps 范围内始终保持在 −0.22 至 −0.48 之间，而 Remy 则退化至 −1.88。

#### 4.3.2 机制收敛 {#mechanistic-convergence}

我们检查了全部 8 个最终演化策略，并对其中四个结构要素的存在情况进行了分类。该分类由一位作者在事后完成，标签并未用于演化过程。无论初始种子家族是什么，全部 8 个策略都收敛到了相同的架构：

1. **BDP 代理（8/8）**：`bdp = min_rtt / rec_ewma`，用于近似瓶颈速率下的在途数据包数（in-flight packets）。
2. **在途缩放（8/8）**：窗口增量与 √`bdp` 成正比。
3. **基于速率的 pacing（8/8）**：根据接收速率 EWMA 设定 `intersend`，而非纯粹由窗口驱动。
4. **队列压力感知（8/8）**：利用 RTT 比值阈值（约 1.3 和约 2.0）控制增长、维持和退避阶段之间的切换。

这四个种子家族编码了结构上截然不同的 CCA 设计哲学：minimal 种子不提供任何拥塞控制逻辑，AIMD 基于丢包，Copa 基于延迟，BBR 基于速率。四者全部收敛到了按在途量缩放的 pacing——甚至包括从零开始的 minimal 种子。我们无法区分这种收敛究竟反映了适应度地形上的真实吸引子，还是反映了 LLM 无法探索超出熟悉 TCP 模板范围的局限性。

图 4（文中亦称附录 A 图 4）展示了从不同种子演化出的三个策略的核心代码。尽管变量名和阈值各异，但结构模式完全一致：根据 `min_rtt / rec_ewma` 估计 BDP，按 √BDP 缩放窗口变化，并按估计的接收速率进行 pacing。

#### 4.3.3 演化轨迹 {#evolution-trajectory}

<figure markdown>
  ![按种子家族划分的演化轨迹曲线](../assets/learned-congestion-control-generalization/fig5-evolution-trajectory.png){ loading=lazy }
  <figcaption><strong>图 5：</strong>按种子家族划分的演化轨迹（每个家族为 2 次运行的均值）。虚线表示 Remy 1x（−1.35）。BBR 种子收敛最快；Minimal 种子起点最低，但稳步提升。</figcaption>
</figure>

图 5 展示了 8 次运行（4 个家族 × 2 次重复）中每个种子家族的当前最优得分变化。大部分提升发生在前 3 代，之后收益递减。以 BBR 为种子的运行收敛最快，在第 1 代便接近 Remy 1x 的水平。

## 5 结论 {#conclusion}

我们在 Remy 的训练与评估设定下，将另外两种 CCA 学习方案——通过 PPO 学习的神经网络与 LLM 引导的代码演化系统——与 Remy 的决策树进行了对比。总体而言，我们发现没有任何一种方法能够同时取得更优的分布内性能和分布外性能。此外，我们并未发现某类学习型 CCA 在所有方向上都一贯地泛化得更好或更差，相反，泛化能力取决于方向——某些 CCA 在高于训练所见链路速率的条件下表现更好，而另一些则在低于训练所见链路速率的条件下表现更好。

所有 CCA 学习方案普遍缺乏泛化能力，这可能表明通过最大化离线测量的最终效用来学习 CCA 本身存在某种根本性缺陷。或许需要改变问题的建模方式或策略可获取的信息，才能同时得到高性能且鲁棒的 CCA。例如，允许策略从当前所处网络中实时收集的经验里进行在线学习，可能是实现良好泛化的必要条件。

尽管 Remy 原始源代码的公开发布使得我们的学习方案能够与 Remy 进行受控对比，但本分析仍存在若干局限。首先，我们在生成 Remy CCA 时面临计算瓶颈，优化时间不足可能导致我们得到的 Remy CCA 与原始 Remy 论文 [11, 12] 中展示的结果存在差异。此外，对于 Remy 和 PPO，我们在每种训练条件下仅训练了一个策略；从多个初始随机种子从头训练将有助于开展更具鲁棒性的分析。

## 参考文献 {#references}

- [1] Venkat Arun and Hari Balakrishnan. 2018. Copa: Practical Delay-Based Congestion Control for the Internet. In *Proc. USENIX NSDI*. 329–342.
- [2] Venkat Arun and Hari Balakrishnan. 2021. Automated Reasoning about Congestion Control. In *Proc. ACM SIGCOMM*.
- [3] Venkat Arun and Hari Balakrishnan. 2024. Automated Synthesis of Congestion Control Algorithms. In *Proc. USENIX NSDI*.
- [4] Neal Cardwell, Yuchung Cheng, C. Stephen Gunn, Soheil Hassas Yeganeh, and Van Jacobson. 2017. BBR: Congestion-Based Congestion Control. *ACM Queue* 14, 5 (2017), 20–53.
- [5] Mo Dong, Qingxi Li, Doron Zarchy, P. Brighten Godfrey, and Michael Schapira. 2015. PCC: Re-architecting Congestion Control for Consistent High Performance. In *Proc. USENIX NSDI*. 395–408.
- [6] Dan Hendrycks and Kevin Gimpel. 2023. Gaussian Error Linear Units (GELUs). (2023). arXiv:cs.LG/1606.08415 <https://arxiv.org/abs/1606.08415>
- [7] Nathan Jay, Noga Rotman, P. Brighten Godfrey, Michael Schapira, and Aurojit Panda. 2019. A Deep Reinforcement Learning Perspective on Internet Congestion Control. In *Proc. ICML*. 3150–3159.
- [8] Ilya Loshchilov and Frank Hutter. 2019. Decoupled Weight Decay Regularization. (2019). arXiv:cs.LG/1711.05101 <https://arxiv.org/abs/1711.05101>
- [9] Alexander Novikov, Ngân Vũ, Marvin Eisenberger, Emilien Dupont, Po-Sen Huang, Adam Zsolt Wagner, Sergey Shirobokov, Borja Ibarz, Kieran Milan, Daniel Zheng, Manzil Zaheer, Yannis Assael, Abigail See, Swarat Chaudhuri, George Holland, Alex Davies, Sebastian Nowozin, Pushmeet Kohli, and Alhussein Fawzi. 2025. AlphaEvolve: A Coding Agent for Scientific and Algorithmic Discovery. (2025). arXiv:cs.AI/2506.01942 <https://arxiv.org/abs/2506.01942>
- [10] John Schulman, Filip Wolski, Prafulla Dhariwal, Alec Radford, and Oleg Klimov. 2017. Proximal Policy Optimization Algorithms. (2017). arXiv:cs.LG/1707.06347 <https://arxiv.org/abs/1707.06347>
- [11] Anirudh Sivaraman, Keith Winstein, Pratiksha Thaker, and Hari Balakrishnan. 2014. An Experimental Study of the Learnability of Congestion Control. In *Proc. ACM SIGCOMM*. 479–490.
- [12] Keith Winstein and Hari Balakrishnan. 2013. TCP ex Machina: Computer-Generated Congestion Control. In *Proc. ACM SIGCOMM*. 123–134.
- [13] Francis Y. Yan, Jestin Ma, Greg D. Hill, Deepti Raghavan, Riad S. Wahby, Philip Levis, and Keith Winstein. 2018. Pantheon: the Training Ground for Internet Congestion-Control Research. In *Proc. USENIX ATC*. 731–743.

## 附录 A 补充材料 {#supplementary-material}

| 条件 | 有状态（Stateful） | 无状态（Stateless） | Copa |
| --- | --- | --- | --- |
| 邻近速率（9.5 Mbps） | −0.72 ± 0.06 | −2.54 | −3.06 ± 0.12 |
| 低速率（2.4 Mbps） | −1.57 ± 0.51 | −0.75 | −1.36 ± 0.10 |
| 高速率（59.8 Mbps） | −0.78 ± 0.07 | −1.92 | −5.70 ± 0.12 |

*表 3：有状态性消融实验。AlphaCC（有状态）：5 个探索性策略中的最佳 3 个；Copa：5 个随机种子的均值 ± 标准差；无状态（Stateless）：单次演化运行。*

## 附录 B AI 使用声明 {#ai-use-statement}

除了在 AlphaCC 算法本身中使用 AI 之外，我们还在开发与实现过程中使用了 AI 工具作为辅助。我们借助 AI 工具协助将代码从 Python 转换为 C++ 以便进行评估。然而，我们并未将任何 AI 工具作为事实或科学真理的权威来源。

我们还使用 AI 协助解决了旧版 Remy 仓库中因依赖项过时引起的构建错误。具体针对 PPO 智能体，我们制定了重构 Remy 代码库以支持多种 CCA 学习方案的计划，Claude 根据该计划编写了大部分重构实现。Claude 还编写了 PPO 算法的初始原型，但当前版本与该初始原型已有很大不同，因为我们根据新的实验结果对其进行了持续的人工迭代调整。

## 脚注 {#footnotes}

[^1]: 校准脚本：`cs244c-submission/scripts/calibrate.py`。在 4 棵 whisker tree × 9 个链路速率上进行了评估；每棵树的平均误差介于 2.4%（1x）到 3.8%（20x）之间。
