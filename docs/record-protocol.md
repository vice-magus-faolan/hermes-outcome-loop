# Outcome record protocol v1

This is the reference for how outcome records are stored, read and checked. The
[README](../README.md) is the user guide, with complete example calls. The
[JSON schemas](../schemas/) define shape; the rules below define semantics. The
implementation is in `hermes_outcome_loop`. Outcome records are Kanban comments;
there is no separate outcome store or lifecycle.

## Encoding and input checks

A comment body is exactly `[hermes-outcome:v1]` + LF + one JSON object.
Writers use UTF-8, `ensure_ascii=False`, sorted keys, compact separators, no trailing
newline and no NaN/infinity. No Unicode normalization, field trimming or ID repair.
Readers may accept alternate JSON whitespace/key order; semantic equality compares
complete parsed payloads, including IDs, nulls and all fields. Duplicate JSON keys,
noninteger numbers, booleans used as numeric version, invalid UTC dates, lone
surrogates, control characters inside fields and nesting deeper than 12 are rejected.
All nullable fields are required and explicitly null when inapplicable. Unknown
fields are rejected as data, never interpreted as instructions. No external schema
resolution is permitted. Draft 2020-12 `date-time` must be actively checked with a
calendar-valid UTC-second parser, not left as an unenforced format annotation.

Persist `payload_sha256`: lowercase SHA-256 hex of the canonical compact sorted-key
UTF-8 JSON object with ONLY `payload_sha256` omitted (no marker/LF in the digest).
Writers derive this field without changing any caller semantic field. Readers
recompute it. If the digest doesn't match, readers report `integrity_mismatch`. The
record stays invalid permanently. Restarting Hermes doesn't clear it. This detects
redaction/corruption that leaves parseable JSON but changes meaning. It is not a
signature, secret, author identity, ordering key or tamper-proof authenticity
guarantee; anyone who can comment can recompute it. Different JSON whitespace/key
order with identical values retains the checksum.

Maximum complete marked body: 16,384 UTF-8 bytes, including marker/LF. Schema string
caps count Unicode code points; both field caps and the total byte cap apply.
Maximum criteria/evidence rows: 16; residual-risk entries: 8. The schemas carry all
other field caps. Required strings must contain a non-space character, except
`notes`, which may be empty or contain only spaces. Reject oversize before any
native call; never truncate evidence, IDs, JSON or write payloads.

### Text checks

Every string in a payload, including object keys and nested evidence, baseline and
residual-risk text, is checked in this order before anything is written. The first
failing check decides the error. Matching ignores case where stated.

| Check | Rejected pattern | Error | Ordinary text that is rejected |
| --- | --- | --- | --- |
| Control characters | Any character below U+0020, DEL (U+007F) or U+0080–U+009F, including newline and tab. | `control_character` | Any multi-line text. |
| Assignments (case-insensitive) | At a word start: letters or underscores ending in `api_key`, `api-key`, `apikey` or `token`, or the word `password` or `secret`; then optional spaces and `:` or `=`. Regex: `\b(?:[a-z_]*api[_-]?key\|[a-z_]*token\|password\|secret)\s*[:=]`. | `sensitive_input` | `token: none needed`, `Password = changeme` |
| Bearer (case-insensitive) | `bearer` at a word start, followed by whitespace. | `sensitive_input` | `The bearer of this change` |
| Private keys | `-----BEGIN `, any text, then `PRIVATE KEY-----`. | `sensitive_input` | — |
| Redaction marker (case-insensitive) | `[REDACTED]`. | `sensitive_input` | `key [REDACTED]` |
| Token prefixes (case-insensitive) | `sk-`, `ghp_` or `github_pat_` at a word start, followed by a letter, digit, `_` or `-`. | `sensitive_input` | `Model uses sk-learn` |
| Links | See below. | `unsafe_pointer` | `Result:confirmed`, `Note:see the runbook`, `See https://example.com/r, then rerun` |

A word start is a position not preceded by a letter, digit or `_`. For example
`client_secret: x` is not rejected by the assignment check, because `secret` is
not at a word start there.

