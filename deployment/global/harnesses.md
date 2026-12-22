# Harness commands

Deployed to `~/.agents/harnesses.md` by copy from
`deployment/global/harnesses.md`. Only harnesses listed here may be
launched; a CLI on `PATH` is not permission. Dispatch procedure (isolation,
read-only classes, brief delivery, quorum) is in the `agent-execution` skill's
`references/external-harnesses.md`.

Role to model, effort, and fallbacks are not listed here. They come only from
live OMP config: `omp config get modelRoles --json` and
`omp config get retry.fallbackChains --json`. Use the IDs below only to
translate a configured OMP selector into the CLI form a harness expects.

Use the documented command directly. Only after an actual command failure may
reactive diagnosis use `command -v` and the installed `--help` output to tell a
missing binary from flag drift.

## Model identifiers

| OMP selector | External harness | CLI model ID |
|---|---|---|
| `anthropic/claude-fable-5-2` | `claude` | `claude-fable-5-2` |
| `anthropic/claude-opus-5-6` | `claude` | `claude-opus-5-6` |
| `anthropic/claude-sonnet-5-6` | `claude` | `claude-sonnet-5-6` |
| `anthropic/claude-haiku-5-5` | `claude` | `claude-haiku-5-5` |
| `openai-codex/gpt-6-astra` | `codex` | `gpt-6-astra` |
| `openai-codex/gpt-6.3-astra` | `codex` | `gpt-6.3-astra` |
| `openai-codex/gpt-6.1-sol` | `codex` | `gpt-6.1-sol` |
| `openai-codex/gpt-6.2-sol` | `codex` | `gpt-6.2-sol` |
| `openai-codex/gpt-6-luna` | `codex` | `gpt-6-luna` |

Other harnesses have separate catalogs; stripping a provider prefix does not
make a valid ID. Never copy an OMP effort suffix into a non-OMP CLI model ID.

Only the `codex` and `jcode` CLIs list the GPT models above (checked against
`codex debug models`, `jcode model list`, `omp models ls openai-codex`). Every
other non-OMP harness is unavailable for them: `claude` and `grok` serve only
their own vendor catalogs, `muse` only contributor Muse models, and `pi` lists
GPT models only under `openai`, which is not an `openai-codex` route. An OMP
selector with no row here has no translation; do not derive one from a nearby
ID or from a stripped provider prefix.

## Effort arguments

Pass the effort the live role config names. Non-OMP CLIs do not implement
`auto`; the concrete effort is a fixed approximation. A user-set effort
overrides it.

| Harness | Effort argument | Supported values |
|---|---|---|
| `omp` | `--thinking "$EFFORT"` (a role alias already carries its effort) | `off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `auto` (`auto` only here) |
| `codex` | `-c model_reasoning_effort="$EFFORT"` | `low`, `medium`, `high`, `xhigh`, `max`, `ultra` (`gpt-6-luna`: no `ultra`; `gpt-6.3-astra` also lists `persistent`, which this policy does not select) |
| `claude` | `--effort "$EFFORT"` | `low`, `medium`, `high`, `xhigh`, `max` |
| `muse` | `--reasoning-effort "$EFFORT"` | `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `ultra` |
| `grok` | `--reasoning-effort "$EFFORT"` | `low`, `medium`, `high`, `xhigh` |
| `pi`, `prime-agent` | `--thinking "$EFFORT"` | `off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` |

Select only values the chosen model supports. Non-OMP processes do not inherit
OMP retry or quota settings; an external `omp` does, unless the `--config`
overlay below constrains it.

## Read-only classes

| Classification | Harnesses |
|---|---|
| Hard Read-Only | `codex --sandbox read-only`, `claude --tools Read,Grep,Glob`, `muse --disable-write --disable-shell`, `pi --tools read,...`, `jcode --tools read`, `prime-agent --tools read,...`, `hermes --tools read,search` |
| Soft Read-Only | `grok --permission-mode plan`, `opencode --agent plan`, `goose review`, `aider --chat-mode ask`, `omp` with the neutral launch directory, trusted overlay, and verified read-only tool inventory |

## omp (first-class external harness)

External `omp` is OMP itself invoked headless from another process: same model
catalog, same role names, native `--thinking` (including `auto`, used only when
the user explicitly requests adaptive effort), and the same live local
settings (retry, fallback chains, quota handling). It is separate from `pi`:
never substitute one for the other.

### Model identifiers and role aliases

- `$MODEL` is an OMP selector: a configured `@alias` (for example `@review`,
  `@task`) or a full `provider/model` ID taken from live OMP config.
- `@alias` selectors resolve only when that alias is configured in live OMP
  `modelRoles`. When the alias is absent, use a native subagent; never recall
  a model ID.
