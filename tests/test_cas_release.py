"""Local CAS identity/publishing regression tests; no GitHub or registry calls."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
APP = "ghcr.io/espressosystems/chain-adjacent-service@sha256:" + "b" * 64


class CasReleaseTagTests(unittest.TestCase):
    def tag(self, config_hash="a" * 64, run="123456789", attempt="1", app=APP):
        result = subprocess.run(
            ["bash", str(ROOT / "scripts/cas-release-tag.sh"), "apechain-mainnet",
             app, config_hash, run, attempt],
            check=True, capture_output=True, text=True,
        )
        return result.stdout.strip()

    def test_config_only_changes_and_reruns_have_distinct_identities(self):
        tags = {
            self.tag(), self.tag(config_hash="c" * 64),
            self.tag(run="123456790"), self.tag(attempt="2"),
        }
        self.assertEqual(len(tags), 4)
        self.assertEqual(self.tag(), self.tag())

    def test_app_changes_have_distinct_identities(self):
        self.assertNotEqual(self.tag(), self.tag(app=APP.replace("b" * 64, "c" * 64)))

    def test_digest_input_produces_valid_bounded_docker_tag(self):
        tag = self.tag(run="18446744073709551615", attempt="1234567890")
        self.assertRegex(tag, r"^[a-z0-9][a-z0-9-]*$")
        self.assertLessEqual(len(tag), 128)

    def test_invalid_or_unbounded_identity_is_rejected(self):
        for chain, config_hash, run, attempt in [
            ("apechain/mainnet", "a" * 64, "1", "1"),
            ("apechain-mainnet", "not-a-hash", "1", "1"),
            ("apechain-mainnet", "a" * 64, "1", "0"),
            ("a" * 128, "a" * 64, "1", "1"),
        ]:
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/cas-release-tag.sh"), chain,
                 APP, config_hash, run, attempt], capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")


class ReleasePublisherTests(unittest.TestCase):
    def publish(self, immutable, exists, upload_fails=False):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            mock_gh = directory / "gh"
            mock_gh.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "with open(os.environ['GH_LOG'], 'a') as log:\n"
                "    log.write(json.dumps(sys.argv[1:]) + '\\n')\n"
                "exists = os.environ['GH_RELEASE_EXISTS'] == '1'\n"
                "command = sys.argv[1:3]\n"
                "if command == ['release', 'view']: sys.exit(0 if exists else 1)\n"
                "if command == ['release', 'create'] and exists: sys.exit(1)\n"
                "if command == ['release', 'upload'] and os.environ['GH_UPLOAD_FAILS'] == '1': sys.exit(1)\n"
            )
            mock_gh.chmod(0o755)
            measurements = directory / "measurements.json"
            measurements.write_text(json.dumps({"chain": "apechain-mainnet", "pcr0": "abc"}))
            config = directory / "committed-config.json"
            config.write_text("{}")
            log = directory / "gh.jsonl"
            env = {
                **os.environ, "PATH": f"{directory}:{os.environ['PATH']}",
                "GH_LOG": str(log), "GH_RELEASE_EXISTS": "1" if exists else "0",
                "GH_UPLOAD_FAILS": "1" if upload_fails else "0",
                "GITHUB_REPOSITORY": "example/tee-image-builder", "GITHUB_SHA": "abc123",
                "GITHUB_ENV": str(directory / "github.env"),
                "TMPDIR": str(directory),
            }
            env.pop("RELEASE_IMMUTABLE", None)
            if immutable:
                env["RELEASE_IMMUTABLE"] = "true"
            result = subprocess.run(
                ["bash", str(ROOT / "scripts/publish-nitro-release.sh"), "build-tag",
                 "CAS build", str(measurements), str(config)],
                env=env, capture_output=True, text=True,
            )
            self.assertTrue(log.exists(), result.stderr)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            return result, calls

    def test_cas_creates_and_uploads_without_clobber(self):
        result, calls = self.publish(immutable=True, exists=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call[:2] for call in calls],
                         [["release", "create"], ["release", "upload"], ["release", "edit"]])
        self.assertIn("--draft", calls[0])
        self.assertNotIn("--clobber", calls[1])
        self.assertIn("--draft=false", calls[2])

    def test_failed_asset_upload_keeps_new_release_draft(self):
        result, calls = self.publish(immutable=True, exists=False, upload_fails=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([call[:2] for call in calls], [["release", "create"], ["release", "upload"]])
        self.assertIn("--draft", calls[0])
        self.assertNotIn("--clobber", calls[1])

    def test_cas_collision_never_edits_or_uploads_existing_assets(self):
        result, calls = self.publish(immutable=True, exists=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([call[:2] for call in calls], [["release", "create"]])

    def test_other_callers_retain_existing_release_update_behavior(self):
        result, calls = self.publish(immutable=False, exists=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call[:2] for call in calls],
                         [["release", "view"], ["release", "edit"], ["release", "upload"]])
        self.assertIn("--clobber", calls[-1])

    def test_other_callers_retain_new_release_behavior(self):
        result, calls = self.publish(immutable=False, exists=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call[:2] for call in calls],
                         [["release", "view"], ["release", "create"], ["release", "upload"]])
        self.assertIn("--clobber", calls[-1])


class CasWorkflowPublishTests(unittest.TestCase):
    def publish(self, digest):
        """Exercise the actual Publish shell block with Docker/publisher mocked."""
        workflow = (ROOT / ".github/workflows/cas.yml").read_text()
        script = workflow.split("      - name: Publish\n", 1)[1]
        script = script.split("        run: |\n", 1)[1].split("\n      - name: Summary\n", 1)[0]
        script = textwrap.dedent(script)
        values = {
            "env.CHAIN": "apechain-mainnet", "env.EIF_TAG": "example/cas:unique-tag",
            "env.CAS_IMAGE_PATH": APP, "env.CAS_IMAGE_TAG": "b" * 64,
            "env.PCR0": "01", "env.PCR1": "02", "env.PCR2": "03",
            "env.ENCLAVE_HASH": "0x04", "env.CONFIG_HASH": "a" * 64,
            "env.ENFORCE_CONFIG": "true", "github.server_url": "https://github.com",
            "github.repository": "example/tee-image-builder", "github.run_id": "123",
            "github.sha": "abc123",
        }
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            config = directory / "config.json"
            config.write_text('{"public": true}')
            values["env.CONFIG_PATH"] = str(config)
            script = re.sub(r"\$\{\{\s*(.*?)\s*\}\}", lambda match: values[match[1]], script)
            script = script.replace("/tmp/measurements.json", str(directory / "measurements.json"))
            script = script.replace("/tmp/committed-config.json", str(directory / "committed-config.json"))
            publisher = directory / "publisher.sh"
            publisher.write_text('cp "$3" "$MEASUREMENTS_COPY"\n')
            script = script.replace("bash scripts/publish-nitro-release.sh", f"bash {publisher}")
            docker = directory / "docker"
            docker.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "if sys.argv[1:4] == ['buildx', 'imagetools', 'inspect']:\n"
                "    print(json.dumps({'digest': os.environ['MOCK_DIGEST']}))\n"
            )
            docker.chmod(0o755)
            measurements_copy = directory / "published.json"
            env = {
                **os.environ, "PATH": f"{directory}:{os.environ['PATH']}",
                "TMPDIR": str(directory), "MOCK_DIGEST": digest,
                "MEASUREMENTS_COPY": str(measurements_copy),
                "GITHUB_ENV": str(directory / "github.env"), "GITHUB_RUN_ATTEMPT": "2",
                "RELEASE_TAG": "unique-tag", "EIF_TAG": "example/cas:unique-tag",
                "EIF_IMAGE_NAME": "example/cas", "ENFORCE_CONFIG": "true",
            }
            result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script],
                                    env=env, capture_output=True, text=True)
            measurements = json.loads(measurements_copy.read_text()) if measurements_copy.exists() else None
            return result, measurements

    def test_release_records_pushed_runner_digest_and_attempt(self):
        result, measurements = self.publish("sha256:" + "d" * 64)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(measurements["runner-image-pinned"], "example/cas@sha256:" + "d" * 64)
        self.assertEqual(measurements["build-run-attempt"], "2")
        self.assertIs(measurements["enforce-config"], True)

    def test_invalid_registry_digest_prevents_release_publication(self):
        result, measurements = self.publish("not-a-digest")
        self.assertNotEqual(result.returncode, 0)
        self.assertIsNone(measurements)


if __name__ == "__main__":
    unittest.main()
