# Hermes Outcome Loop

A Hermes plugin that records **what a piece of work was supposed to achieve** and
**what actually happened after it was delivered**. You write an outcome contract on
an existing Hermes Kanban task, let Kanban deliver the work as usual, then record
observations of the real result. Both are stored as comments on that task. The
plugin adds no database, scheduler, dashboard or automatic follow-up work.

## Tools

The plugin adds four tools in the toolset `outcome`:

| Tool | What it does |
| --- | --- |
| `outcome_define` | Writes the outcome contract for one task. |
| `outcome_show` | Reads the contract, observations and any history problems. Read only. |
| `outcome_observe` | Writes an observation after the task is `done`. |
| `outcome_check` | Says what attention the outcome needs, including whether an observation is due. Read only. |

Full signatures and reply fields are in the
[record protocol](docs/record-protocol.md#tools-and-replies).

## Install

Install into a named Hermes profile. The profile must already exist
(`hermes profile list`; create one with `hermes profile create PROFILE`). Use a
full 40-character commit SHA that you have reviewed; shorter SHAs are refused.

```sh
hermes -p PROFILE plugins install https://github.com/vice-magus-faolan/hermes-outcome-loop.git --ref FULL_COMMIT_SHA --no-enable
hermes -p PROFILE plugins enable hermes-outcome-loop
hermes -p PROFILE plugins list --user --json
hermes -p PROFILE plugins doctor hermes-outcome-loop --ci
```

`list` should show `"status": "enabled"` and `doctor` should report
`registrations: 4 tool(s), 0 hook(s)`.

Keep a note of the full SHA you installed. `list` shows only its first eight
characters (`"source": "git pinned@1a2b3c4d"`), `--ref` refuses a short SHA, and
you need the full one to install the same commit again; see
[find the installed commit](docs/packaging.md#find-the-installed-commit).

Hermes installs the two Python dependencies declared in `plugin.yaml`
(`jsonschema` and `referencing`) during install and enable. If it asks for
dependency consent, review the list before answering. Don't use `--force` to
silence warnings, and don't add the plugin to `plugins.enabled` by hand to skip
the install checks.

**Tool selection.** Once the plugin is enabled, the `outcome` toolset is on by
default, even if you saved a tool selection with `hermes tools` earlier. Check it
with `hermes -p PROFILE tools list` (look under "Plugin toolsets"). If you turned
it off, run `hermes -p PROFILE tools enable outcome`; add `--platform NAME` for a
messaging platform other than the CLI.

New tools appear in **new sessions** only. If you run a gateway for that profile,
restart it when you're ready (`hermes -p PROFILE gateway restart`).

To disable, remove or recover the plugin, see
[removal and recovery](docs/packaging.md#disable-or-remove). Read
[the threat model](docs/threat-model.md) before storing evidence.

## Before you call the tools

1. **A board.** Boards are shared by all profiles. List them with
   `hermes kanban boards list`, or create one, for example
   `hermes kanban boards create outcome-demo`.
2. **An existing task on that board.** For example
   `hermes kanban --board outcome-demo create "Fix duplicate invoices in the nightly import"`.
   The command prints the task ID (such as `t_5f2c9a1e`). Any existing task works.
3. **Pass `board` and `task_id` on every call.** The only exception is a Kanban
   worker whose board is pinned by its environment; see
   [board rules](docs/record-protocol.md#board-rules).
4. **Order.** Define the contract before you observe, usually before the work
   starts. `outcome_observe` works only once the task's Kanban status is `done`,
   and each new observation's `observed_at` must be at or after the task's
   completion time. Kanban completes the task as usual: a worker finishes it, a
   review approves it, or you run
   `hermes kanban --board outcome-demo complete TASK_ID --summary "What was done"`
   (Hermes refuses a completion without `--summary` or `--result`).

## Walkthrough

The examples below were produced by the stock Hermes release with this plugin
installed through the commands above, in a profile named `ops`. Your task ID,
`observed_at`, `payload_sha256` and `created_at` values will differ.

### 1. Define the outcome

Call `outcome_define` with these arguments:

```json
{
  "board": "outcome-demo",
  "task_id": "t_5f2c9a1e",
  "contract": {
    "version": 1,
    "type": "contract",
    "record_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
    "board": "outcome-demo",
    "task_id": "t_5f2c9a1e",
    "objective": "Stop the nightly import from creating duplicate invoices.",
    "expected_outcome": "After the fix is deployed, each nightly import creates every invoice exactly once.",
    "criteria": [
      {
        "id": "c_no_duplicates",
        "description": "A real nightly import after deployment creates no duplicate invoices.",
        "requires_baseline": false
      },
      {
        "id": "c_runtime",
        "description": "The nightly import still finishes within its 30-minute window.",
        "requires_baseline": true
      }
    ],
    "timing": {
      "observe_when": "After the first nightly import following deployment",
      "deadline": null,
      "anchor": "deployment",
      "delay_seconds": 86400
    },
    "requires_artifact": true,
    "notes": ""
  }
}
```

Contract fields. Every field is required; use `null` where the table allows it.
No other fields are accepted. In particular there is no author field: Hermes
records the comment's author itself.

| Field | Value |
| --- | --- |
| `version` | The integer `1`. |
| `type` | `"contract"`. |
| `record_id` | `oc_` followed by 32 lowercase hex digits. Choose it once (a random UUID without dashes works) and reuse it on retries. |
| `board`, `task_id` | The same values as the call arguments. |
| `objective` | Why the work is done, up to 1,024 characters. |
| `expected_outcome` | What should be true after delivery, up to 2,048 characters. |
| `criteria` | 1 to 16 entries. `id` is `c_` followed by 1 to 48 of `a-z 0-9 _ -`, unique in the contract. `description` is up to 1,024 characters. Set `requires_baseline` to `true` when the criterion claims a measurable change; observations must then include a before/after comparison. |
| `timing.observe_when` | When to observe, in words, up to 512 characters. |
| `timing.deadline` | A UTC time such as `"2026-12-31T00:00:00Z"`, or `null`. |
| `timing.anchor` | `null`, `"done"`, `"integration"`, `"deployment"` or `"first_workflow"`. |
| `timing.delay_seconds` | `null` when `anchor` is `null`, otherwise an integer from 0 to 31,536,000. |
| `requires_artifact` | `true` if every observation must name the delivered artifact it observed. |
| `notes` | Up to 2,048 characters. May be empty. |

The contract can't be changed after it is written. Writing a different contract
on the same task fails with `conflict`.

<details>
<summary>Reply</summary>

```json
{
  "ok": true,
  "acknowledgment": "verified",
  "record_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
  "may_have_persisted": true,
  "view": {
    "board": "outcome-demo",
    "task_id": "t_5f2c9a1e",
    "kanban_status": "ready",
    "delivery_done": false,
    "state": "planned",
    "action": "NO_ACTION_REQUIRED",
    "diagnostics": [],
    "suggestion": null,
    "latest": null,
    "timing": {
      "anchor": "deployment",
      "deadline": null,
      "delay_seconds": 86400,
      "observe_when": "After the first nightly import following deployment"
    },
    "due_status": "not_applicable",
    "due_at": null,
    "anchor_sources": {},
    "timing_message": null,
    "timing_diagnostics": [],
    "contract": {
      "board": "outcome-demo",
      "criteria": [
        {
          "description": "A real nightly import after deployment creates no duplicate invoices.",
          "id": "c_no_duplicates",
          "requires_baseline": false
        },
        {
          "description": "The nightly import still finishes within its 30-minute window.",
          "id": "c_runtime",
          "requires_baseline": true
        }
      ],
      "expected_outcome": "After the fix is deployed, each nightly import creates every invoice exactly once.",
      "notes": "",
      "objective": "Stop the nightly import from creating duplicate invoices.",
      "payload_sha256": "b582584ee4956708763c094f438d2aa549dbb0e93d7185704dbb0cb7186950da",
      "record_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
      "requires_artifact": true,
      "task_id": "t_5f2c9a1e",
      "timing": {
        "anchor": "deployment",
        "deadline": null,
        "delay_seconds": 86400,
        "observe_when": "After the first nightly import following deployment"
      },
      "type": "contract",
      "version": 1,
      "provenance": {
        "occurrence_count": 1,
        "samples": [
          {
            "author": "ops",
            "created_at": 1797626412
          }
        ],
        "omitted_occurrences": 0
      },
      "omitted_fields": []
    },
    "observations": [],
    "chain": [],
    "conflicts": [],
    "ambiguous_record_ids": [],
    "record_count": 1,
    "occurrence_count": 1,
    "observation_count": 0,
    "conflict_count": 0,
    "omitted": {
      "observations": 0,
      "chain": 0,
      "conflicts": 0,
      "ambiguous_record_ids": 0
    },
    "response_budget_bytes": 32768
  }
}
```

</details>

`acknowledgment: "verified"` means the comment was read back byte for byte. The
plugin added `payload_sha256`, a checksum of the stored record; don't send it
yourself. `provenance` shows who stored the record (the calling profile) and when
(Unix seconds). The task isn't done yet, so the state is `planned`.

### 2. Deliver the work

Work on the task through Kanban as usual. Outcome tools never change the task's
status. Calling `outcome_observe` before the task is `done` returns:

```json
{"ok": false, "error": "unfinished_task", "may_have_persisted": false, "diagnostics": ["unfinished_task"]}
```

### 3. Check whether an observation is due

After the task is done, `outcome_show` and `outcome_check` report the state
`awaiting_observation` with action `OBSERVATION_REQUIRED`. This contract's timing
is anchored to deployment, and only you know when that happened, so without more
information the due time is unknown (`"due_status": "due_time_unknown"`). Pass the
deployment time to `outcome_check` in `anchors` (keys `integration`, `deployment`,
`first_workflow`):

```json
{
  "board": "outcome-demo",
  "task_id": "t_5f2c9a1e",
  "anchors": {
    "deployment": "2026-12-18T21:00:00Z"
  }
}
```

Relevant part of the reply:

```json
{
  "ok": true,
  "view": {
    "state": "awaiting_observation",
    "action": "OBSERVATION_REQUIRED",
    "due_status": "not_due",
    "due_at": "2026-12-19T21:00:00Z",
    "anchor_sources": {
      "deployment": "caller_supplied"
    },
    "timing_message": "awaiting observation; not_due"
  }
}
```

`due_status` becomes `due` at `due_at` and `overdue` after it. The anchors aren't
stored, so pass them on every check. The `done` anchor uses the task's own
completion time and needs no input.

### 4. Record the observation

Call `outcome_observe` with these arguments:

```json
{
  "board": "outcome-demo",
  "task_id": "t_5f2c9a1e",
  "observation": {
    "version": 1,
    "type": "observation",
    "record_id": "oo_7c2e9b1d4f6a8c0e2b4d6f8a1c3e5b70",
    "contract_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
    "board": "outcome-demo",
    "task_id": "t_5f2c9a1e",
    "predecessor": null,
    "result": "confirmed",
    "regression_of": null,
    "observed_at": "2026-12-19T21:45:00Z",
    "environment": "production",
    "artifact": "importer release 2026.12.1",
    "summary": "Checked the first nightly import after the fix was deployed.",
    "evidence": [
      {
        "criterion_id": "c_no_duplicates",
        "kind": "outcome",
        "finding": "supported",
        "summary": "The import created 1,204 invoices and the duplicate report is empty.",
        "pointer": "https://example.com/reports/nightly-import",
        "baseline": null
      },
      {
        "criterion_id": "c_runtime",
        "kind": "outcome",
        "finding": "supported",
        "summary": "The import finished in 24 minutes.",
        "pointer": null,
        "baseline": {
          "before": "Imports took 22 to 25 minutes in the week before the fix.",
          "after": "The first import after the fix took 24 minutes.",
          "comparison": "Runtime is unchanged within normal variation.",
          "pointer": null
        }
      }
    ],
    "residual_risk": [
      "Only one nightly import has been observed so far."
    ]
  }
}
```

Observation fields. As with contracts, every field is required and no other
fields are accepted.

| Field | Value |
| --- | --- |
| `version`, `type` | `1` and `"observation"`. |
| `record_id` | `oo_` followed by 32 lowercase hex digits, chosen once and reused on retries. |
| `contract_id` | The contract's `record_id`. |
| `board`, `task_id` | The same values as the call arguments. |
| `predecessor` | `null` for the first observation. After that, the `latest` value from `outcome_show`. |
| `result` | `confirmed`, `partially_confirmed`, `not_confirmed`, `inconclusive` or `regressed`. It must fit the evidence; see the table below. |
| `regression_of` | `null` unless `result` is `regressed`. Then it names an earlier `confirmed` or `partially_confirmed` observation in this chain. |
| `observed_at` | When you observed the result, as UTC to the second. At or after the task's completion time. |
| `environment` | Where you observed it, up to 512 characters. |
| `artifact` | The delivered artifact you observed (release, version, commit), up to 512 characters. `null` is allowed only when the contract's `requires_artifact` is `false`. |
| `summary` | Up to 2,048 characters. |
| `evidence` | Exactly one row per contract criterion, in any order. `kind` is always `"outcome"`: tests that passed before delivery aren't outcome evidence. `finding` is `supported`, `contradicted` or `unknown` (explain the gap in `summary`). `summary` is up to 1,024 characters. `pointer` is an HTTPS link or `null`. `baseline` is `null` or `{before, after, comparison, pointer}`; it is required when the criterion has `requires_baseline: true` and the finding isn't `unknown`, and on every `contradicted` row of a `regressed` result. |
| `residual_risk` | Up to 8 different known risks, up to 512 characters each. Use `[]` only if you know of none. |

| `result` | Allowed when |
| --- | --- |
| `confirmed` | Every finding is `supported`. |
| `partially_confirmed` | At least one `supported` and at least one `contradicted` or `unknown`. |
| `not_confirmed` | At least one `contradicted`. |
| `inconclusive` | At least one `unknown` and no `contradicted`. |
| `regressed` | At least one `contradicted`, each of which was `supported` in the observation named by `regression_of`. |

The rules can overlap; the plugin accepts your choice if its rule holds and never
picks a result itself.

<details>
<summary>Reply</summary>

```json
{
  "ok": true,
  "acknowledgment": "verified",
  "record_id": "oo_7c2e9b1d4f6a8c0e2b4d6f8a1c3e5b70",
  "may_have_persisted": true,
  "view": {
    "board": "outcome-demo",
    "task_id": "t_5f2c9a1e",
    "kanban_status": "done",
    "delivery_done": true,
    "state": "confirmed",
    "action": "NO_ACTION_REQUIRED",
    "diagnostics": [],
    "suggestion": null,
    "latest": "oo_7c2e9b1d4f6a8c0e2b4d6f8a1c3e5b70",
    "timing": {
      "anchor": "deployment",
      "deadline": null,
      "delay_seconds": 86400,
      "observe_when": "After the first nightly import following deployment"
    },
    "due_status": "not_applicable",
    "due_at": null,
    "anchor_sources": {},
    "timing_message": null,
    "timing_diagnostics": [],
    "contract": {
      "board": "outcome-demo",
      "criteria": [
        {
          "description": "A real nightly import after deployment creates no duplicate invoices.",
          "id": "c_no_duplicates",
          "requires_baseline": false
        },
        {
          "description": "The nightly import still finishes within its 30-minute window.",
          "id": "c_runtime",
          "requires_baseline": true
        }
      ],
      "expected_outcome": "After the fix is deployed, each nightly import creates every invoice exactly once.",
      "notes": "",
      "objective": "Stop the nightly import from creating duplicate invoices.",
      "payload_sha256": "b582584ee4956708763c094f438d2aa549dbb0e93d7185704dbb0cb7186950da",
      "record_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
      "requires_artifact": true,
      "task_id": "t_5f2c9a1e",
      "timing": {
        "anchor": "deployment",
        "deadline": null,
        "delay_seconds": 86400,
        "observe_when": "After the first nightly import following deployment"
      },
      "type": "contract",
      "version": 1,
      "provenance": {
        "occurrence_count": 1,
        "samples": [
          {
            "author": "ops",
            "created_at": 1797626412
          }
        ],
        "omitted_occurrences": 0
      },
      "omitted_fields": []
    },
    "observations": [
      {
        "artifact": "importer release 2026.12.1",
        "board": "outcome-demo",
        "contract_id": "oc_3f9a1c0e8b7d4a2f9e6c5b4a3d2e1f00",
        "environment": "production",
        "evidence": [
          {
            "baseline": null,
            "criterion_id": "c_no_duplicates",
            "finding": "supported",
            "kind": "outcome",
            "pointer": "https://example.com/reports/nightly-import",
            "summary": "The import created 1,204 invoices and the duplicate report is empty."
          },
          {
            "baseline": {
              "after": "The first import after the fix took 24 minutes.",
              "before": "Imports took 22 to 25 minutes in the week before the fix.",
              "comparison": "Runtime is unchanged within normal variation.",
              "pointer": null
            },
            "criterion_id": "c_runtime",
            "finding": "supported",
            "kind": "outcome",
            "pointer": null,
            "summary": "The import finished in 24 minutes."
          }
        ],
        "observed_at": "2026-12-19T21:45:00Z",
        "payload_sha256": "eb54893082ffb67c6e2ffc898f93df880f0d0582a541b841c8bb14d466fb4f7c",
        "predecessor": null,
        "record_id": "oo_7c2e9b1d4f6a8c0e2b4d6f8a1c3e5b70",
        "regression_of": null,
        "residual_risk": [
          "Only one nightly import has been observed so far."
        ],
        "result": "confirmed",
        "summary": "Checked the first nightly import after the fix was deployed.",
        "task_id": "t_5f2c9a1e",
        "type": "observation",
        "version": 1,
        "provenance": {
          "occurrence_count": 1,
          "samples": [
            {
              "author": "ops",
              "created_at": 1797716765
            }
          ],
          "omitted_occurrences": 0
        },
        "omitted_fields": []
      }
    ],
    "chain": [
      "oo_7c2e9b1d4f6a8c0e2b4d6f8a1c3e5b70"
    ],
    "conflicts": [],
    "ambiguous_record_ids": [],
    "record_count": 2,
    "occurrence_count": 2,
    "observation_count": 1,
    "conflict_count": 0,
    "omitted": {
      "observations": 0,
      "chain": 0,
      "conflicts": 0,
      "ambiguous_record_ids": 0
    },
    "response_budget_bytes": 32768
  }
}
```

</details>

`latest` is now this observation's ID. The state is the observation's `result`,
and a confirmed outcome needs no action. `not_confirmed`, `partially_confirmed`,
`inconclusive` and `regressed` return `FOLLOWUP_SUGGESTED`. The plugin never
creates, reopens or reassigns tasks; create follow-up work yourself if you need it.

### 5. Later observations

Each later observation names the current `latest` as its `predecessor`; one that
names an older observation, or `null`, is refused with `stale_predecessor`. A later
`regressed` observation records a regression without reopening the delivered task,
and a later `confirmed` one can record recovery. History is never rewritten.

### Retries

If a write times out, returns `write_unverified` or you aren't sure it worked,
don't resend it straight away. Run `outcome_show` first. If `diagnostics` isn't
empty, act on them; a resend would only fail with `invalid_history`. Finding your
`record_id` in a valid history isn't enough on its own: another writer could have
stored a different payload under that ID. Either compare every field of the stored
record with what you sent (if its `omitted_fields` isn't empty, the reply can't show
everything, so resend instead), or resend exactly the same arguments once. The reply
tells you which case you are in:

| Reply | Meaning |
| --- | --- |
| `"acknowledgment": "identical_retry"` | Your payload is already stored. Nothing new was written. |
| `"acknowledgment": "verified"` | Your payload wasn't stored. It has now been written and read back. |
| `"error": "conflict"` | A different payload holds that `record_id` (or, for a contract, the task already has a different contract). Yours wasn't written. Look at the stored record before you decide anything. |
| `"error": "write_unverified"` | The resend may have been stored too (`may_have_persisted` is `true`). Don't treat it as a failure and don't resend again. Run `outcome_show`, act on any diagnostics, and look at the stored record. If that doesn't settle it, read the task's comments with `hermes kanban --board BOARD show TASK_ID`. |
| Any other error | `may_have_persisted` is `false`: the resend wrote nothing. See the [error code table](docs/record-protocol.md#error-codes). |

Never change the `record_id`, `predecessor` or `observed_at` of a retry. Changing
any of them makes it a different payload, which fails with `conflict` if the ID is
already stored. If the original call was still in flight, it may still land after
your resend. The task then has two identical comments. They count as one record,
and `provenance.occurrence_count` shows both. Don't resend in a loop.

## Text rules that commonly reject input

Every string in a contract or observation is checked before anything is written.

- **One line, no control characters.** Newlines and tabs are rejected
  (`control_character`).
- **Not blank.** Required strings need a non-space character, except `notes`,
  which may be empty.
- **Times** are UTC to the second: `2026-12-19T21:45:00Z`. No fractions or
  offsets, and the date must exist.
- **Links** must be plain HTTPS: `https://host[:port][/path]`. Queries (`?`),
  fragments (`#`), user names, percent-encoding and other schemes are rejected
  (`unsafe_pointer`). This applies to links inside any text, not only `pointer`.
  A link followed directly by a comma or bracket is rejected too, so put a space
  after it.
- **Words followed directly by a colon** look like link schemes: `Result:confirmed`
  and `Note:see` are rejected (`unsafe_pointer`). Write `Result: confirmed`.
- **Credential-like text** is rejected (`sensitive_input`), even when harmless:
  any word ending in `token`, plus `password`, `secret` or `api_key`, followed by
  `:` or `=` (`token: none needed`); `bearer` followed by a space (`The bearer of
  this change`); words starting with `sk-`, `ghp_` or `github_pat_` (`sk-learn`);
  private-key headers; and `[REDACTED]`.

The exact rules are in the
[record protocol](docs/record-protocol.md#text-checks). Store short reviewed
summaries and links, never raw logs, credentials, private hostnames or personal
data. The plugin never opens links.

## When a call fails

A failed call returns, for example:

```json
{"ok": false, "error": "stale_predecessor", "may_have_persisted": false, "diagnostics": ["stale_predecessor"]}
```

- `may_have_persisted: false` means nothing was written. Fix the input and call
  again.
- `error: "unsafe_pointer"` is the only error that also returns a `hint`:

  ```json
  {"ok": false, "error": "unsafe_pointer", "may_have_persisted": false, "diagnostics": ["unsafe_pointer"], "hint": "Check every text field. In plain-text labels, put a space after the colon (Label: value). Links must be plain https://host/path without user name, query, fragment or percent-encoding, with a space before any text or punctuation that follows."}
  ```

  The hint is always the same text. It doesn't repeat your input or say which
  field failed, so check all of them against the
  [text rules](#text-rules-that-commonly-reject-input).
- `error: "write_unverified"` with `may_have_persisted: true` means the comment may
  have been stored but couldn't be verified. Seeing the `record_id` in
  `outcome_show` doesn't prove your payload was stored. Follow
  [retries](#retries): inspect first, then compare the stored payload or resend it
  unchanged once.
- `error: "invalid_history"` on a write means the record would leave the history
  invalid, or the history already is. Typical causes are evidence that doesn't
  match the criteria or the result rules, a missing artifact or a missing
  baseline. Run `outcome_show` to see existing problems.

Every error code, its cause and what to do next are listed in the
[error code table](docs/record-protocol.md#error-codes).

## Scope and limits

- Hermes Kanban stays in charge of tasks. The plugin only reads a task and adds
  comments to it ([threat model](docs/threat-model.md)). An unconfirmed outcome
  never reopens or changes a delivered task.
- Ordinary comments on the task aren't outcome records, and it doesn't matter if
  Hermes reports no author or time for them. They still need readable text and count
  toward the [thread limits](docs/record-protocol.md#read-diagnostics-and-state-precedence).
- There is no scheduler, dashboard, automatic follow-up work or evidence fetching.
  Timing is descriptive: the plugin reports when an observation is due but never
  runs one.
- Each task has exactly one contract, and it can't be revised. A pilot on two real
  deliveries in other projects found the original criteria stayed useful through
  human-requested changes. It also found a re-completion bug, fixed in PR #10.
  Whether contracts need revisions is still open; see
  [issue #6](https://github.com/vice-magus-faolan/hermes-outcome-loop/issues/6).
- Evidence is a claim by whoever wrote it. The plugin checks that a record is
  complete and consistent, not that it is true.
- Order comes from record IDs and predecessors, never from timestamps. Conflicting
  or forked histories are reported, never resolved automatically.
- The plugin runs inside Hermes with Hermes's permissions. It is not a sandbox.

## Development

Build the test image online, then run the unit, packaging and real-Hermes tests
offline:

```sh
docker build -t outcome-loop-test -f docker/Dockerfile .
timeout --signal=TERM --kill-after=10s 300s docker run --rm --init --pull=never \
  --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --user=65532:65532 --cpus=2 --memory=2g --memory-swap=2g --pids-limit=256 \
  --tmpfs /scratch:rw,exec,nosuid,nodev,size=1g,mode=1777 \
  --mount type=bind,src="$PWD",dst=/source,readonly outcome-loop-test
```

The image builds the Hermes release set by `HERMES_REF` in
[docker/Dockerfile](https://github.com/vice-magus-faolan/hermes-outcome-loop/blob/main/docker/Dockerfile)
(default `v0.22.2`) from Hermes's frozen lock, adds this repository's test
requirements under Hermes's constraints, and imports Hermes from its source
checkout. `HERMES_COMMIT` (default `v0.22.2`'s commit) is the full commit that
ref must resolve to. The build stops before running any Hermes code if the
fetched ref resolves to a different commit or `HERMES_COMMIT` isn't a full
40-character SHA. To test another release from
[compatibility](docs/packaging.md#compatibility), rebuild with that release and
its listed commit before running the same container command, then check the
built commit:

```sh
docker build --build-arg HERMES_REF=v1.0.7 \
  --build-arg HERMES_COMMIT=364f6582025d4c9c85690e1030924699f175b02d \
  -t outcome-loop-test -f docker/Dockerfile .
docker run --rm --pull=never --network=none --entrypoint git outcome-loop-test -C /opt/hermes rev-parse HEAD
```

For upstream `main`, use `HERMES_REF=main` and the commit you reviewed, for
example the one `git ls-remote https://github.com/NousResearch/hermes-agent.git refs/heads/main`
reports. The build fails if `main` moves before it is fetched.

Outside Docker, use a Python 3.14 interpreter with Hermes's dependencies
installed. Set `HERMES_TEST_SOURCE` to a Git checkout of hermes-agent, and
`TMPDIR` to an empty directory you own:

```sh
export HERMES_TEST_SOURCE=/path/to/hermes-agent
export TMPDIR=/path/to/empty-owned-directory
mkdir -p "$TMPDIR"
python3 -m pip install -r requirements-test.txt
python3 -B scripts/verify.py
```

The native tests log the Hermes revision and use disposable homes, profiles and
boards. Supported versions and the CI schedule are in
[compatibility](docs/packaging.md#compatibility).

`python3 scripts/package_plugin.py --output dist` builds the plugin directory and a
reproducible archive (standard library only; use a new output directory each time).
Tests, Docker files and development dependencies are not included. The archive is
for inspection and transport: `hermes plugins install` takes a Git URL,
`owner/repo` or a catalog name, not an archive, so install from Git as shown
above. Contributor rules are in
[AGENTS.md](https://github.com/vice-magus-faolan/hermes-outcome-loop/blob/main/AGENTS.md).

## Security

Report vulnerabilities privately through GitHub:
[report a vulnerability](https://github.com/vice-magus-faolan/hermes-outcome-loop/security/advisories/new).

## License

**GPL-3.0-or-later**. See [LICENSE](LICENSE) and [CONTRIBUTORS.md](CONTRIBUTORS.md).
