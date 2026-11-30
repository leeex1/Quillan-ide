from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from scripts import opencode_path

ROOT = Path(__file__).resolve().parents[1]
IDE_HTML = ROOT / "quillancode" / "web" / "ide.html"
MAIN_JS = ROOT / "desktop" / "main.js"
CONFIG_PY = ROOT / "quillancode" / "config.py"


class IDEHardeningTests(unittest.TestCase):
    def test_all_inputs_disable_native_autofill(self) -> None:
        html = IDE_HTML.read_text(encoding="utf-8")
        tag_count = html.count("<input") + html.count("<textarea")
        self.assertGreater(tag_count, 0)
        self.assertEqual(html.count('autocomplete="off"'), tag_count)

    def test_editor_renders_real_textarea_text(self) -> None:
        html = IDE_HTML.read_text(encoding="utf-8")
        self.assertIn("#highlight{display:none!important", html)
        self.assertIn("-webkit-text-fill-color:#dce9ff!important", html)
        self.assertIn("caret-color:#19e3d1", html)

    def test_favicon_404_is_suppressed(self) -> None:
        html = IDE_HTML.read_text(encoding="utf-8")
        self.assertIn('rel="icon" href="data:,"', html)

    def test_electron_waits_for_server_before_loading_ide(self) -> None:
        js = MAIN_JS.read_text(encoding="utf-8")
        self.assertIn("const http = require('http');", js)
        self.assertIn("function waitForServer(", js)
        self.assertIn("function loadIDEWhenReady(", js)
        self.assertIn("loadIDEWhenReady(port);", js)
        self.assertNotIn("setTimeout(() => mainWindow.loadURL", js)


class ConfigHardeningTests(unittest.TestCase):
    def test_config_reader_accepts_utf8_bom(self) -> None:
        source = CONFIG_PY.read_text(encoding="utf-8")
        self.assertIn('candidate.read_text(encoding="utf-8-sig")', source)


class OpenCodeResolverTests(unittest.TestCase):
    def test_resolver_returns_executable_cli_or_skips(self) -> None:
        found = opencode_path.find_opencode()
        if found is None:
            self.skipTest("OpenCode CLI unavailable")
        self.assertTrue(found.is_file())
        self.assertNotEqual(found.suffix.lower(), ".ps1")
        proc = subprocess.run(
            [str(found), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, (proc.stdout + proc.stderr)[:400])


if __name__ == "__main__":
    unittest.main()
