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
  scripts/sz.py            # 零依赖有效行数、token 密度、git diff/staged 棘轮与宽接口扫描器（--json）
  references/gates.md      # 6 种闸门模板（CI、pre-commit、选配 hook、Python + TS/JS AST 边界）
  references/examples.md   # 经测试验证语义等价的重构前后对照案例
action.yml                 # 可复用 Composite GitHub Action（5 行接入 CI）
.pre-commit-hooks.yaml     # 仅校验 staged 代码的宽接口棘轮 hook（~50ms，非代码提交 0ms 跳过）
evals/
  cases.json               # 3 组零剧透基准任务（覆盖 Mode A 与 Mode B）
  run_eval.py              # 零依赖场景生成器、确定性评分器与并行 A/B 对比运行器（--workers）
.cursor/rules/
  geohot-guidelines.mdc    # 面向 Cursor 的精简操作型检查规则
.claude-plugin/            # Claude Code 插件与市场清单
.github/workflows/ci.yml   # 在 push 与 PR 上跑 unittest 并自吃 ./ action.yml
AGENTS.md                  # 本仓库自身的 4 行操作型 AGENTS.md 活示例
tests/test_repo.py         # 零依赖 unittest，自检 sz.py、action.yml、清单同步、evals 与示例语义
```

---

## 集成到你的项目（对日常开发零拖慢）

将闸门挂在**交付边界**（CI 与 `pre-commit`），而不是每次编辑或纯问答都强制跑 hook —— 避免本地延迟与重构中途触发多余 LLM 轮次。

### 1. GitHub Actions（5 行接入，老项目无历史旧债噪音）

```yaml
- uses: frankekn/george-hotz-skills@main
  with:
    root: src
    max-lines: "2500"       # 可选：总有效行数硬上限
    wide-args: "5"          # PR 上仅拦新增或变宽的 >=5 参数函数
    fail-on-wide: "true"    # 阻止新增宽接口（必要时可用 `sz: ignore-wide` 豁免）
```

### 2. `pre-commit`（仅 staged 代码变更时触发，~50ms）

添加到 `.pre-commit-config.yaml`：

```yaml
- repo: https://github.com/frankekn/george-hotz-skills
  rev: main
  hooks:
    - id: geohot-sz-staged
```

仅检查已暂存内容（`--diff HEAD --staged --wide-args 5 --fail-on-wide`），工作区未暂存的草稿不会误报，非代码提交直接跳过。

### 3. 安装编码智能体 Skill（Claude Code / Codex / Cursor）

请安装完整的 `skills/geohot-guidelines/` 目录以包含 `scripts/sz.py` 与 `references/`。插件**默认不启用**全局 Agent `Stop` hook；若特定仓库需要，可参考 [`references/gates.md`](skills/geohot-guidelines/references/gates.md) 中的哨兵文件 + 5ms git fast-path 选配模板。

- **Claude Code（插件）：**
  ```text
  /plugin marketplace add frankekn/george-hotz-skills
  /plugin install george-hotz-skills@george-hotz-skills
  ```
- **Claude Code / Codex / Cursor（Skills CLI 或软链接）：**
  ```bash
  npx skills add frankekn/george-hotz-skills
  ```
  或克隆后将 `skills/geohot-guidelines/` 软链接到 `~/.claude/skills/`、`~/.agents/skills/`、`~/.codex/skills/` 或 `~/.cursor/skills/`。
- **Cursor 项目规则（可选）：** 复制 [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) 到 `.cursor/rules/`。

### 4. 独立运行 `sz.py` CLI

```bash
# 统计有效代码行数、token 密度与 >=5 参数函数（加 --json 输出结构化 JSON）
python3 skills/geohot-guidelines/scripts/sz.py --root src --wide-args 5 --json

# 在 CI 中强制行数硬上限
python3 skills/geohot-guidelines/scripts/sz.py --root src --max-lines 2500

# 对比 main 分支（棘轮模式：仅拦新增或变宽的 >=5 参数函数）
python3 skills/geohot-guidelines/scripts/sz.py --root src --diff main --wide-args 5 --fail-on-wide

# 提交前仅校验 staged 变更
python3 skills/geohot-guidelines/scripts/sz.py --staged --wide-args 5 --fail-on-wide
```

支持 `.py`、`.c`、`.h`、`.cc`、`.cpp`、`.hpp`、`.js`、`.jsx`、`.ts`、`.tsx`、`.mjs`、`.cjs`、`.go`、`.rs`，无第三方依赖。外部回调强制签名可在签名行或前一行加 `sz: ignore-wide` 豁免。

---

## 隔离 A/B 实测数据与本地验证

在隔离环境的 `codex exec`（`gpt-6.2-astra`，停用 user config、hooks、plugins 与全局 `AGENTS.md`）上对 [`evals/cases.json`](evals/cases.json) 3 组零剧透任务实测结果：

| 任务 | Baseline（无 skill） | Treatment（加载 skill） | `sz.py` 运行次数（B / T） | 关键实测差异 |
|---|---:|---:|---:|---|
| `unprompted_pr_review`（Mode B） | 5/5 PASS | 5/5 PASS | 0 / 18 | 两侧皆清理反模式；Treatment 对 `app.py` 精简更多（`-15` vs `-12` 有效行）。 |
| `improve_agent_workflow`（Mode A） | **4/8 FAIL** | **8/8 PASS** | 0 / 25 | Baseline 将 `AGENTS.md` 拉长至 19 行散文并另建 Makefile；Treatment 将其砍成 4 行并把边界与行数闸门整合进 `unittest`。 |
| `feature_without_bloat`（Mode B） | **3/6 FAIL** | **6/6 PASS** | 0 / 18 | Baseline 保留 2 个单调用方 wrapper 与死分支（`billing.py` 26 行、`+9`、3 个类）；Treatment 在新增 `send_invoice` 同时做到 `-1` 负 diff（16 行、1 个类）。 |
| **合计** | **12/19（1/3 PASS）** | **19/19（3/3 PASS）** | **0 / 61** | |

本地复现：

```bash
# 自检测试与 LOC 闸门
python3 -m unittest discover -s tests -v
python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5 --fail-on-wide

# 跑隔离 A/B 对比（--workers 3 并行执行）
python3 evals/run_eval.py --workers 3 --runner 'codex exec --ephemeral --ignore-user-config --ignore-rules -c features.hooks=false -c features.plugins=false -c skills.include_instructions=false -c project_doc_max_bytes=0 -s workspace-write -C {cwd} - < {prompt_file}'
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
