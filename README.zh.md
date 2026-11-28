# 受 George Hotz 启发的编码技能与复杂度闸门

> 面向 AI 编码智能体的**可执行复杂度闸门**与**量测优先、先删后加的审查工作流** —— 提炼自 George Hotz（`geohot`）在 [`tinygrad`](https://github.com/tinygrad/tinygrad) 与 [`custom_mec_public`](https://github.com/tinygrad/custom_mec_public) 中的真实工程做法，而不只是演讲金句。
>
> 适用于 **Claude Code**、**Codex**、**Cursor** 以及所有兼容 Agent Skills 规范的工具。

[English](./README.md) | 简体中文

**非官方。** 与 George Hotz、tinygrad、comma.ai 均无隶属关系，未经其授权或背书。

---

## 为什么纯口号式指南无效（来自 `tinygrad` 的直接证据）

只在 prompt 里告诉智能体「保持简洁」「别过度抽象」，几乎无法改变它的默认行为。George Hotz 本人在 `tinygrad/AGENTS.md` 就亲自验证过：

- **2025-05-20（`9389edf`）：** 写过一版哲学式 `AGENTS.md`（*"focused on beauty and minimalism. Every line must earn its keep... 10 lines can have the impact of 1000"*）。
- **2026-02-14（`e8bd432`）：** 他把那份哲学版 `AGENTS.md` **整份删除**。
- **2026-07-08（`fdffc6c`）至今：** 重建后的 `tinygrad/AGENTS.md` 只剩 6 行具体命令（`pytest -n12`、`mypy`、`ruff`）、一个调试文档入口（`tinygrad/viz/README.md`）和两条真实环境踩坑禁令 —— 零哲学口号。
- 而 [`tinygrad/custom_mec_public`](https://github.com/tinygrad/custom_mec_public) 甚至**完全没有 `AGENTS.md`**。

在这两个仓库里真正让极简原则生效的，是**机械化闸门 + 快速可观测反馈回路**：

| 原则 | `tinygrad` / `custom_mec_public` 的真实落地方式 |
|---|---|
| 复杂度与行数预算 | [`sz.py`](https://github.com/tinygrad/tinygrad/blob/master/sz.py) + CI 硬上限 `MAX_LINE_COUNT` + 每 PR 自动评论的 [`szdiff.yml`](https://github.com/tinygrad/tinygrad/blob/master/.github/workflows/szdiff.yml)；`custom_mec` 的 [`fw/derive_runs.py`](https://github.com/tinygrad/custom_mec_public/blob/master/fw/derive_runs.py)（超过 `DERIVE_BUDGET` 直接构建失败）。 |
| 窄接口与纯度边界 | [`slopkernels/test/test_slopkernels.py`](https://github.com/tinygrad/tinygrad/blob/master/slopkernels/test/test_slopkernels.py) 中的 `test_narrow_api_and_purity_boundary` 直接 `ast.parse` 锁死 `__all__`、禁止跨层 import、并验证唯一调用点。 |
| 实证观测，拒绝猜测 | [`tinygrad/viz/README.md`](https://github.com/tinygrad/tinygrad/blob/master/tinygrad/viz/README.md)（`VIZ=1`、`viz.cli --json`、`DEBUG=3..7`）、`process-replay`，以及 `custom_mec` 15 秒跑完的 Unicorn 差分测试（[`test/test_parity.py`](https://github.com/tinygrad/custom_mec_public/blob/master/test/test_parity.py)）加显式 `EXEMPT` 清单。 |
| 极简智能体说明 | 代码风格交给 `ruff`/`mypy`；`AGENTS.md` 只保留最快验证命令、调试工具入口和血泪踩坑禁令。 |

---

## 这个 Skill 实际做什么

[`skills/geohot-guidelines/SKILL.md`](skills/geohot-guidelines/SKILL.md) 不再向每个仓库复制哲学段落，而是提供两条可执行工作流，内置零外部依赖的量测脚本（[`scripts/sz.py`](skills/geohot-guidelines/scripts/sz.py)）与闸门/重构参考（[`references/gates.md`](skills/geohot-guidelines/references/gates.md)、[`references/examples.md`](skills/geohot-guidelines/references/examples.md)）：

1. **Mode A — 搭建工程闸门（Harness Setup）：**
   - 实跑并计时现有测试/类型检查/lint 命令，并用 `sz.py` 建立有效行数、token 密度与宽接口（`>= 5` 参数）基线。
   - 按仓库真实风险挑出缺失的高杠杆闸门落地（行数/体积预算、AST/静态边界测试、带显式 `EXEMPT` 的差分测试、构建期静态不变量检查），并验证违规时确实红灯。
   - 将 `AGENTS.md` / `CLAUDE.md` 瘦身为纯操作事实（验证命令、调试入口、真实踩坑禁令）。
2. **Mode B — 量测优先的先删后加审查与重构（Delete-First Review & Refactor）：**
   - 先跑 `sz.py --diff <base>` 与 `--wide-args 5`，拿数据再看代码。
   - 逐一用 `rg` 查调用方：只有单一调用方且不保护明确不变量的新抽象层直接删或内联；合并重复逻辑时保持原有异常类型与边界语义；修复 `>= 5` 参数的宽边界，禁止用无类型 options/`**kwargs` 包掩耳盗铃。
   - 所有行为宣称必须附实跑命令与观测结果；把重复出现的架构泄漏升级为 Mode A 机械闸门。

---

## 目录结构

```
skills/geohot-guidelines/
  SKILL.md                 # 两条可执行工作流 + 强制输出契约
  scripts/sz.py            # 零依赖有效行数、token 密度、git diff 预算与宽接口扫描器（支持 --json）
  references/gates.md      # 源自 tinygrad 与 custom_mec_public 的 5 种机械闸门模板（含 Python + TS/JS）
  references/examples.md   # 经测试验证语义等价的重构前后对照案例
evals/
  cases.json               # 覆盖 Mode A 与 Mode B 的 3 组基准任务
  run_eval.py              # 零依赖场景生成器、确定性评分器与可插拔 A/B 对比运行器
.cursor/rules/
  geohot-guidelines.mdc    # 面向 Cursor 的精简操作型检查规则
.claude-plugin/            # Claude Code 插件与市场清单
.github/workflows/ci.yml   # 在 push 与 PR 上自动执行 unittest 与 sz.py 预算闸门
AGENTS.md                  # 本仓库自身的 4 行操作型 AGENTS.md 活示例
tests/test_repo.py         # 零依赖 unittest，自检 sz.py、链接、清单同步、evals 与示例语义
```

---

## 安装

请安装完整的 `skills/geohot-guidelines/` 目录，确保 `scripts/sz.py` 与 `references/` 与 `SKILL.md` 一同就位。

### Claude Code

在 Claude Code 中直接通过插件命令安装：

```text
/plugin marketplace add frankekn/george-hotz-skills
/plugin install george-hotz-skills@george-hotz-skills
```

或使用 [Skills CLI](https://github.com/vercel-labs/skills) / 本地软链接安装：

```bash
npx skills add frankekn/george-hotz-skills
# 或手动安装：
git clone --depth 1 https://github.com/frankekn/george-hotz-skills.git ~/.local/share/george-hotz-skills
mkdir -p ~/.claude/skills
ln -s ~/.local/share/george-hotz-skills/skills/geohot-guidelines ~/.claude/skills/geohot-guidelines
```

### Codex / Agent Skills

```bash
npx skills add frankekn/george-hotz-skills
```

或将 `skills/geohot-guidelines/` 软链接/复制到 `~/.agents/skills/geohot-guidelines`（或 `~/.codex/skills/geohot-guidelines`）。

### Cursor

- **Skill（推荐）：** 运行 `npx skills add frankekn/george-hotz-skills`，或将 `skills/geohot-guidelines/` 软链接到 `~/.cursor/skills/geohot-guidelines`。
- **项目规则：** 将 [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) 复制到目标项目的 `.cursor/rules/`。

### 独立运行 `sz.py` CLI

```bash
# 统计有效代码行数、token 密度与 >=5 参数函数（加 --json 输出结构化 JSON）
python3 skills/geohot-guidelines/scripts/sz.py --root src --wide-args 5 --json

# 在 CI 中强制行数硬上限
python3 skills/geohot-guidelines/scripts/sz.py --root src --max-lines 2500

# 对比 main 分支的有效行数 diff（若净增长 > 0 则失败）
python3 skills/geohot-guidelines/scripts/sz.py --root src --diff main --wide-args 5 --max-diff 0
```

支持 `.py`、`.c`、`.h`、`.cc`、`.cpp`、`.hpp`、`.js`、`.jsx`、`.ts`、`.tsx`、`.mjs`、`.cjs`、`.go`、`.rs`，无任何第三方依赖。

---

## 验证与 A/B 基准评测

本仓库在本地与 [`.github/workflows/ci.yml`](.github/workflows/ci.yml) 中用自身规则约束自己：

```bash
python3 -m unittest discover -s tests -v
python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5
```

使用任意本地编码智能体 CLI 跑 A/B 行为对比（无 skill 基线 vs 加载 skill）：

```bash
# 查看基准任务或导出干净的临时测试仓库
python3 evals/run_eval.py --list
python3 evals/run_eval.py --materialize ~/.local/state/geohot-eval-fixtures

# 接入任意 CLI 智能体跑隔离 A/B 对比（自动替换 {prompt_file} 与 {cwd}）
python3 evals/run_eval.py --runner 'codex exec --ephemeral --ignore-user-config --ignore-rules -c features.hooks=false -c project_doc_max_bytes=0 -s workspace-write -C {cwd} - < {prompt_file}'
```

---

## 致谢与出处

基于 George Hotz 与 tinygrad 贡献者的公开代码及访谈：

- [`tinygrad/tinygrad`](https://github.com/tinygrad/tinygrad)（`AGENTS.md` 提交历史、`sz.py`、`.github/workflows/szdiff.yml`、`slopkernels/test/test_slopkernels.py`、`tinygrad/viz/README.md`）
- [`tinygrad/custom_mec_public`](https://github.com/tinygrad/custom_mec_public)（`fw/derive_runs.py`、`test/test_parity.py`、`docs/STATUS.md`、`docs/EMULATOR.md`）
- [Commoditizing the Petaflop — George Hotz, Latent Space](https://www.latent.space/p/geohot)
- [George Hotz — Lex Fridman Podcast #387（文字稿）](https://lexfridman.com/george-hotz-3-transcript/)

## 开源协议

MIT —— 见 [LICENSE](LICENSE)。