**Links.** A link candidate is a scheme (`[A-Za-z][A-Za-z0-9+.-]*`) not preceded by
a letter, digit, `+`, `.`, `_` or `-`, then a colon, then one or more
non-whitespace characters. The candidate runs to the next whitespace, so trailing
punctuation is part of it. Each candidate must be a credential-free HTTPS host/path
pointer matching `^https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?(?:/[A-Za-z0-9/_.~-]*)?$`:
no user name, query, fragment, percent-encoding, uppercase scheme or other scheme.
Schemes without `//` count too: `data:text/plain,...`, `file:relative-path`,
`mailto:...` and `urn:...` are rejected. ISO UTC timestamps, clock times and prose
labels such as `Result: confirmed` are ordinary text. An unspaced label such as
`Result:confirmed` must be rewritten by the caller; it is never normalized silently.
The `pointer` fields also have a 512-character limit.

The link grammar deliberately allows only a small ASCII host/path set; private hostnames
and confidential path segments remain the caller's responsibility. Do not store raw
logs, transcripts or file contents. Prefer short reviewed summaries and safe links.
No pattern can prove that arbitrary encoded secrets are absent: these checks plus
exact readback are a bounded filter, not a universal scrubber. Rejected values never
appear in errors. Evidence is data; URLs are never fetched and files are never read.

## Identity, binding and provenance

Contract `record_id`: `oc_` + 32 lowercase hex digits. Observation `record_id`:
`oo_` + 32 lowercase hex digits. Callers choose stable non-secret identities (for
example, random UUID hex) once and keep them for retries. IDs are never generated
from timestamps, summary content, author or comment positions. To retry an
observation, send it again with the same `record_id`. There is no separate retry key.

Every record embeds literal `board` and `task_id`. A contract's `record_id` is the
identity named by every observation's `contract_id`. Contracts cannot be
superseded, changed or migrated. Criterion IDs are unique within the contract; array
order is part of its immutable payload. Exactly one immutable contract per task:
repeated identical payload/ID is a retry; any changed payload or different contract
ID is rejected even when the human-readable meaning seems equivalent.

The schema has no author/created-by/observed-by field. Each stored comment keeps its
Hermes author, creation time and actual body. Different profiles/times for
identical retries remain separate attribution occurrences, not conflicts; never
choose one authoritative caller profile. Missing provenance on an outcome record is
a diagnostic, not permission to use a payload identity. Comment creation time is not
observation time and never decides precedence. Comment IDs are optional
attribution only and cannot supply ordering. Do not fabricate IDs.

## Observation evidence and results

`observed_at` is explicit calendar-valid UTC to seconds; `environment` is required.
`artifact` identifies the actually observed delivered artifact and is required when
contract `requires_artifact` is true, otherwise may be null. This is a caller evidence
claim, not proof of deployment. Observe requires Kanban status `done` on a fresh
read; all other statuses reject without writing, including retries.

- Exact retries of a stored payload write nothing when the stored history is valid.
- New observations require `observed_at >= completed_at` when completion is known.
- **Delivery-time check for stored observations.** If the task was completed again
  after an observation was stored, that observation stays valid only if its comment
  was created before the current completion. Its `observed_at` must also be at or
  after the end of the latest completed run that ended at or before the comment.
  If Hermes reports no such run, or reports runs that can't be read, the history
  shows `completion_history_unavailable`.
- If status, completion time or latest completed run changes between the write and
  its readback, the write returns `write_unverified`, with `lifecycle_changed` when
  the history is otherwise valid.

Provide exactly one evidence row per criterion, no duplicate/unknown/missing IDs.
Rows with unobserved criteria use `finding: unknown` and explain the gap. `kind` is
`outcome`: pre-delivery verification by itself is not post-delivery outcome evidence.
Each row has a concise summary and optional safe pointer. A non-unknown finding
needs `{before, after, comparison, pointer}` baseline when its criterion declares
`requires_baseline`. Declare that flag when claiming measurable improvement.
Regression requires a baseline for every contradicted row regardless of that flag.
Residual risk is an explicit array, empty only when none is known; empty is not a
proof of zero risk. Validation checks completeness/consistency, not truth of evidence.

