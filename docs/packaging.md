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

Tested on Linux with Python 3.14 against the official Hermes release set by
`HERMES_REF` in
[docker/Dockerfile](https://github.com/vice-magus-faolan/hermes-outcome-loop/blob/main/docker/Dockerfile)
(currently `v0.22.2`).
CI tests that release on every pull request and push to `main`, and tests both that
release and upstream Hermes `main` every Monday and on manual dispatch. Test logs
report the exact Hermes revision. Other operating systems are untested.

The tests load the plugin from source into a disposable profile. They don't run
`hermes plugins install`, the dependency consent step or a live session, and they
don't promise that install, enable or remove work offline; preparing dependencies
may need the network.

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
