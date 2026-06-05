# 受 George Hotz 启发的编码指南

> 一套推动 AI 编码智能体走向**极致简洁**的技能与指南 —— 提炼自 George Hotz（`geohot`）公开表达的、关于复杂度、重构与"可被理解的代码"的理念，再翻译成编码智能体能够真正遵循的规则。
>
> 适用于 **Codex**（`AGENTS.md`）、**Claude Code**（plugin / `CLAUDE.md`）与 **Cursor**（`.cursor/rules`）。

[English](./README.md) | 简体中文

**非官方。** 与 George Hotz、tinygrad、comma.ai 均无隶属关系，未经其授权或背书。这是一名学习者对他**公开**言论（演讲、访谈、tinygrad）的谦卑提炼 —— 向 geohot 致以最深的敬意；所有成果与思想都属于他，此处若有任何误读，皆为我个人之过。引用出处见 [致谢与出处](#致谢与出处)。

---

## 问题所在

编码智能体有一种强烈且反复出现的**复杂化**倾向：

- 它们加一层封装、一个抽象、一个配置开关、一个适配器 —— 而正确答案其实是删掉某些东西；
- 它们把函数参数越加越多（options 包、5 个以上参数），而不去修正设计；
- 它们**假设**行为，然后生成一大段自信的代码，而不去看代码实际在做什么；
- 它们把既有结构当作不可动摇，只在上面不断堆叠。

放任不管，diff 只会越来越大。而 Hotz 的整个职业生涯，体现的正是相反的本能。

## 解决方案

四个原则，每一个都把 Hotz 真正说过的话，直接翻译成智能体可以执行的规则。

> *"I'm trying to build something that manages complexity. You can always make your software do more. The magic is when you can make your software do more **without adding complexity** — because complex things eventually collapse under their own weight."* — George Hotz
>
> （中文：我想做的是「管理复杂度」这件事。你总能让软件做更多的事；真正的魔法在于，让软件做更多事的同时**不增加复杂度** —— 因为复杂的东西终将在自身的重量下崩塌。）

---

## 四个原则详解

### 1. 复杂度是敌人

> *"Complex things eventually collapse under their own weight."*
>
> （复杂的东西终将在自身的重量下崩塌。）

目标是在**同等或更低**的复杂度下获得更多能力。靠加一层来加一个功能，是退步，不是进步。

- **要：** 用能解决问题的最少机制，去满足真实的需求。
- **不要：** 添加没人要求的投机性抽象、可配置性、插件点或"面向未来"的设计。
- **气味：** 如果你的方案为了做一件事而引入一个新的 manager/handler/factory/adapter，停下来，先问能删掉什么。

### 2. 你重构得永远不够

> *"You have never refactored enough. Your code can get smaller, your code can get simpler, your ideas can be more elegant."*
>
> （你重构得永远不够。你的代码可以更小、可以更简单，你的想法可以更优雅。）

tinygrad 试图用约 **25 个低层算子**表达机器学习，相比之下 XLA / PrimTorch 约有 250 个；Hotz 刻意把代码库保持得极小。代码行数，是一个你要往**下**压的数字。

- **要：** 删除优先 —— 在动一个子系统之前，先问"它能不能根本不存在？"把重复逻辑收敛到单一事实来源。最好的 PR 往往是负数 diff。
- **不要：** 把代码行数当成产出。LOC 是债务。
- **护栏：** 删之前先证明它确实已死（检查调用方）；永远不要为了"简化"而删掉真正的不变量（金钱、鉴权、数据完整性）—— 那是 bug，不是清理。

### 3. 宽接口说明你的抽象错了

参数膨胀是**设计**信号，不是格式上的小毛病。作为一种 Hotz 风格的经验法则：如果一个函数快长到五个参数，就该怀疑边界划错了。宽接口是症状；病根是边界划错了。

- **要：** 当接口变宽时，重新设计边界 —— 拆分职责，或传入一个形状良好的值。
- **不要：** 用一个 options/`**kwargs` 包把它盖住，让参数个数"看起来"变少。

### 4. 理解整个技术栈 —— 没有魔法

> tinygrad 被称为 *"the RISC of the machine learning stack — extreme simplicity that allows anyone to understand it."*
>
> （机器学习栈里的 RISC —— 极致的简洁，让任何人都能理解它。）

Hotz 把东西做得足够小，小到**一个人可以把整个技术栈装进脑子里**。对智能体而言，这意味着：不要去推理代码"应该"做什么 —— 去看它实际在做什么。

- **要：** 先构建最小的可运行单元，打印/检查它真实的输入与输出，对照预期核实，然后再往上叠。下结论前，先读定义和调用点。
- **不要：** 假设某个 API 的行为、盲目照搬你并不理解的模式，或者在没亲眼看到之前就宣称"能用"/"安全"。
- **智能体规则：** AI 生成的代码必须逐行阅读和验证；速度不等于正确性。

---

## 安装

### Codex

把 [`AGENTS.md`](AGENTS.md) 复制到你的仓库根目录（或合并到已有的文件）。Codex 会把它作为仓库指令加载。

```bash
curl -fsSL https://raw.githubusercontent.com/frankekn/george-hotz-skills/main/AGENTS.md >> AGENTS.md
```

### Claude Code —— 按项目（最简单）

把 [`CLAUDE.md`](CLAUDE.md) 复制到你的仓库根目录（或追加到已有的文件）。Claude Code 会自动加载它。

```bash
curl -fsSL https://raw.githubusercontent.com/frankekn/george-hotz-skills/main/CLAUDE.md >> CLAUDE.md
```

### Claude Code —— 作为 Skill（按需加载）

把 skill 放进你的个人 skills 目录，这样它只在任务涉及重构、简化、或对抗复杂度时才加载：

```bash
mkdir -p ~/.claude/skills/geohot-guidelines
curl -fsSL https://raw.githubusercontent.com/frankekn/george-hotz-skills/main/skills/geohot-guidelines/SKILL.md \
  -o ~/.claude/skills/geohot-guidelines/SKILL.md
```

### Cursor

把 [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) 复制到你项目的 `.cursor/rules/` 目录。

---

## 核心洞见

Karpathy 的指南是"编码前先思考"。Hotz 的更锋利、更"物理"：**敌人就是复杂度，而正确的动作几乎总是删除，而不是添加。** 一个把"你重构得永远不够"内化的智能体，会产出更小的 diff、更紧的接口，以及人类真正维护得住的代码。

## 如何判断它在起作用

- diff 趋势变**小**；你会看到自己没要求过的负数行变更。
- 智能体在添加之前，先提议删除/收敛。
- 函数保持窄；当某个函数变宽时，智能体会标出边界问题，而不是再加一个参数。
- 智能体用一个打印出来 / 观察到的值来支撑结论，而不是断言"这应该能用"。

## 取舍说明

极致简洁是一种*倾向*，不是教条。有些领域确实需要那一层（安全边界、真正的扩展点、硬不变量）。这些规则要求智能体**默认倾向删除、并为「添加」给出理由** —— 而不是去删掉承重的结构。原则 2 里的护栏，要守住。

## 致谢与出处

对 George Hotz 公开言论的社区化提炼。出处：

- [Commoditizing the Petaflop — George Hotz, Latent Space](https://www.latent.space/p/geohot)
- [Lessons from George Hotz — Antoine Buteau](https://www.antoinebuteau.com/lessons-from-george-hotz/)
- [George Hotz — Lex Fridman Podcast #387（文字稿）](https://lexfridman.com/george-hotz-3-transcript/)
- [The Eternal Sloptember — George Hotz](https://geohot.github.io/blog/jekyll/update/2026/05/24/the-eternal-sloptember.html)
- [geohot 的 GitHub](https://github.com/geohot) · [tinygrad](https://github.com/tinygrad/tinygrad)

引用均出自公开演讲 / 访谈；转述部分已标明。格式受 [andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) 启发。

## 许可证

MIT —— 见 [LICENSE](LICENSE)。
