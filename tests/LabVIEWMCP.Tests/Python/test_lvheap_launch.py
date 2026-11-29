# -*- coding: utf-8 -*-
"""How lvheap starts pylabview, on Windows and off it.

    python test_lvheap_launch.py <repo root>

Run by PylabviewLaunchTests through the bundled interpreter; it also runs under any Python 3 on
macOS or Linux. Nothing is started but one short-lived interpreter, and no LabVIEW is needed.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(sys.argv.pop(1) if len(sys.argv) > 1 else os.getcwd(),
                                "scripts", "aixml-pylabview"))
import lvheap  # noqa: E402


def bundle(root, python_exe):
    """A pylabview runtime folder: the launcher, readRSRC.py and, when asked, python.exe."""
    os.makedirs(os.path.join(root, "app", "pylabview"))
    for name in ["pylabview.cmd", os.path.join("app", "pylabview", "readRSRC.py")] + \
                (["python.exe"] if python_exe else []):
        open(os.path.join(root, name), "w").close()
    return os.path.join(root, "pylabview.cmd")


class Launch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def at(self, python_exe, os_name):
        cmd = bundle(os.path.join(self.tmp.name, "rt"), python_exe)
        return mock.patch.object(lvheap, "PYLABVIEW_CMD", cmd), mock.patch.object(os, "name", os_name)

    def test_windows_bundle_runs_its_own_python(self):
        a, b = self.at(True, "nt")
        with a, b:
            argv = lvheap._pylabview_argv()
            self.assertTrue(argv[0].endswith("python.exe"))
            self.assertTrue(argv[1].endswith("readRSRC.py"))
            self.assertIsNone(lvheap._pylabview_env())

    def test_windows_without_python_exe_falls_back_to_the_launcher(self):
        a, b = self.at(False, "nt")
        with a, b:
            self.assertEqual(lvheap._pylabview_argv()[:2], ["cmd", "/c"])

    def test_off_windows_runs_this_interpreter_with_app_on_the_path(self):
        a, b = self.at(True, "posix")  # a checkout carries python.exe: it must not be picked
        with a, b, mock.patch.dict(os.environ, {"PYTHONPATH": "elsewhere"}):
            argv = lvheap._pylabview_argv()
            self.assertEqual(argv[0], sys.executable)
            self.assertTrue(argv[1].endswith("readRSRC.py"))
            parts = lvheap._pylabview_env()["PYTHONPATH"].split(os.pathsep)
            self.assertEqual(parts[0], os.path.join(self.tmp.name, "rt", "app"))
            self.assertEqual(parts[1], "elsewhere")

    def test_off_windows_a_timeout_ends_the_process_without_taskkill(self):
        with mock.patch.object(os, "name", "posix"):
            p = mock.Mock()
            with mock.patch.object(subprocess, "run") as run:
                lvheap._kill_tree(p)
            p.kill.assert_called_once_with()
            run.assert_not_called()

    def test_windows_timeout_kills_the_tree(self):
        with mock.patch.object(os, "name", "nt"):
            p = mock.Mock(pid=4242)
            with mock.patch.object(subprocess, "run") as run:
                lvheap._kill_tree(p)
            self.assertEqual(run.call_args[0][0][:3], ["taskkill", "/F", "/T"])
            p.kill.assert_not_called()


if __name__ == "__main__":
    unittest.main()
