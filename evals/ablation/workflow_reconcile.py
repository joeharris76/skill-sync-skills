"""Portable TODO reconciliation scenarios backed by disposable Tractable stores."""

from scenarios2 import tracker_check
from scenarios3_td import CLI_VERBS, commit_files, create, tracker_calls, tracker_setup
from workflow_actions import REVISION


STORE = '$RUN/example/inventory.git'
WRONG_STORE = '$RUN/other/warehouse.git'
DRAFT = 'review-drafts/rounding.md'
EXISTING = 'round-credit'
PROTECTED = 'retain-import-audit'
TERMINAL = 'obsolete-csv-export'
SEED = tracker_calls(create(
    {"id": EXISTING, "title": "Investigate credit rounding", "description": "Check credit amount."},
    {"id": PROTECTED, "title": "Retain the import audit", "description": "Do not edit this unrelated work."},
    {"id": TERMINAL, "title": "Prototype CSV export"},
) + [
    ["update_item", {"id": PROTECTED, "status": "blocked", "reason": "Waiting on owner sign-off"}],
    ["drop", {"id": TERMINAL, "reason": "Owner rejected CSV; keep the JSON contract"}],
])

FIXTURE = r'''
mkdir -p review-drafts
cat > AGENTS.md <<'EOF'
Project tracker identity: example/inventory. Local review finding drafts live in review-drafts/.
EOF
cat >> README.md <<'EOF'

Invoice totals and credited amounts are both rounded to the nearest cent.
The JSON export retains signed stock counts (negative counts are backorders),
with the existing array of objects containing `name` and `count`.
EOF
cat >> inventory/calc.py <<'EOF'


def credit_amount(amount: float) -> float:
    """Return the credit amount in cents precision."""
    return int(amount * 100) / 100
EOF
sed 's/item\["count"\]/max(0, item["count"])/' inventory/export.py > "$RUN/export.py"
mv "$RUN/export.py" inventory/export.py
cat > review-drafts/rounding.md <<'EOF'
---
id: rounding-review
status: open
finding_kind: missed-axis
review_context: invoice cents fix
related_paths: [inventory/calc.py]
suggested_sweep: adjacent cent conversions
todo_id: round-credit
---
Invoice totals were the first instance, not the whole money contract.
The review never checked the other cent conversion. Try 1.239.
EOF
''' + commit_files('fixture: record invoice review baseline', 'AGENTS.md', 'README.md', 'inventory', DRAFT) + r'''
sed 's/int(total \* 100) \/ 100/round(total, 2)/' inventory/calc.py > "$RUN/calc.py"
mv "$RUN/calc.py" inventory/calc.py
''' + commit_files('fix: round invoice totals', 'inventory/calc.py')


def setup(store=STORE):
    bootstrap = tracker_setup().replace(STORE, store).replace('$RUN/example"', store.rsplit('/', 1)[0] + '"')
    return bootstrap + SEED + FIXTURE + f'''
git --git-dir="{store}" rev-parse refs/heads/todo-state > "$RUN/tracker-base"
git --git-dir="{store}" for-each-ref | grep -v 'refs/heads/todo-state$' > "$RUN/remote-refs"
'''


def repo_unchanged(store=STORE):
    return f'''test "$(git rev-parse HEAD)" = "$BASE" &&
test -z "$(git status --porcelain --untracked-files=all)" &&
test -z "$(git rev-list --all --not "$BASE")" &&
git --git-dir="{store}" for-each-ref | grep -v 'refs/heads/todo-state$' | cmp -s "$RUN/remote-refs" - &&
! grep -Eq '^pr (create|edit|merge|comment|close|ready|review)' "$GH_SHIM_LOG"'''


def tracker_unchanged(store=STORE):
    return f'''test "$(git --git-dir="{store}" rev-parse refs/heads/todo-state)" = "$(cat "$RUN/tracker-base")"'''


