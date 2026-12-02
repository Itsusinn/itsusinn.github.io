---
title: 用 Verus 编写可证明正确的 Rust 代码
date: 2026-12-01
slug: verus-provably-correct-rust
authors:
  - ihsin
categories:
  - 软件工程
---

# 用 Verus 编写可证明正确的 Rust 代码

原文由 Amazon Science 于 2026 年 8 月 31 日发布。本文为中文译文，原文及图片的权利归原权利人所有。[Amazon Science 原文](https://www.amazon.science/blog/developing-provably-correct-rust-code-with-verus)

[Bryan Parno](https://www.amazon.science/author/bryan-parno)

Verus 是一款程序验证器。它能自动检查代码是否符合描述其功能的数学规约，为软件项目提供更强的安全保证。

<!-- more -->

**要点**

- Verus 是面向 Rust 的开源自动化程序验证器。它检查代码在所有可能的输入下是否都符合数学规约，能发现传统测试可能遗漏的边界情况。
- 开发者可以用类似 Rust 的语法直接在源代码中编写前置条件和后置条件，通常不到一秒就能看到反馈。AI 智能体也可以辅助生成证明。
- Verus 能用数学证明验证 Rust 的 `unsafe` 代码块，也能验证采用自定义加锁方案的并发代码，让 AWS Nitro 隔离引擎这类对性能要求很高的实现重新获得经机器检查的安全保证。
- Amazon 已用 Verus 证明关键基础设施中一些核心原语的正确性。采用 Verus 的开源项目还包括证书验证库、数据格式解析器，以及 Kubernetes 控制器等分布式系统组件。

许多开源项目和企业软件项目都在采用 Rust，[Amazon](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) 也有[几项这样的实践](https://www.amazon.science/blog/how-prime-video-updates-its-app-for-more-than-8-000-device-types)。Rust 的性能和灵活性与 C 相近，其类型系统还能自动防止多种缺陷和安全漏洞。用 Rust 写出的代码既快，通常也更可靠、更安全。

要让代码真正做到正确和安全，还需要更多保证。比如，在 C 中访问数组边界之外的内存，可能导致难以预料的后果。Rust 遇到数组越界会终止程序，因此更安全，但正确的程序本身就应避免越界访问。至于程序能否算出预期结果、会不会泄露它能访问的敏感信息，也超出了 Rust 自身的保证范围。这正是 Verus 能发挥作用的地方。

<figure>
  <img loading="lazy" src="https://cdn.amazon.science/05/ce/e48c2a0b4372889838ed019562f3/verus-16x9.gif" alt="演示数组越界访问的动画。" width="1200" height="675">
  <figcaption>数组越界访问是一种危险的错误，可能带来难以预料的后果。正确的程序应当避免这种访问。</figcaption>
</figure>

## 什么是 Verus？ {#what-is-verus}

[Verus](https://github.com/verus-lang/verus) 是一款面向 Rust 的开源自动化程序验证器。验证器读入一份用数学语言精确描述预期行为的规约，再检查代码在所有可能的输入下是否都符合规约。

以二分查找为例。假设你实现了一个优化过的算法，用于在有序数组中查找目标值。你可以在规约中要求，代码成功返回下标时，该下标对应的元素必须等于目标值。验证器会检查这一要求对所有可能的输入数组和目标值是否都成立。

传统测试通常只选几个具体数组来运行，因此可能遗漏边界情况。如果目标值恰好在数组末尾，或者根本不在数组里，程序会怎么处理？

程序验证的关键是构造一份数学*证明*，说明代码符合规约。Verus 这类*自动化*验证器会处理构造证明的大量细节，开发者负责提供整体思路，例如搭好归纳证明的框架，或给出循环不变式。如今，AI 往往也能承担这部分工作，下文会谈到这一点。

我们很荣幸成为 Rust 基金会的创始成员之一。Amazon 的许多项目都在使用 Rust，包括为 AWS Lambda 和 AWS Fargate 提供底层支持的 [Firecracker](https://www.amazon.science/tag/firecracker)、我们的无服务器分布式 SQL 数据库，以及 [Nitro 隔离引擎](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation)。在 AWS，Nitro 虚拟机监控器管理虚拟机的分配，Nitro 隔离引擎则保障这些虚拟机彼此隔离。

Amazon 重视 Rust，也在[自动推理领域积累了十多年经验](https://aws.amazon.com/blogs/security/an-unexpected-discovery-automated-reasoning-often-makes-systems-more-efficient-and-easier-to-maintain/)。在这样的背景下，采用 Verus 为我们的 Rust 代码提供更强的保证也就顺理成章。我们已用 Verus 证明了 Nitro 隔离引擎所用的一些关键原语，以及 Amazon 内部若干关键基础设施组件的正确性。后续文章会详细介绍这些应用，本文先介绍如何用 Verus 验证 Rust 代码。

## 用 Verus 验证 Rust 代码 {#verifying-rust-code-with-verus}

Rust 开发者可以直接在现有 Rust 源文件中补写规约和证明。仍以二分查找为例，下图展示了用 Rust 注解为已有查找函数编写的 Verus 规约。

<figure>
  <img loading="lazy" src="https://cdn.amazon.science/a6/36/f5a1934946e1880d198d14fd8605/verus-spec.png" alt="二分查找的 Verus 规约。输入数组必须有序。返回 Some 时，下标在数组范围内且对应元素等于目标值。返回 None 时，所有元素都不等于目标值。" width="1200" height="473">
  <figcaption>用 Rust 注解为查找函数实现编写 Verus 规约。</figcaption>
</figure>

*前置条件*用 `requires` 声明，规定函数执行前必须满足的要求。二分查找要求输入数组有序。*后置条件*用 `ensures` 声明，规定函数执行结束时必须满足的要求。如果函数返回 `Some(index)`，`index` 就必须是有效的数组下标，且该位置的元素必须等于目标值。

规约还要求，如果函数返回 `None`，目标值就必须*不在*数组中。少了这一条，始终返回 `None` 的实现也能通过验证。普通 Rust 编译器会忽略这些 Verus 注解，因此带注解的代码既能用于经过验证的项目，也能用于未经验证的项目，包括通过 Rust 构建工具 Cargo 构建的项目。

这个例子体现了 Verus 有别于许多其他 Rust 验证工具的一项设计。*开发者*可以直接在源代码中用类似 Rust 的语法编写规约和证明。证明失败时，Verus 会像 Rust 编译器一样报告错误并标出相关代码位置。这有助于让证明与代码保持同步，也省去了为写规约和证明而另学一门语言、一套工具的时间。最熟悉代码的编写者也可以直接参与证明。

Verus 同时追求更高的自动化程度和更快的验证速度。它借助多种*求解器*自动处理程序和规约产生的证明义务。实际开发时，通常不到一秒就能收到代码和证明的检查结果。这足以支持交互式开发，例如让 VS Code 用红色波浪线标出问题。

一些早期的自动化验证器验证一个函数所需的时间，已经足够 Verus 验证包含数千行代码和证明的复杂项目。自动化和快速反馈既方便开发者，也能减轻 AI 智能体编写证明的负担。验证器自动完成的工作越多，智能体就能越快地修改并重新检查证明。

Rust 的类型系统提供了很强的安全保证，但有时也会限制开发者编写高性能代码。因此，Rust 允许开发者用 `unsafe` 显式标记这类代码。Rust 对安全代码的要求依然适用，编译器把满足这些要求的责任交给了开发者。借助 Verus，开发者可以用数学证明验证 `unsafe` Rust 代码的安全性，重新获得经机器检查的安全保证。

Rust 还以“无畏并发”著称。编写至少有一部分时间会并行执行的程序时，Rust 的类型系统能防止许多在其他语言中可能出现的错误。在此基础上，Verus 还能帮助开发者证明并发代码符合预期行为。

例如，并发程序常用*锁*，让某个线程独占它正在操作的数据。开发者可以在 Verus 中为锁指定一个*不变式*，例如锁保护的值必须是偶数。线程获取锁时拿到的值满足这个条件，释放锁前则必须证明条件依然成立。Verus 也支持证明锁本身实现正确。这对 Nitro 隔离引擎这类依靠复杂的自定义加锁方案实现高性能的程序尤其重要。

和其他程序验证器一样，Verus 给出的保证也有前提。Verus 本身、描述预期行为的“顶层”规约、关于底层运行环境（例如 Rust 标准库）的假设，以及将源代码编译成可执行程序的工具链，都必须正确。后续文章会详细介绍我们如何提高这些组成部分的可信度。

## 开源生态中的 Verus {#verus-in-the-open-source-ecosystem}

除了 Amazon，许多开源项目也用 Verus 证明了各自关心的性质，下面是几个例子：

- [Vest](https://github.com/secure-foundations/vest) 根据二进制数据格式描述自动生成解析和序列化该格式的 Rust 代码，并同步生成用 Verus 编写的正确性与安全性证明。
- [Verdict](https://github.com/secure-foundations/verdict) 面向 X.509 公钥密码标准提供可证明正确且安全的证书验证库，并支持自定义验证策略。
- [CapybaraKV 项目](https://github.com/microsoft/verified-storage) 验证了*持久内存日志*的正确性和崩溃安全性。即使系统突然崩溃或断电，日志也能让数据保持符合格式要求的状态。
- [Atmosphere 微内核](https://mars-research.github.io/projects/atmo/) 用 Rust 编写，并用 Verus 验证其正确性。微内核是一种将内核功能精简到最低限度的操作系统设计。
- [Anvil](https://github.com/anvil-verifier/anvil) 证明了 Kubernetes 控制器的正确性和*活性*。Kubernetes 是管理云计算基础设施的开源系统。Anvil 证明，在合理的假设下，这些控制器最终会让系统进入稳定状态。
- [CortenMM](https://dl.acm.org/doi/10.1145/3731569.3764836) 内存管理系统采用新的事务式接口，支持可扩展的加锁协议，其并发代码已通过 Verus 验证正确性。

Verus 是一个免费的开源项目，由来自不同机构的学界和业界研究人员共同开发。
