# Packaging, compatibility, removal and recovery

Installation and tool selection are in the [README](../README.md#install). This page
covers what the plugin ships, which Hermes versions are tested, and how to remove
or recover it.

## What ships

This is a Hermes **directory plugin**, not a pip entry-point package. The root
`plugin.yaml`, `__init__.py`, the relative `hermes_outcome_loop` package and the
fixed JSON schemas ship together. Registration exposes four tools in toolset
`outcome`, with no hook or built-in tool override. Runtime dependencies are declared
in the manifest: `jsonschema>=4.25.1,<5` and `referencing==0.37.0`. The bounded
JSON Schema range lets Hermes's dependency manager keep its own reviewed version
instead of blocking updates on an older plugin pin. There is no plugin database or
migration.

## Compatibility

Tested on Linux with Python 3.14 against these official Hermes releases, each
pinned to its exact commit:

| Release | Commit |
| --- | --- |
| `v0.22.2` | `d923a5eb487a17c0a68801bba9ef0f56c81040a8` |
| `v0.23.6` | `a6d60eda2aa6d0bf59189a79647ca8e35600a141` |
| `v1.0.7` | `364f6582025d4c9c85690e1030924699f175b02d` |
| `v1.1.1` | `4f19896848cf7d09d934ec99c12f1c2e6c7de6ec` |

Only these releases are tested; versions between or after them are not. CI runs the
full test suite against every listed release on each pull request, push to `main`,
Monday schedule and manual dispatch. Each build checks that the release resolves to
the listed commit before running any Hermes code, stops if it doesn't, and checks
the built commit again afterwards. CI also confirms that a release paired with the
wrong commit is refused at that point. The required `repository-verify` check
passes only when every release and that mismatch check pass. Upstream Hermes `main`
is also tested every Monday and on manual dispatch, at the commit `main` points to
when the run starts, as an early warning rather than a supported target. Test logs report the
exact Hermes revision. Other operating systems are untested.

The tests load the plugin from source into a disposable profile. They don't run
`hermes plugins install`, the dependency consent step or a live session, and they
don't promise that install, enable or remove work offline; preparing dependencies
may need the network.

The options that the README and this page pass to `plugins install`, `enable`,
`list`, `doctor`, `disable` and `remove` exist in `v0.22.2`, `v0.23.6` and
`v1.0.7`; they haven't been checked separately on `v1.1.1`. Those commands were
also run once by hand on `v1.0.7` in a disposable profile. On that release,
`install` failed with a download error without network access, because it prepares
the plugin's Python environment, and `plugins list --user --json` also listed the
official plugins Hermes adds to a new profile; look for the `hermes-outcome-loop`
entry.

## Disable or remove

Use the same `-p PROFILE` you installed with. Before you remove the plugin, make
sure you have the full commit SHA it was installed from; see
[find the installed commit](#find-the-installed-commit). Removal deletes the
record that holds it.

```sh
hermes -p PROFILE plugins disable hermes-outcome-loop
hermes -p PROFILE plugins remove hermes-outcome-loop
hermes -p PROFILE plugins list --user --json
```

Disabling takes effect in new sessions; restart a gateway for that profile if you
run one. After removal, `list` no longer shows the plugin. Removing the plugin
keeps every outcome comment and all task history on the board: they are ordinary
Kanban comments, and Kanban stays the record. Don't delete board data to clean up.

## Recover

If the plugin fails to load, run `hermes -p PROFILE plugins list` and
`hermes -p PROFILE plugins doctor hermes-outcome-loop`, then disable it. Keep the
error text and the full installed commit SHA. To recover, remove the plugin and
install a complete reviewed commit again with the install commands in the README,
and don't patch Hermes. Removing files doesn't unload code that's already running,
so start a new session.

A missing schema, missing dependency or failed registration is a loading error,
not an outcome assessment. See [the threat model](threat-model.md) for what the
plugin can and can't do once loaded.

### Find the installed commit

`plugins list --user --json` shows only the first eight characters of the commit
in `source` (`"git pinned@1a2b3c4d"`), and `plugins install --ref` refuses a short
SHA. Use the full SHA you noted at install. To confirm it, or to find it for an
existing install, read the profile's install record before you remove anything:

1. `hermes profile show PROFILE` prints the profile's `Path`.
2. Open `PATH/plugins/.install-metadata.json` (read it; don't edit it). The
   `hermes-outcome-loop` entry has `"pinned": true` and the full SHA in
   `"revision"`.
3. Check that its first eight characters match `source` in
   `plugins list --user --json`.

If the plugin is already removed and you didn't keep the full SHA, don't try to
work it out from the eight characters. Review and choose a full commit SHA again, as
for a first install.