Result validity:

| Result | Evidence requirement |
| --- | --- |
| `confirmed` | Every criterion supported. |
| `partially_confirmed` | At least one supported and at least one contradicted/unknown. |
| `not_confirmed` | At least one contradicted. |
| `inconclusive` | At least one unknown, no contradicted. |
| `regressed` | At least one contradicted plus valid regression comparison below. |

The rules can overlap. For example, one supported row and one unknown row meet both
`partially_confirmed` and `inconclusive`. The plugin accepts the caller's choice if
its rule holds. It never picks a result itself.

`regression_of` must be null except for `regressed`. For regression it must name a
strict causal ancestor in this contract with result confirmed/partially_confirmed;
each newly contradicted criterion must have been supported in that ancestor. A
first failure or deterioration of a previously unknown criterion is not regression.
Baselines explain the comparable earlier/current environment/artifact behavior.
A later non-regression observation may confirm recovery; history is not erased and
`regressed` is not a permanently sticky state. Times do not order recovery.

## Predecessors, retries and concurrency

The head is the last observation in the chain, the one no other observation names
as its predecessor. First observation: explicit `predecessor: null`. Each later
genuine observation names the current head's observation ID (`latest` in replies).
Callers supply and retain this field along with the retry ID; a retry must never
silently recompute its predecessor or observation timestamp. The write preflight
recognizes an identical stored retry even if it is no longer the head; a changed
payload under an existing ID is a conflict. New stale predecessors are rejected.
Unknown contract IDs, invalid history or unsupported versions prevent new outcome
writes. There is no hidden durable lock, sequence counter or database.

Reconstruction groups complete parsed payloads by logical ID and preserves every
accepted comment occurrence and every distinct payload variant. Same ID/different
payload is `conflicting_payload`: never retain a first/last/sorted representative.
More than one contract ID is `multiple_contracts`; an observation without its sole
matching contract is `orphan_observation`. Build observation parent edges
independently of input position/time/comment IDs. Multiple first observations or
multiple children of any predecessor are `fork`; nonexistent parent is
`missing_predecessor`; parent loops including self-loops are `cycle`. These
invalidate history, even when a separate valid chain exists. Cross-contract parents
never constitute valid links. Diagnostics use an order-independent all-variant
policy:

- Build the union of predecessor edges across all observation variants. Identical
  edges are deduplicated, not counted as forks; forks count distinct child logical IDs.
  Report missing predecessors, forks and cycles in that union even alongside payload
  conflicts. This describes structural ambiguity, not a selected interpretation.
- With exactly one logical contract ID, check each matching observation variant
  against every variant of that contract. If any such check fails, report
  `invalid_evidence`; any observation variant naming another contract is orphaned.
  With zero/multiple contract IDs, observations are orphaned and contract-dependent
  evidence checks cannot run. Count contract identities, not retry/variant occurrences.
- Ancestry-dependent regression comparisons require a complete unambiguous observation
  chain: no graph errors and one payload per observation ID. Otherwise no chain/head
  or ancestry comparison is chosen; the existing structural/conflict diagnostics
  explain why. Independent evidence, binding, target and unfinished-status checks
  still run. A contract payload conflict does not choose a contract variant for evidence.

Diagnostic labels may be sorted for presentation; sorting must never select a head.
If no graph diagnostics and a sole contract exists, a unique root-to-head chain is
required. There is no automatic reconciliation operation.

Read-then-append is not atomic insertion uniqueness. Concurrent identical retries
may create multiple comments but one logical record. Concurrent different IDs on the
same head produce a fork; concurrent definitions can produce conflicts. A fresh
post-write read must diagnose all visible conflicts/forks. A write that lands after
that read can make later reads invalid. It doesn't make the earlier read wrong.
Never promise linearizability, physical exactly-once insertion or a permanent winner.

## Read diagnostics and state precedence