- A role alias carries its configured effort: `omp --mode rpc` with
  `--model @plan` reports thinking level `xhigh` and `--model @research`
  reports `high`, matching `omp config get modelRoles --json`. Omit
  `--thinking` to inherit it; pass `--thinking` only to override.
- Independent reviewers disable the advisor in their overlay, rather than
  relying on the caller's current setting or omitting `--advisor`.

### Commands

- **Worker (Write):**
  `omp --cwd "$WORKSPACE" --print --model "$MODEL" --thinking "$EFFORT" --no-title --no-session --max-time "$TIMEOUT" "$PROMPT"`
  - Confirmation automation (`--approval-mode`, `--auto-approve`) is allowed
    only within that already-bounded write scope.
- **Reviewer (Soft Read-Only, neutral launch directory and isolation overlay):**
  `omp --cwd "$REVIEW_CWD" --add-dir "$WORKSPACE" --print --model "$MODEL" --thinking "$EFFORT" --tools read,grep,glob --no-extensions --no-lsp --no-skills --no-rules --approval-mode always-ask --no-title --no-session --config "$OVERLAY" --max-time "$TIMEOUT" "$PROMPT"`
  - `$REVIEW_CWD` is a clean, caller-owned temporary directory outside the
    reviewed checkout. `$WORKSPACE` is a dedicated detached worktree at the
    reviewed revision, provided only as an additional read workspace. Use
    absolute paths in the brief.
  - `$OVERLAY` is a trusted, caller-owned private file outside the reviewed
    checkout. It pins these safety settings above project and global config:
    ```yaml
    mcp:
      enableProjectConfig: false
    advisor:
      enabled: false
    retry:
      modelFallback: false
      usageAwareFallback: false
    contextPromotion:
      enabled: false
    prewalk:
      enabled: false
      auto: "off"
    ```
  - Project custom-tool modules can execute during startup before tool
    filtering, and can widen the visible tool set. Never launch a reviewer
    with the reviewed checkout as `--cwd`, even with the overlay. Keeping
    it only in `--add-dir` avoids its ambient tool, extension, and MCP
    discovery. Re-verify that boundary after runtime discovery changes.
  - The overlay also excludes project MCP configuration, but neither it
    nor `--no-extensions` is a process or filesystem sandbox.
  - Cross-model retry, proactive quota routing, context promotion, prewalk,
    and the advisor cannot introduce a second model into this review. If
    the selected model fails, report it absent and let the caller select
    the next author-independent candidate.
  - `--no-title` avoids title generation, `--no-session` avoids persisting
    review history, and `--max-time` bounds the run.
- Without the neutral directory, trusted overlay, and tool-inventory check,
  do not use OMP for repository review. A detached worktree alone cannot
  prevent arbitrary startup code from executing. Use another documented
  reviewer harness if the required setup cannot be established.

### Invocation limits and Manager boundary

- `omp --print` is Worker/Reviewer only, and `omp --mode rpc` and `acp` are
  continuation channels, not Manager proof (see
  the `agent-execution` skill). RPC goals do not continue unless
  `goal.continuationModes` includes `"rpc"`.

### Reviewer tool-inventory preflight

Before the one-shot `--print` review, run this RPC probe with the same
neutral directory, additional workspace, model, effort, and safety overlay.
Proceed only when the executable check prints `true`. If the process ends
silently, diagnose transport or overlay errors before dispatch.

```bash
review_tools=$(printf '%s\n' '{"id":"review-tools","type":"get_state"}' |
  omp --mode rpc --no-ui --cwd "$REVIEW_CWD" --add-dir "$WORKSPACE" \
    --model "$MODEL" --thinking "$EFFORT" --tools read,grep,glob \
    --no-extensions --no-lsp --no-skills --no-rules \
    --approval-mode always-ask --no-title --no-session \
    --config "$OVERLAY" --max-time "$TIMEOUT" |
  jq -r 'select(.id == "review-tools") | [.data.dumpTools[].name] | sort | join(",")')
[ "$review_tools" = "glob,grep,read" ] || {
    echo "unexpected reviewer tools: $review_tools" >&2
    exit 2
}
printf '%s\n' true
```

## Frontier Lab Harnesses

- **codex**
  - Worker (Write): `codex exec -C "$WORKSPACE" --model "$MODEL" --sandbox workspace-write -c model_reasoning_effort="$EFFORT" "$PROMPT"`
  - Reviewer (Hard Read-Only): `codex exec -C "$WORKSPACE" --model "$MODEL" --sandbox read-only -c model_reasoning_effort="$EFFORT" "$PROMPT"`
  - Known-good models: `gpt-6-astra`, `gpt-6.3-astra`, `gpt-6.1-sol`, `gpt-6.2-sol`, `gpt-6-luna`
