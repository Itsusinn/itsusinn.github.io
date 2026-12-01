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

Verus 是一款程序验证器，能够根据描述代码功能的数学规约自动检查代码，为软件项目提供更强的安全保证。

<!-- more -->

**要点**

- Verus 是面向 Rust 的开源自动化程序验证器。它按形式化的数学规约检查代码在所有输入下的行为，能发现传统测试可能遗漏的边界情况。
- 开发者可以用类似 Rust 的语法直接在源代码里写前置条件和后置条件，通常不到一秒就能得到反馈。AI 智能体也可以协助生成证明。
- Verus 支持对 Rust 的 `unsafe` 代码块以及采用自定义加锁方案的并发代码进行数学验证，让 AWS Nitro 隔离引擎这类对性能要求很高的实现重新获得由机器检查的安全保证。
- Amazon 用 Verus 证明关键基础设施中一些核心原语的正确性。采用 Verus 的开源项目还包括证书验证库、数据格式解析器以及 Kubernetes 控制器等分布式系统组件。

许多开源项目和工业界的软件项目都在采用 Rust，[Amazon](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) 也有[一些这样的项目](https://www.amazon.science/blog/how-prime-video-updates-its-app-for-more-than-8-000-device-types)。Rust 的性能和灵活性与 C 相近，其类型系统还能自动防止多种缺陷和安全漏洞。因此，用 Rust 写出的代码既快，通常也更可靠、更安全。

代码要真正做到正确和安全，还需要更多保证。比如，在 C 中访问数组边界之外的内存是一种危险的错误，后果难以预料。在 Rust 中，数组越界会使程序停止，因此安全得多。一个正确的程序则从一开始就不会越界。同样，程序能否算出你预期的结果、能否守住它接触到的秘密，也超出了 Rust 自身能保证的范围。这就是 Verus 的用武之地。

<figure>
  <img loading="lazy" src="https://cdn.amazon.science/05/ce/e48c2a0b4372889838ed019562f3/verus-16x9.gif" alt="演示数组越界访问的动画。" width="1200" height="675">
  <figcaption>数组越界访问是一种危险的错误，可能带来难以预料的后果。正确的程序应当避免这种访问。</figcaption>
</figure>

## 什么是 Verus？ {#what-is-verus}

[Verus](https://github.com/verus-lang/verus) 是一款用于 Rust 的开源自动化程序验证器。程序验证器接收一份用数学语言精确描述代码预期行为的规约，再由机器检查这段代码对所有可能的输入是否都符合规约。

例如，你可能实现了一个优化过的二分查找算法，用于在有序数组中查找某个值。规约可以要求，代码成功返回下标时，该下标对应的数组元素必须等于目标值。验证器会检查，这条规约对所有可能的输入数组和目标值是否都成立。

传统测试通常会选几个具体数组来运行，可能遗漏边界情况。比如，目标值恰好是数组中的最后一个元素，或者数组里根本没有这个值时，程序会怎样？程序验证的重要一步，就是构造一份数学*证明*，说明代码符合规约。在 Verus 这样的*自动化*程序验证器中，工具会自动处理构造证明时的许多繁琐细节，开发者则给出高层指引，比如搭好归纳证明的框架，或提供循环不变式。如今，AI 往往也能把这些需要高层指引的步骤自动化，下文会谈到这一点。

我们很荣幸成为 Rust 基金会的创始成员之一。Amazon 在不少项目中广泛使用 Rust，包括为 AWS Lambda 和 AWS Fargate 提供底层支持的 [Firecracker](https://www.amazon.science/tag/firecracker)、我们的无服务器分布式 SQL 数据库，以及 [Nitro 隔离引擎](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation)。Nitro 虚拟机监控器负责管理 AWS 虚拟机的分配，Nitro 隔离引擎则为它落实虚拟机隔离。Amazon 重视 Rust，也在[自动推理领域积累了十多年的经验](https://aws.amazon.com/blogs/security/an-unexpected-discovery-automated-reasoning-often-makes-systems-more-efficient-and-easier-to-maintain/)，因此我们很自然地采用 Verus，为自己编写的 Rust 代码提供更强的保证。我们已经用 Verus 证明了 Nitro 隔离引擎所用的一些关键原语，以及 Amazon 内部若干关键基础设施组件的正确性。后续文章会详细介绍这些应用。这篇先讲讲用 Verus 验证 Rust 代码具体是怎么回事。

## 用 Verus 验证 Rust 代码 {#verifying-rust-code-with-verus}

Rust 开发者可以在现有 Rust 源文件中直接补写规约和证明。继续以二分查找为例，下图给出了用 Rust 注解写成的一份 Verus 规约，对应已有的查找函数实现。

<figure>
  <img loading="lazy" src="https://cdn.amazon.science/a6/36/f5a1934946e1880d198d14fd8605/verus-spec.png" alt="二分查找的 Verus 规约。输入数组必须有序。返回 Some 时，下标在数组范围内且对应元素等于目标值。返回 None 时，所有元素都不等于目标值。" width="1200" height="473">
  <figcaption>用 Rust 注解为查找函数的 Rust 实现编写 Verus 规约。</figcaption>
</figure>

*前置条件*用 `requires` 表示，规定函数执行前必须满足哪些条件。这里实现的是二分查找，因此要求数组有序。*后置条件*用 `ensures` 表示，规定函数执行后必须满足哪些条件。这里，如果函数返回 `Some(index)`，那么 `index` 必须在数组范围内，而且该下标对应的元素必须等于我们要找的值。

同样重要的是，如果函数返回 `None`，规约要求目标值*不在*数组里。漏掉这条，一个总是返回 `None` 的实现也能满足规约！普通 Rust 编译器会忽略这些 Verus 注解，因此加了注解的代码既可供经过验证的项目使用，也可供未经验证的项目使用，包括用 Rust 构建工具 Cargo 构建的项目。

这个例子也展示了 Verus 有别于许多其他 Rust 验证方案的一项设计。*开发者*用类似 Rust 的语法，在自己的源代码中编写规约和证明。如果证明失败，他们会看到指向源代码的 Rust 风格报错。这样可以让证明与实际代码保持同步，也省去了为编写规约和证明而另学一门语言和一套工具的功夫。编写代码的人通常最了解它，也能直接参与证明代码正确的过程。

Verus 也着重提高自动化程度和验证速度。它使用多种*求解器*来解决从程序和规约中生成的证明义务。实际使用时，开发者通常不到一秒就能得到关于代码和证明的反馈。这足以支持交互式开发，例如在 VS Code 里用红色波浪线标出问题。

在项目层面，Verus 可以在一些早期自动化程序验证器验证单个函数所需的时间内，验证包含数千行代码和证明的复杂项目。这种自动化能力和快速反馈既方便开发者，也有助于 AI 智能体编写 Verus 证明。工具越能自动完成验证工作，智能体需要处理的内容就越少，迭代证明也就越快。

Rust 的类型系统提供了很强的安全保证，但有时也会妨碍开发者写出高性能代码。因此，Rust 允许开发者用 `unsafe` 显式标记代码。这些代码仍须遵守 Rust 对安全代码的要求，只是编译器把满足这些要求的责任交给了开发者。借助 Verus，开发者可以用数学证明确认 `unsafe` Rust 代码的安全性，重新获得由机器检查的安全保证。

Rust 的另一项著名特性是「无畏并发」。在编写并发代码时，也就是编写至少有一部分时间会并行执行的程序时，Rust 的类型系统能防止许多在其他编程语言里可能犯的错误。Verus 在这层安全保证之上，让开发者也能证明并发代码符合预期行为。

例如，并发执行通常会用到*锁*，让一个线程独占访问它正在操作的数据。Verus 允许开发者为锁指定一个*不变式*。任何线程获取这把锁时，都会得到一个满足该不变式的值，例如这个值始终是偶数。释放锁之前，线程必须证明锁所保护的值仍满足这个条件。Verus 还支持证明锁的实现本身是正确的。这对 Nitro 隔离引擎一类的程序尤为重要，因为它们依靠复杂的自定义加锁方案来获得高性能。

与所有程序验证器一样，Verus 的保证依赖若干组成部分的正确性，包括 Verus 本身、描述程序预期行为的「顶层」规约、对底层运行环境（如 Rust 标准库）所作的假设，以及把源代码转换成可执行程序的编译工具链。后续文章会详细介绍我们如何提高对这些部分的信心。

## 开源生态中的 Verus {#verus-in-the-open-source-ecosystem}

除了 Amazon 的应用，许多开源项目也用 Verus 证明了各自关心的性质。下面是几个例子。

- [Vest](https://github.com/secure-foundations/vest) 接收一份二进制数据格式描述，自动生成用来解析和序列化这种格式的 Rust 代码，同时生成用 Verus 编写的正确性和安全性证明。
- [Verdict](https://github.com/secure-foundations/verdict) 为 X.509 公钥密码标准提供一个可证明正确且安全的证书验证库，支持用户自定义验证策略。
- [CapybaraKV 项目](https://github.com/microsoft/verified-storage) 验证了*持久内存日志*的正确性和崩溃安全性。即使系统突然崩溃或断电，日志也能让数据保持在结构合法的状态。
- [Atmosphere 微内核](https://mars-research.github.io/projects/atmo/) 用 Rust 实现，并用 Verus 验证正确性。微内核是一种把内核功能减到最少的操作系统设计。
- [Anvil](https://github.com/anvil-verifier/anvil) 证明了 Kubernetes 控制器的正确性和*活性*。Kubernetes 是一个用于管理云计算基础设施的开源系统。Anvil 证明，在合理的假设下，这些控制器最终会让系统进入稳定状态。
- [CortenMM](https://dl.acm.org/doi/10.1145/3731569.3764836) 内存管理系统采用一种新的事务式接口，支持可扩展的加锁协议。它的并发代码已用 Verus 验证正确性。

Verus 本身是一个免费、开源的项目，由分布在各地的学界和产业界研究人员共同开发。
