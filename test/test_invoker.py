import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rivalgui.invoker import (
    RivalcfgError,
    SubprocessInvoker,
    build_invoker,
    command_invoker,
    module_invoker,
)


class InvokerTest(unittest.TestCase):
    def test_command_invoker_shlex(self):
        inv = command_invoker("python3 -m rivalcfg --no-save")
        self.assertEqual(inv.argv_prefix, ("python3", "-m", "rivalcfg", "--no-save"))

    def test_command_invoker_sequence(self):
        inv = command_invoker(["/usr/bin/rivalcfg", "--no-save"])
        self.assertEqual(inv.argv_prefix, ("/usr/bin/rivalcfg", "--no-save"))

    def test_empty_command_rejected(self):
        with self.assertRaises(ValueError):
            command_invoker("   ")

    def test_module_invoker(self):
        inv = module_invoker("rivalcfg", python="/usr/bin/python3")
        self.assertEqual(inv.argv_prefix, ("/usr/bin/python3", "-m", "rivalcfg"))
        self.assertIn("-m rivalcfg", inv.describe())

    def test_build_invoker_precedence(self):
        with patch.dict(
            os.environ,
            {"RIVALCFG_MODULE": "mymod", "RIVALCFG_COMMAND": "mycmd --x"},
            clear=False,
        ):
            inv = build_invoker()
            self.assertEqual(inv.argv_prefix, (sys.executable, "-m", "mymod"))
            inv2 = build_invoker(command="othercmd --y")
            self.assertEqual(inv2.argv_prefix, ("othercmd", "--y"))

    def test_build_invoker_legacy_env_fallback(self):
        env = dict(os.environ)
        env.pop("RIVALCFG_MODULE", None)
        env.pop("RIVALCFG_COMMAND", None)
        env["RIVALCFG_BIN"] = "/opt/rivalcfg --no-save"
        with patch.dict(os.environ, env, clear=True):
            inv = build_invoker()
            self.assertEqual(inv.argv_prefix, ("/opt/rivalcfg", "--no-save"))

    def test_both_sources_rejected(self):
        with self.assertRaises(ValueError):
            build_invoker(command="rivalcfg", module="rivalcfg")

    def test_subprocess_invoker_runs(self):
        inv = SubprocessInvoker((sys.executable, "-c", "print('hello')"))
        result = inv.invoke([], os.environ, 10)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "hello")

    def test_module_invocation_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "fakerival.py").write_text("print('module-ok')\n")
            env = dict(os.environ)
            env["PYTHONPATH"] = tmp + os.pathsep + env.get("PYTHONPATH", "")
            inv = module_invoker("fakerival")
            result = inv.invoke([], env, 10)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "module-ok")

    def test_missing_command_raises(self):
        inv = SubprocessInvoker(("definitely-not-a-real-rivalcfg-binary-xyz",))
        with self.assertRaises(RivalcfgError):
            inv.invoke(["--help"], os.environ, 5)


if __name__ == "__main__":
    unittest.main()