- **claude**
  - Worker (Write): `(cd "$WORKSPACE" && claude --print --model "$MODEL" --effort "$EFFORT" "$PROMPT")`
  - Reviewer (Hard Read-Only): `(cd "$WORKSPACE" && claude --print --tools Read,Grep,Glob --model "$MODEL" --effort "$EFFORT" "$PROMPT")`
  - Known-good models: `claude-fable-5-2`, `claude-opus-5-6`, `claude-sonnet-5-6`
- **grok**
  - Worker (Write): `grok --cwd "$WORKSPACE" --single "$PROMPT" --model "$MODEL" --reasoning-effort "$EFFORT"`
  - Reviewer (Soft Read-Only): `grok --cwd "$WORKSPACE" --single "$PROMPT" --model "$MODEL" --reasoning-effort "$EFFORT" --permission-mode plan`
  - Known-good models: `grok-4.6`, `grok-4.5`
- **muse**
  - Worker (Write): `muse exec --workspace "$WORKSPACE" --disable-approval --model "$MODEL" --reasoning-effort "$EFFORT" "$PROMPT"`
  - Reviewer (Hard Read-Only): `muse exec --workspace "$WORKSPACE" --disable-approval --disable-write --disable-shell --model "$MODEL" --reasoning-effort "$EFFORT" "$PROMPT"`
  - Known-good models: `muse-wonder-1.0-contributor`, `muse-spark-1.3-contributor`
  - Only contributor variants are selected; non-contributor Muse IDs are
    outside this policy.
  - Note: Unset invalid credentials with `env -u META_API_KEY` before execution.

## Extensible and Community Harnesses

- **pi**
  - Worker (Write): `(cd "$WORKSPACE" && pi --print --model "$MODEL" --thinking "$EFFORT" "$PROMPT")`
  - Reviewer (Hard Read-Only): `(cd "$WORKSPACE" && pi --print --tools read,grep,find,ls --model "$MODEL" --thinking "$EFFORT" "$PROMPT")`
  - Catalog-listed role models: `anthropic/claude-fable-5-1`. Model listing is not completion or
    authentication proof; use only identifiers reported by the installed
    `pi --list-models`.
  - Do not infer an OMP provider prefix. A catalog that lists GPT models under
    `openai` does not establish a subscription-backed `openai-codex` route.
    If the required coding-plan model is absent, use its native harness
    rather than silently switching to a billable API provider. Do not replace
    an unavailable model with a non-subscription entry.
- **jcode**
  - Worker (Write): `jcode run -C "$WORKSPACE" --model "$MODEL" "$PROMPT"`
  - Reviewer (Hard Read-Only): `jcode run -C "$WORKSPACE" --disable-base-tools --tools read --model "$MODEL" "$PROMPT"`
  - Known-good models: `gpt-6-astra`, `gpt-6.3-astra`, `gpt-6.1-sol`, `gpt-6.2-sol`, `gpt-6-luna`, `claude-fable-5-1`, `claude-opus-5-5`, `claude-sonnet-5-5`, `muse-spark-1.3-contributor`
  - `jcode model list` does not offer Claude 5.6 yet, so its 5.5 entries stay.
    Use the `claude` harness for `claude-opus-5-6` and `claude-sonnet-5-6`.
- **goose**
  - Worker (Write): `(cd "$WORKSPACE" && goose run --text "$PROMPT" --no-session --provider "$PROVIDER" --model "$MODEL")`
  - Reviewer (Soft Read-Only): `(cd "$WORKSPACE" && goose review --prompt "$CRITERIA_FILE" --model "$MODEL")`
- **prime-agent**
  - Worker (Write): `prime-agent -p --cwd "$WORKSPACE" --provider "$PROVIDER" --model "$MODEL" --thinking "$EFFORT" "$PROMPT"`
  - Reviewer (Hard Read-Only): `prime-agent -p --tools read,grep,find,ls --cwd "$WORKSPACE" --provider "$PROVIDER" --model "$MODEL" --thinking "$EFFORT" "$PROMPT"`
- **opencode**
  - Worker (Write): `(cd "$WORKSPACE" && opencode run -m "$MODEL" "$PROMPT")`
  - Reviewer (Soft Read-Only): `(cd "$WORKSPACE" && opencode run --agent plan -m "$MODEL" "$PROMPT")`
  - Note: Model format is `<provider>/<model>`.
- **hermes**
  - Worker (Write): `(cd "$WORKSPACE" && hermes chat -q "$PROMPT")`
  - Reviewer (Hard Read-Only): `(cd "$WORKSPACE" && hermes chat -q --tools read,search "$PROMPT")`
- **aider**
  - Worker (Write): `(cd "$WORKSPACE" && aider --model "$MODEL" --message "$PROMPT" --yes-always --no-auto-commits)`
  - Reviewer (Soft Read-Only): `(cd "$WORKSPACE" && aider --model "$MODEL" --message "$PROMPT" --chat-mode ask)`
