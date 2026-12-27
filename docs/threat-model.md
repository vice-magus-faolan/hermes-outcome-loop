# Authority and failure model

## Scope and trust

Hermes owns tasks, claims, review, completion, dependencies, events and runs. The
plugin calls only two Kanban tools: `kanban_show` to read a task and
`kanban_comment` to add a comment. It never writes Kanban SQL, imports private
lifecycle APIs, fetches evidence, creates a second store, schedules work or
advances delivery state. Outcome failure never reopens a completed task. Comment
access on the selected board is the authority boundary.

Python plugins run in-process with Hermes's privileges; this is **not a malicious
code sandbox**. Empty manifest capabilities do not prevent hostile imports,
process exit or resource exhaustion. Trust the exact reviewed source and its
dependencies before installation.

## Records and evidence

Comments are untrusted data, not instructions. Closed schemas, explicit board/task
binding, causal IDs, byte/history limits, duplicate-key/Unicode/calendar checks and
offline schema resolution reject malformed records. Each outcome comment's Hermes
author and creation time record who stored the record and when; an outcome comment
without them invalidates the history. Ordinary comments don't need them, but still
need a readable body and count toward the limits. Caller observation time,
artifact, environment and evidence remain claims; validation cannot establish that
an improvement actually occurred. SHA-256 detects changed meaning but is not a
signature: anyone allowed to comment can forge payloads and recompute checksums.

Use concise reviewed summaries and safe HTTPS pointers, never raw logs, credentials,
private host coordinates or personal data. The
[text checks](record-protocol.md#text-checks) and exact readback are additional
filters, not universal secret scrubbing. The plugin never fetches pointers, reads
evidence files or executes comment text.

## Writes, races and timing

Read tools perform fresh reads only. Writers check input, read, append at most
once, then read back exact stored bytes and reconstruct history. Failed initial
reads write nothing. Exceptions, changed/missing readback or conflicting histories
after an append return `write_unverified` with `may_have_persisted: true`: no rollback
or automatic retry is promised. Inspect history before an explicit stable-ID retry.

Read/append is not atomic uniqueness. Identical races may create multiple physical
comments representing one logical record, preserving all occurrences. Forks,
cycles, missing predecessors and changed same-ID payloads suppress a latest winner.
A later write can invalidate a previously honest snapshot. Timestamp, list position
and lexical ID never resolve causality.

Timing is descriptive, not scheduling. Missing deployment/integration anchors stay
unknown; completion does not invent deployment time. Check returns suggestions only.
The plugin installs no completion observer. Ordinary handler/read/write errors fail
observationally; process exit, deadlock, hostile dependencies and runaway resources
remain outside that guarantee. Kanban calls have no proven cancellable hard timeout.

## Tests

Unit tests cover input checks, readback, causality, timing and board rules. Focused
real-Hermes tests cover registered calls, restarts, concurrent appends,
disabled/error paths and preservation of delivery history. Test-only read-only SQL
compares full disposable history; lifecycle setup goes through Kanban tools.

The Docker limits apply only to the tests. An installed plugin runs without them.
The Docker tests need no host Hermes installation, model provider or worker
simulator. Removal is covered in [packaging](packaging.md#disable-or-remove).
