import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import release_manifest


class ReleaseManifestTests(unittest.TestCase):
    def test_platform_asset_hash_is_reused_in_manifest_and_checksum_file(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            asset = dist / "GeminiDesk-2.0.0-Windows-x64-Setup.exe"
            data = b"test release asset"
            asset.write_bytes(data)

            args = [
                "release_manifest.py", "--version", "2.0.0", "--dist-dir", directory,
                "--base-url", "https://example.test/v2.0.0",
            ]
            with (
                mock.patch.object(sys, "argv", args),
                mock.patch.dict(os.environ, {"UPDATER_SIGNING_PRIVATE_KEY": ""}),
                mock.patch.object(release_manifest, "sha256_file", wraps=release_manifest.sha256_file) as hash_file,
            ):
                release_manifest.main()

            hash_file.assert_called_once_with(asset)
            digest = hashlib.sha256(data).hexdigest()
            manifest = json.loads((dist / "latest.json").read_text())
            self.assertEqual(manifest["artifacts"]["windows-x86_64"]["sha256"], digest)
            self.assertEqual((dist / "SHA256SUMS.txt").read_text(), f"{digest}  {asset.name}\n")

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
            (Path(directory) / "GeminiDesk-1.0.2-Linux-x86_64.AppImage").write_bytes(b"asset")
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

    def test_empty_updater_release_does_not_replace_existing_metadata(self):
        generator = Path(__file__).with_name("release_manifest.py")
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            (dist / "GeminiDesk-1.0.0-Linux-x86_64.AppImage").write_bytes(b"wrong version")
            manifest = dist / "latest.json"
            signature = dist / "latest.json.sig"
            manifest.write_text("old manifest")
            signature.write_text("old signature")
            result = subprocess.run(
                [
                    sys.executable, str(generator), "--version", "2.0.0",
                    "--dist-dir", directory, "--base-url", "https://example.test/v2.0.0",
                ],
                capture_output=True, text=True,
                env={**os.environ, "UPDATER_SIGNING_PRIVATE_KEY": ""},
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no updater artifacts match GeminiDesk version 2.0.0", result.stderr)
            self.assertEqual(manifest.read_text(), "old manifest")
            self.assertEqual(signature.read_text(), "old signature")


if __name__ == "__main__":
    unittest.main()
