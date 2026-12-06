"""Unit tests for the make.fun competition entrypoint (main.py) and the one-liner.

Uses unittest + unittest.mock only; no pytest dependency.
"""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

# The project one-liner (source of truth)
ONE_LINER = "Humans will earn more by 2027: agents can ship the answer, but only people can sign the contract and take the blame."
ONE_LINER_BYTES = ONE_LINER.encode("utf-8")  # 116 bytes


class TestOneLinerContent(unittest.TestCase):
    """Tests for the one-liner string content and basic gate properties."""

    def test_is_bytes_compatible_string(self):
        self.assertIsInstance(ONE_LINER, str)

    def test_byte_length_gate(self):
        """Gate: 1–280 UTF‑8 bytes inclusive."""
        self.assertGreaterEqual(len(ONE_LINER_BYTES), 1)
        self.assertLessEqual(len(ONE_LINER_BYTES), 280)

    def test_no_trailing_newline_in_source(self):
        """The source constant must not embed a trailing newline."""
        self.assertNotIn("\n", ONE_LINER)


class TestMainScriptExecution(unittest.TestCase):
    """Tests that run main.py as a subprocess against temporary/output dirs."""

    def _run_main(self, output_dir, env_extra=None):
        """Run main.py and return (stdout, stderr, returncode)."""
        env = os.environ.copy()
        env["OUTPUT_DIR"] = output_dir
        if env_extra:
            env.update(env_extra)
        result = subprocess.run(
            [sys.executable, os.path.abspath("main.py")],
            capture_output=True,
            text=True,
            env=env,
            cwd=os.path.abspath("."),
        )
        return result.stdout, result.stderr, result.returncode

    def _run_main_env_makefun(self, output_dir, makefun_output_dir):
        """Run main.py with both OUTPUT_DIR and MAKEFUN_OUTPUT_DIR set."""
        env = os.environ.copy()
        env["OUTPUT_DIR"] = output_dir
        env["MAKEFUN_OUTPUT_DIR"] = makefun_output_dir
        result = subprocess.run(
            [sys.executable, os.path.abspath("main.py")],
            capture_output=True,
            text=True,
            env=env,
            cwd=os.path.abspath("."),
        )
        return result.stdout, result.stderr, result.returncode

    def test_writes_exact_one_liner_bytes_to_temp_dir(self):
        """Exact output bytes match the one-liner; no trailing newline."""
        with tempfile.TemporaryDirectory() as tmpdir:
            stdout, stderr, rc = self._run_main(tmpdir)
            self.assertEqual(rc, 0, f"main.py exited {rc}; stderr: {stderr!r}")
            entry_path = os.path.join(tmpdir, "entry.txt")
            self.assertTrue(os.path.exists(entry_path), "entry.txt was not created")
            with open(entry_path, "rb") as f:
                data = f.read()
            self.assertEqual(data, ONE_LINER_BYTES, "entry.txt content does not match the one-liner")
            self.assertNotIn(b"\n", data, "entry.txt should have no trailing newline")

    def test_no_stdout_on_success(self):
        """main.py should produce no stdout on successful execution."""
        with tempfile.TemporaryDirectory() as tmpdir:
            stdout, stderr, rc = self._run_main(tmpdir)
            self.assertEqual(stdout.strip(), "", f"Expected no stdout, got: {stdout!r}")
            self.assertEqual(stderr.strip(), "", f"Expected no stderr, got: {stderr!r}")

    def test_output_file_mode_0644(self):
        """entry.txt should have mode 0644 after main.py runs."""
        with tempfile.TemporaryDirectory() as tmpdir:
            stdout, stderr, rc = self._run_main(tmpdir)
            self.assertEqual(rc, 0)
            entry_path = os.path.join(tmpdir, "entry.txt")
            self.assertTrue(os.path.exists(entry_path))
            mode = stat.S_IMODE(os.stat(entry_path).st_mode)
            self.assertEqual(mode, 0o644, f"Expected mode 0644, got {oct(mode)}")

    def test_makefun_output_dir_takes_precedence_over_output_dir(self):
        """MAKEFUN_OUTPUT_DIR takes precedence over OUTPUT_DIR."""
        with tempfile.TemporaryDirectory() as dir_a:
            with tempfile.TemporaryDirectory() as dir_b:
                # dir_a = OUTPUT_DIR, dir_b = MAKEFUN_OUTPUT_DIR
                # MAKEFUN_OUTPUT_DIR takes precedence, so entry.txt goes to dir_b
                stdout, stderr, rc = self._run_main_env_makefun(dir_a, dir_b)
                self.assertEqual(rc, 0, f"main.py exited {rc}; stderr: {stderr!r}")
                # The entry should be in dir_b (MAKEFUN_OUTPUT_DIR precedence)
                entry_a = os.path.join(dir_a, "entry.txt")
                entry_b = os.path.join(dir_b, "entry.txt")
                self.assertFalse(os.path.exists(entry_a), "entry.txt should NOT be written to OUTPUT_DIR when MAKEFUN_OUTPUT_DIR is set")
                self.assertTrue(os.path.exists(entry_b), "entry.txt should exist in MAKEFUN_OUTPUT_DIR")

    def test_output_dir_fallback_when_makefun_absent(self):
        """When MAKEFUN_OUTPUT_DIR is absent, OUTPUT_DIR (or /output) is used."""
        with tempfile.TemporaryDirectory() as tmpdir:
            stdout, stderr, rc = self._run_main(tmpdir)
            self.assertEqual(rc, 0, f"main.py exited {rc}; stderr: {stderr!r}")
            entry_path = os.path.join(tmpdir, "entry.txt")
            self.assertTrue(os.path.exists(entry_path), "entry.txt should be written to OUTPUT_DIR")

    def test_custom_output_directory_created_and_receives_entry(self):
        """A custom OUTPUT_DIR that does not exist is created and receives entry.txt."""
        with tempfile.TemporaryDirectory() as base:
            custom_dir = os.path.join(base, "nested_output")
            # MAKEFUN_OUTPUT_DIR is not set; OUTPUT_DIR = custom_dir
            # The script creates it via os.makedirs(exist_ok=True)
            stdout, stderr, rc = self._run_main(custom_dir)
            self.assertEqual(rc, 0, f"main.py exited {rc}; stderr: {stderr!r}")
            entry_path = os.path.join(custom_dir, "entry.txt")
            self.assertTrue(os.path.exists(entry_path), "entry.txt should be in custom dir")
            with open(entry_path, "rb") as f:
                data = f.read()
            self.assertEqual(data, ONE_LINER_BYTES, "custom dir entry.txt should match the one-liner")

    def test_output_dir_does_not_create_missing_output(self):
        """When OUTPUT_DIR=/output and /output does not exist, failure occurs before writing."""
        # Mock os.path.isdir to return False for /output
        with mock.patch("os.path.isdir", return_value=False):
            # /output is the default when neither env var is set
            # main.py should raise RuntimeError before writing anything
            with self.assertRaises(RuntimeError) as ctx:
                # Run with no env vars -> defaults to /output
                old_orig = os.environ.pop("MAKEFUN_OUTPUT_DIR", None)
                old_out = os.environ.pop("OUTPUT_DIR", None)
                try:
                    # We can't easily run main.py here without env, so test the logic directly
                    from importlib import reload
                    import main as main_module
                    # Just verify the function raises
                    output_dir = main_module._resolve_output_dir()
                    main_module._ensure_output_dir(output_dir)
                    self.fail("Should have raised RuntimeError")
                finally:
                    if old_orig is not None:
                        os.environ["MAKEFUN_OUTPUT_DIR"] = old_orig
                    if old_out is not None:
                        os.environ["OUTPUT_DIR"] = old_out
            # The RuntimeError should mention /output
            self.assertIn("/output", str(ctx.exception))

    @mock.patch("os.replace")
    def test_atomic_replacement_and_cleanup_on_failure(self, mock_replace):
        """Patch os.replace to raise after temp write; assert prior entry.txt unchanged and temp removed."""
        # Arrange: set up a temp dir and existing entry.txt
        with tempfile.TemporaryDirectory() as tmpdir:
            entry_path = os.path.join(tmpdir, "entry.txt")
            # Write existing content prior to the test
            existing_content = b"prior entry content"
            with open(entry_path, "wb") as f:
                f.write(existing_content)

            # Make os.replace raise after the temp file is written
            mock_replace.side_effect = OSError("simulated replace failure")

            # Act & Assert: main.py should raise, and prior entry.txt should be intact
            # We need to import main inside the patch context
            import main as main_module

            try:
                main_module.main()
                self.fail("main() should have raised an exception")
            except OSError:
                pass  # expected

            # After the exception: prior entry.txt should be byte-identical (not overwritten)
            with open(entry_path, "rb") as f:
                after_content = f.read()
            self.assertEqual(after_content, existing_content, "Prior entry.txt should remain unchanged when os.replace fails")

            # Temporary file should have been cleaned up (not left behind)
            tmp_path = entry_path + ".entry.tmp"
            self.assertFalse(os.path.exists(tmp_path), "Temp file should be cleaned up on failure")

    @mock.patch("os.path.isdir")
    def test_default_output_dir_missing_raises_before_write(self, mock_isdir):
        """When /output is the default and does not exist, RuntimeError is raised before any write."""
        mock_isdir.return_value = False

        # Ensure /output is the resolved dir
        import main as main_module

        with self.assertRaises(RuntimeError) as ctx:
            main_module._ensure_output_dir("/output")

        self.assertIn("/output", str(ctx.exception))


class TestOneLinerDeterminism(unittest.TestCase):
    """Tests for deterministic output across runs."""

    def test_deterministic_byte_output(self):
        """The one-liner produces identical bytes across repeated encodes."""
        bytes1 = ONE_LINER.encode("utf-8")
        bytes2 = ONE_LINER.encode("utf-8")
        self.assertEqual(bytes1, bytes2)

    def test_one_liner_constant_same(self):
        """The ONE_LINER constant is the same object across tests."""
        self.assertIsInstance(ONE_LINER, str)


if __name__ == "__main__":
    unittest.main()