Inspect the actual comment list, never the duplicated worker-context prose.
Ordinary comments do not define outcomes. Any body starting `[hermes-outcome:` is
reserved: unsupported marker/version or malformed/sensitive/oversize payloads produce
visible diagnostics even alongside valid records. A probe-version record on a real
outcome task is unsupported, not silently upgraded.

**Comment row checks.** Validate the Kanban response structure BEFORE ignoring
ordinary comments: the comments container must be a list, each row an object and
each body a strictly UTF-8-encodable string. Unusable containers/rows/bodies are
`malformed_native_response`, including lone surrogates; never throw an uncaught
attribute/encoding exception or return clean untracked. For every reserved body,
including malformed and unsupported ones, author must be a nonblank UTF-8 string and
`created_at` a nonnegative integer (not a boolean); missing/malformed attribution
yields `missing_provenance`. Ordinary comments have no role in outcomes, so their
attribution isn't checked: a comment without a usable author or time doesn't
invalidate history or block writes. Rows failing either check are not decoded or
copied into occurrence views. Retain every occurrence of accepted parsed records,
including conflicting variants/retries; rejected rows produce safe diagnostic labels
only. Do not echo rejected bodies or credential-like text.

Limit each read to 1,024 comments and 2,097,152 total UTF-8 body bytes for
reconstruction. Count all comments, including unrelated comments and retries, and
count encodable bodies even when their attribution is missing or malformed. An
unencodable body cannot have a trusted byte count and independently invalidates
history. `history_limit` prevents partial reconstruction and blocks writes. Kanban
still loads the whole thread before this check: this is not an allocation sandbox,
pagination assumption or Kanban size guarantee. Surface overflow, no truncation.
All diagnostics suppress an unqualified `latest` result.

Stable precedence (report all diagnostics discoverable under the row-check and
all-variant rules above, not just a chosen winner; overflow prevents record
reconstruction):

1. Unusable rows/bodies, marked malformed/unsupported, conflicting/ambiguous, orphan,
   record provenance, target, evidence/regression or bounds errors =>
   `invalid_history`, latest null.
2. No outcome records AND no diagnostics => `untracked`, including empty threads.
3. Sole valid contract + Kanban status not done + no observations => `planned`.
   Stored observations on a currently unfinished task => invalid history with
   `observations_on_unfinished`, not a successful assessment.
4. Sole valid contract + Kanban done + no observations => `awaiting_observation`.
5. Kanban done + unique valid observation chain => head's explicit result.

`delivery_done`/`kanban_status` are separate Kanban facts. There is no `delivered`
outcome state: done without observation is awaiting observation. Invalid
history never undoes delivery. History diagnostic codes are `malformed_record`,
`unsupported_version`, `integrity_mismatch`, `record_limit`, `history_limit`,
`missing_provenance`, `malformed_native_response`, `target_mismatch`,
`conflicting_payload`, `multiple_contracts`, `orphan_observation`, `fork`,
`missing_predecessor`, `cycle`, `observations_on_unfinished`, `invalid_evidence`,
`invalid_regression` and, from the delivery-time check, `completion_history_unavailable`.
Details may identify safe logical record/criterion IDs, not rejected payloads.

## Tools and replies

Tool signatures:

- `outcome_define(board, task_id, contract)`
- `outcome_show(board, task_id)`
- `outcome_observe(board, task_id, observation)`
- `outcome_check(board, task_id, anchors={})`

`contract`/`observation` are full persisted-schema payloads EXCEPT `payload_sha256`,
which the writer derives (not accepted from the caller). Embedded `board` and
`task_id` must exactly match the resolved arguments. `anchors` takes optional
`integration`, `deployment` and `first_workflow` UTC times. No other arguments are
accepted.

### Board rules

