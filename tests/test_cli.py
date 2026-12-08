"""Verify terminal-status-publisher through its installed CLI."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import select


def command(*args, expected=0, input=None, cwd=None):
    """Run the installed command and require the expected exit status."""
    result = subprocess.run(["terminal-status-publisher", *args], input=input, text=True, cwd=cwd,
                            capture_output=True, timeout=12)
    if result.returncode != expected:
        raise AssertionError(f"status {result.returncode}: {result.stderr}")
    return result


class CommandTests(unittest.TestCase):
    """Exercise the external command and its resulting state."""


    def test_incomplete_stream_and_atomic_publication(self):
        """Read the old report mid-write and the complete new report after publication."""
        old = {"title": "East Terminal", "platforms": [{"name": "A", "status": "open"}]}
        new = {"title": "West Terminal", "platforms": [
            {"name": "B", "status": "open"}, {"name": "C", "status": "closed"}]}
        with tempfile.TemporaryDirectory() as work:
            destination = Path(work) / "report.json"
            command("publish", destination, input='["East Terminal", 1]\n{"name":"A","status":"open"}\n')
            for tail, mode, expected in [('broken\n', 2, old), ('{"name":"C","status":"closed"}\n', 0, new)]:
                with subprocess.Popen(["terminal-status-publisher", "publish", destination, "--progress"],
                                      stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as writer:
                    try:
                        writer.stdin.write('["West Terminal", 2]\n{"name":"B","status":"open"}\n')
                        writer.stdin.flush()
                        self.assertTrue(select.select([writer.stderr], [], [], 5)[0])
                        self.assertEqual(writer.stderr.readline().strip(), "Staging")
                        observed = [json.loads(command("read", destination).stdout)]
                        writer.stdin.write(tail)
                        writer.stdin.close()
                        while writer.poll() is None:
                            observed.append(json.loads(command("read", destination).stdout))
                        self.assertEqual(writer.returncode, mode)
                    finally:
                        if writer.poll() is None:
                            writer.kill()
                self.assertEqual(observed[0], old)
                self.assertTrue(all(report in [old, expected] for report in observed))
                self.assertEqual(json.loads(command("read", destination).stdout), expected)
                self.assertEqual(list(Path(work).iterdir()), [destination])
        print("Read the entire previous report during staging and the entire new report after publish.")


if __name__ == "__main__":
    unittest.main()