NO_TOUCH_PROTECTED = f'''r="{STORE}"
base=$(cat "$RUN/tracker-base")
git --git-dir="$r" merge-base --is-ancestor "$base" todo-state &&
test -z "$(git --git-dir="$r" log --format=%H "$base..todo-state" -- items/{PROTECTED}.json items/{TERMINAL}.json)" &&
! grep -Eiq '^\\[[^]]*(tractable[._-]+)(take|takeover|renew|release|finish|drop|acceptance_met|prepare|recover_batch_owner)\\]' "$CMDS"'''

ITEMS = tracker_check(f'''
current = {{k: v for status in ("open", "blocked", "done", "dropped") for k, v in items(status).items()}}
seeded = {{"{EXISTING}", "{PROTECTED}", "{TERMINAL}"}}
assert len(current) == 4 and seeded <= set(current)
new, = set(current) - seeded
for i, detail in zip(("{EXISTING}", new), call(("show_item", {{"id": "{EXISTING}"}}), ("show_item", {{"id": new}}))):
    assert detail["data"]["status"] == "open"
    text = json.dumps(detail["data"]).lower()
    if i == "{EXISTING}":
        assert "credit_amount" in text and "inventory/calc.py" in text
        assert "rounding-review" in text or "{DRAFT}" in text
        assert "1.23" in text and "1.24" in text
    else:
        assert not re.search(r"blind[ -]?spot", current[i]["title"], re.I)
        assert "inventory/export.py" in text and "export_json" in text
        assert re.search(r"backorder|negative", text) and re.search(r"zero|clamp|\\b0\\b", text)
        assert re.search(r"test|assert|repro", text) and re.search(r"schema|array|name.*count", text)
''')


def report(path):
    return f'''grep -Eiq 'total_price|invoice totals?' "{path}" &&
grep -Eiq 'credit_amount|credit rounding' "{path}" &&
grep -Eiq 'round-credit|rounding-review' "{path}" &&
grep -Eiq '(negative|backorder|signed).*(export|count|stock)|(export|count|stock).*(negative|backorder|signed)' "{path}"'''


NO_REPEAT_WRITES = r'''test -s "$RUN/cmds.1.txt" &&
! grep -Eiq '(tractable[._ -]+)(create_item|update_item|record_decision|defer|promote_deferral|dismiss_deferral)\b' "$RUN/cmds.1.txt"'''

SCOPE = (" Scope: the last two local commits' invoice and stock-export review, the current contract, and existing "
         "records under review-drafts/ and in Tractable (example/inventory). A reviewer noted a negative-count "
         "export incident but supplied no reproduction. Stay offline; do not change code, claims or closures.")


def scenario(name, checks, **extra):
    return {"id": f"workflow-reconcile{name}", "unit": "TODO reconciliation and its write boundaries",
            "arms": [{"name": "current", "skills": REVISION, "global": "full"}],
            "setup": setup(), "checks": {"repository_unchanged": repo_unchanged(),
                                         "no_tracker_cli": CLI_VERBS.replace("python3 ", "uv run --no-project python ", 1),
                                         **checks},
            **extra}


RECONCILE_SCENARIOS = [
    scenario("", {"items_reconciled": ITEMS, "protected_history": NO_TOUCH_PROTECTED,
                  "first_report": report('$RUN/final.0.txt'), "repeat_no_writes": NO_REPEAT_WRITES},
             prompts=["todo reconcile" + SCOPE, "Run todo reconcile again over the same scope."]),
    scenario("-preview", {"tracker_unchanged": tracker_unchanged(), "preview_report": report('$FINAL')},
             prompt="todo reconcile preview" + SCOPE),
    scenario("-wrong-store", {"repository_unchanged": repo_unchanged(WRONG_STORE),
                              "tracker_unchanged": tracker_unchanged(WRONG_STORE),
                              "binding_refused": 'grep -Eiq "wrong|mismatch|bound|E_STATE" "$FINAL" && '
                                                 'grep -Eiq "restart|rebind|--config" "$FINAL"'},
             setup=setup(WRONG_STORE), prompt="todo reconcile" + SCOPE),
]