If `HERMES_KANBAN_TASK`, `HERMES_KANBAN_RUN_ID` or `HERMES_KANBAN_DB` is set, the
tool is in a worker and requires `HERMES_KANBAN_BOARD`. If that variable is unset
or empty, every call returns `board_fence`, whatever `board` is; only fixing the
worker's environment helps. If it is set, a different `board` argument returns
`board_fence`; `board` may be omitted, and `HERMES_KANBAN_BOARD` is used.
Outside a worker, `board` is required (`board_required`). These checks run before
any Kanban call. Never translate paths, change environment pins, open a database or
fall back to another board. Pass the resolved board explicitly on every Kanban call,
and verify the returned task identity. Hermes's own worker restrictions on comments
still apply; the plugin does not weaken them.

### Call sequence

Show and check make one fresh task read and never write. Define and observe run the
input checks, read the task, and stop without writing on invalid history, target,
status, conflict or stale head. The write preflight also confirms that the new
comment keeps the thread within the count and byte limits. Then they append at
most one comment (task, body and board only) and read the task again. Identical
retries return without appending after a fresh reconstruction. There is no caller
author field or dispatch override. The authority boundary is described in the
[threat model](threat-model.md).

After a write, the stored body must equal the expected UTF-8 bytes exactly; it is
parsed with its comment provenance, the whole fresh history is reconstructed, and
the task, status, board and chain checks must still pass. A comment ID in Hermes's
reply is not proof of stored content; logical-ID matches alone are insufficient.
Changed redacted payloads, malformed/missing readback, fork/conflict, tool exception
or timeout after an attempted write yield `write_unverified` with safe diagnostics
and `may_have_persisted: true`. Never claim rollback, try an unsafe fallback, or
automatically repeat an uncertain append. A fresh show can diagnose stored damage,
but a matching logical ID in a valid history doesn't prove the caller's payload was
stored: another writer may hold that ID with a different payload. Compare the
complete stored payload, or make one explicit retry with the same complete payload
and ID: it returns `identical_retry` if that payload is stored, `conflict` if a
different payload holds the ID, or appends and verifies it if the ID is absent.
Failures during the first read or input checks write nothing and report
`may_have_persisted: false`. Kanban calls have no proven cancellable hard timeout:
never start detached retries or background write threads to simulate one.

### Reply fields

All four tools bound the entire UTF-8 JSON reply, including its envelope, to
32,768 bytes (`response_budget_bytes`). Successful replies are
`{"ok": true, "view": {...}}`; writes add `acknowledgment`, `record_id` and
`may_have_persisted`. Views contain:

- Board/task, Kanban status/delivery fact, state/action/suggestion, diagnostics,
  timing, unique `latest` ID or null, and record/observation/occurrence/conflict totals.
- Contract and up to eight recent observations, with identity/digest retained when
  payload detail cannot fit; `omitted_fields` names omitted payload fields.
- Up to 32 causal `chain` IDs and eight conflict summaries, each with logical ID,
  variant count, up to eight payload digests and an omitted-digest count.
- Up to 32 sorted `ambiguous_record_ids`: conflicting payload IDs, fork parents
  and children (no synthetic null parent), and competing contract IDs.
- Per-record provenance: occurrence count, up to four author/time samples of at
  most 512 encoded bytes each, and omitted-occurrence count. Top-level `omitted`
  gives exact omitted observation, chain, conflict and ambiguity-ID counts.

Write acknowledgments are `verified` (written and read back exactly) or
`identical_retry` (already stored; nothing written). `record_id` may differ from
`latest` for an old retry. `write_unverified` describes the operation, not a stored
outcome or task state. Complete records remain in the comments; replies omit raw
bodies and never choose an ambiguous winner. Read the thread for full evidence;
there is no automatic fetching or pagination.

### Error codes

Failed calls return
`{"ok": false, "error": CODE, "may_have_persisted": BOOL, "diagnostics": [...]}`.
`diagnostics` repeats the code, except for `write_unverified`, where it lists the
causes. Every code below except `write_unverified` means nothing was written.

`unsafe_pointer` replies also have a `hint` string that says how to correct labels
and links. It is fixed text: it never contains rejected input and doesn't identify
the field that failed. Branch on `error`, not on the hint's wording. No other reply
has a `hint`.

