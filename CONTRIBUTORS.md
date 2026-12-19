# Contributors and provenance

SPDX-License-Identifier: GPL-3.0-or-later

The repository's author is vice-magus-faolan
(`vice-magus-faolan@users.noreply.github.com`). Parts of the source were drafted
and reviewed with AI agent profiles, such as the `faolan` agent profile, under
vice-magus-faolan's direction. Agent profiles are not additional authors or
copyright holders. Git history records the actual contributions.

No third-party implementation source is vendored into the plugin. Hermes is an
external runtime, not included in the distribution. Schema validation uses the
separately declared `jsonschema` and `referencing` dependencies and their own
licenses. The test image acquires pinned public Hermes source and dependencies;
it is a verification environment, not the plugin release artifact.
