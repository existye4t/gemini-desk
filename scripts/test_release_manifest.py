import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ReleaseManifestTests(unittest.TestCase):
    def test_reused_dist_directory_only_selects_requested_version(self):
        generator = Path(__file__).with_name("release_manifest.py")
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            for name in (
                "GeminiDesk-1.0.0-Linux-x86_64.AppImage",
                "GeminiDesk-1.0.0-macOS-Intel.dmg",
                "GeminiDesk-2.0.0-Linux-x86_64.tar.gz",
                "GeminiDesk-2.0.0-Windows-x64-Setup.exe",
            ):
                (dist / name).write_bytes(name.encode())
            subprocess.run(
                [
                    sys.executable, str(generator), "--version", "v2.0.0",
                    "--dist-dir", directory, "--base-url", "https://example.test/v2.0.0",
                ],
                check=True, capture_output=True, text=True,
                env={**os.environ, "UPDATER_SIGNING_PRIVATE_KEY": ""},
            )
            manifest = json.loads((dist / "latest.json").read_text())
            self.assertEqual(manifest["version"], "2.0.0")
            artifacts = manifest["artifacts"]
            self.assertEqual(set(artifacts), {"linux-x86_64", "windows-x86_64"})
            self.assertEqual(artifacts["linux-x86_64"]["filename"], "GeminiDesk-2.0.0-Linux-x86_64.tar.gz")
            self.assertEqual(artifacts["windows-x86_64"]["filename"], "GeminiDesk-2.0.0-Windows-x64-Setup.exe")

    def test_reused_dist_has_no_stale_signature_after_unsigned_generation(self):
        generator = Path(__file__).with_name("release_manifest.py")
        with tempfile.TemporaryDirectory() as directory:
            signature = Path(directory) / "latest.json.sig"
            signature.write_text("old signature")
            subprocess.run(
                [
                    sys.executable, str(generator), "--dist-dir", directory,
                    "--base-url", "https://example.test/release",
                ],
                check=True, capture_output=True, text=True,
                env={**os.environ, "UPDATER_SIGNING_PRIVATE_KEY": ""},
            )
            self.assertTrue((Path(directory) / "latest.json").exists())
            self.assertFalse(signature.exists())


if __name__ == "__main__":
    unittest.main()
