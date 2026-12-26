# SPDX-License-Identifier: GPL-3.0-or-later
"""The test image refuses a Hermes ref that differs from its pinned commit before running it."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FETCH = ROOT / "docker/fetch-hermes.sh"


def git_env(home: Path) -> dict[str, str]:
    """Run Git without host configuration or identity."""
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "LC_ALL": "C",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}


class HermesPinTests(unittest.TestCase):
    def test_fetch_refuses_wrong_missing_or_short_commit_before_checkout(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as tmp:
            base = Path(tmp)
            env = git_env(base)
            source = base / "source"

            def git(*args):
                return subprocess.run(["git", "-C", str(source), *args], env=env, check=True,
                                      capture_output=True, text=True).stdout.strip()

            source.mkdir()
            git("init", "-q")
            (source / "marker.py").write_text("raise SystemExit('fetched code ran')\n")
            git("add", "marker.py")
            git("commit", "-q", "-m", "release")
            git("tag", "-a", "v1", "-m", "release")
            commit = git("rev-parse", "HEAD")

            def fetch(name, expected):
                dest = base / name
                result = subprocess.run(["sh", str(FETCH), source.as_uri(), "v1", expected, str(dest)],
                                        env=env, capture_output=True, text=True, timeout=60)
                return result, dest

            result, dest = fetch("good", commit)
            self.assertEqual(result.returncode, 0, result.stderr)
            head = subprocess.run(["git", "-C", str(dest), "rev-parse", "HEAD"], env=env,
                                  capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(head, commit)
            self.assertTrue((dest / "marker.py").is_file())

            result, dest = fetch("wrong", "0" * 40)
            self.assertEqual(result.returncode, 1)
            self.assertIn(f"resolved to {commit}, expected {'0' * 40}; refusing", result.stderr)
            self.assertFalse((dest / "marker.py").exists())

            for name, expected in (("empty", ""), ("short", commit[:12]),
                                   ("upper", commit.upper()), ("long", commit + "0")):
                with self.subTest(pin=name):
                    result, dest = fetch(name, expected)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("HERMES_COMMIT must be the full 40-character", result.stderr)
                    self.assertFalse(dest.exists())

    def test_image_checks_the_pin_before_hermes_code_and_matches_ci(self):
        dockerfile = (ROOT / "docker/Dockerfile").read_text()
        lines = dockerfile.splitlines()
        fetch = next(i for i, line in enumerate(lines) if line.startswith("RUN sh /opt/fetch-hermes.sh "))
        self.assertIn('"$HERMES_REF" "$HERMES_COMMIT" /opt/hermes', lines[fetch + 1])
        self.assertEqual(sum("/opt/hermes" in line for line in lines[:fetch]), 0)
        self.assertLess(fetch, next(i for i, line in enumerate(lines) if "pm.build_env" in line))
        (ref,) = re.findall(r"^ARG HERMES_REF=(\S+)$", dockerfile, re.M)
        (commit,) = re.findall(r"^ARG HERMES_COMMIT=([0-9a-f]{40})$", dockerfile, re.M)
        workflow = (ROOT / ".github/workflows/verify.yml").read_text()
        self.assertIn(f"- ref: {ref}\n            commit: {commit}\n", workflow)
        documented = re.findall(r"^\| `(v\S+)` \| `([0-9a-f]{40})` \|$", (ROOT / "docs/packaging.md").read_text(), re.M)
        self.assertEqual(re.findall(r"^ +- ref: (\S+)\n +commit: ([0-9a-f]{40})$", workflow, re.M), documented)
        self.assertEqual(workflow.count('--build-arg HERMES_COMMIT="$HERMES_COMMIT"'), 2)
        self.assertIn("!docker/fetch-hermes.sh", (ROOT / ".dockerignore").read_text())


if __name__ == "__main__":
    unittest.main()