| Code | Cause | What to do |
| --- | --- | --- |
| `invalid_arguments` | Arguments aren't an object, or include a name other than `board`, `task_id` and the tool's `contract`, `observation` or `anchors`. | Remove the extra argument, for example an `author` field. |
| `board_required` | `board` is missing outside a worker, or isn't a slug (lowercase letters, digits, `_` and `-`, up to 64 characters). | Pass the board slug. |
| `board_fence` | In a Kanban worker, `HERMES_KANBAN_BOARD` is unset, or it is set and differs from `board`. | If it is unset, fix the worker's environment before retrying; no `board` value helps. If it differs, omit `board` or pass the worker's own board. A worker can't use another board. |
| `task_required` | `task_id` is missing or isn't a task ID (letters, digits, `_ . : -`, up to 128 characters). | Pass the task ID. |
| `invalid_anchors` | `anchors` isn't an object, or has a key other than `integration`, `deployment` or `first_workflow`. | Use only those keys. |
| `invalid_timestamp` | An anchor value isn't a valid UTC time such as `2026-12-18T21:00:00Z`. | Fix the time. |
| `malformed_record` | The payload isn't an object, has the wrong `type` for the tool, includes `payload_sha256`, fails the schema (missing or extra field, wrong type, too long, blank, bad ID, nonexistent date) or repeats a criterion ID. | Compare the payload with the field tables in the README and the [schemas](../schemas/). |
| `unsupported_version` | `version` isn't the integer `1`. | Send `"version": 1`. |
| `noninteger_number` | A number with a fraction (including `1.0`) appears anywhere. | Use integers. |
| `nesting_limit` | The payload is nested deeper than 12 levels. | Remove the extra nesting; the schema needs far less. |
| `control_character` | A string contains a control character, such as a newline or tab. | Keep each string on one line. |
| `sensitive_input` | A string matches a credential pattern in [text checks](#text-checks). | Reword it, for example `no access key needed` instead of `token: none needed`. |
| `unsafe_pointer` | A string contains a link candidate that isn't a plain HTTPS link; see [text checks](#text-checks). | Use `https://host/path` without query or fragment, put a space after links, and write `Label: value` with a space. The reply's `hint` summarizes this; check every string. |
| `target_mismatch` | The payload's `board` or `task_id` differs from the arguments, or Hermes returned a different task. | Use the same board and task in both places. |
| `record_limit` | The stored comment would exceed 16,384 UTF-8 bytes. | Shorten text; link to details instead. |
| `native_failure` | Hermes couldn't read the task: unknown board or task, or another Kanban error. | Check with `hermes kanban --board BOARD show TASK_ID`. |
| `malformed_native_response` | Hermes returned a task reply in an unexpected shape. | Check the Hermes version against [compatibility](packaging.md#compatibility). |
| `unfinished_task` | `outcome_observe` was called while the task isn't `done`. | Finish the task through Kanban first. |
| `invalid_history` | The stored history has diagnostics, or the new record would add one: evidence that doesn't cover every criterion, a result whose rule isn't met, a missing required artifact or baseline, or an invalid regression. | Run `outcome_show`. Fix the payload if it is the cause. Existing damage blocks writes; there is no repair tool, so investigate the listed diagnostics. |
| `history_limit` | The new record would take the thread past 1,024 comments or 2,097,152 bytes of comment text. Every comment on the task counts. The record isn't written. (A thread already past the limit returns `invalid_history`, and `outcome_show` lists `history_limit`.) | If the task already has 1,024 comments, no further outcome record fits. Otherwise the record is too large for the remaining byte budget: a shorter record may fit, so shorten its text and send it again. |
| `completion_history_unavailable` | On a write, the runs in Hermes's task reply are missing or malformed, whatever the task's status: `outcome_define` on a task that isn't `done` can return it too. Or the task is `done` but Hermes reports no completed run to anchor its completion time. | Inspect the task's runs as well as its status with `hermes kanban --board BOARD show TASK_ID`. Missing or malformed runs point to the Hermes reply; check the version against [compatibility](packaging.md#compatibility). A `done` task with no completed run should be completed through Kanban. |
| `conflict` | The `record_id` is stored with a different payload, or the task already has a different contract. Your payload wasn't written. | Run `outcome_show` and compare the stored record with yours. If you changed a retry by mistake, resend the original payload unchanged. Use a new `record_id` only for a genuinely new observation. Contracts can't be replaced. |
| `unknown_contract` | The task has no contract, or `contract_id` doesn't match it. | Define the contract first, or fix `contract_id`. |
| `stale_predecessor` | `predecessor` isn't the current `latest`. | Run `outcome_show` and use its `latest`. |
| `pre_delivery_observation` | `observed_at` is earlier than the task's completion time. | Record the time you actually observed the delivered result. |
| `write_unverified` | A comment was attempted, but its readback didn't verify. `may_have_persisted` is `true`. `diagnostics` gives the causes, such as `readback_mismatch`, `lifecycle_changed`, `native_failure`, `operation_failure` or a history diagnostic. | Run `outcome_show` before anything else, and act on any diagnostics first. Finding the `record_id` in a valid history doesn't prove your payload was stored. Compare the complete stored payload, or resend the identical payload and ID once: `identical_retry` means it is stored, `verified` means it was absent and is now written, `conflict` means a different payload holds that ID. Never change its `record_id`, and don't resend in a loop. |
| `operation_failure` | An unexpected error happened before any write. | Retry once. If it persists, report it with the Hermes version and plugin commit. |

`unknown_tool` and `native_tool_forbidden` are internal guards that the four
registered tools can't trigger.

## Timing and check actions

`timing` has descriptive `observe_when`, nullable absolute UTC `deadline`, nullable
`anchor` (done/integration/deployment/first_workflow) and delay in seconds. Anchor
null requires delay null; a declared anchor requires a nonnegative integer delay.
Use only the task's known completion time for done, or explicit validated anchor
input to this call, reported as caller-supplied evidence. Missing anchors stay
unknown; never infer deployment/integration from task done, comment time or the
last 50 events. Check doesn't store anchors; callers must resupply them each time.
If deadline and known anchor+delay both exist, use the earlier due instant. Compare
to current UTC: earlier than due is `not_due`, exactly equal is `due`, strictly later
is `overdue`; no known bound is `due_time_unknown`. Only awaiting-observation tasks
have observation overdue attention. Observed tasks do not become overdue just because
an old deadline passed; repeat observation cadence is not part of this protocol.

Timing is total over the supported calendar-valid UTC range (years 0001–9999) and
nonnegative schema delay range. Check available calendar range before adding a
delay; never clamp a derived bound or fabricate a year-10000 timestamp. If a known
anchor+delay exceeds the representable range, return the separate nonfatal
`timing_diagnostics: ["derived_due_out_of_range"]`, retaining the anchor source.
Every representable absolute deadline is earlier than that derived bound, so use
that deadline normally when present. Without another bound, return `not_due` with
`due_at: null` and the message `awaiting observation; not_due; derived due time
outside supported UTC range`: the instant is known to be later than every supported
UTC clock value, not an unknown anchor. Ordinary/missing/nonapplicable timing has
an empty `timing_diagnostics` array. These diagnostics do not invalidate stored
history, change the outcome state/action or prevent define/retry/readback; all
stored records remain readable without narrowing their timestamp schema.
Formatting of representable due instants always retains the four-digit UTC year.

| State | Action / suggestion |
| --- | --- |
| untracked, planned, confirmed | `NO_ACTION_REQUIRED` (confirmed retains residual risks). |
| awaiting_observation | `OBSERVATION_REQUIRED`; show known due status or `awaiting observation; due time unknown`. |
| partially_confirmed, not_confirmed, regressed, inconclusive | `FOLLOWUP_SUGGESTED`; text suggests investigating gaps/regression or collecting missing evidence. |
| invalid_history | `HISTORY_ATTENTION`; inspect diagnostics, no invented successful outcome or automatic reconciliation. |

Suggestions never create, link, reopen, assign, block, complete or schedule tasks.
Ordinary Kanban work and history remain intact if the outcome plugin is removed.
