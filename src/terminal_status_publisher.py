"""Publish complete terminal reports with an atomic file replacement."""
import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


def publish(destination, stream, progress):
    """Stream a count-prefixed platform report and replace only after validation."""
    title, count = json.loads(stream.readline())
    if not isinstance(title, str) or type(count) is not int or count < 0:
        raise ValueError("expected a [title, platform count] header")
    path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=destination.parent,
                                delete=False) as staged:
            path = Path(staged.name)
            staged.write('{"title": ' + json.dumps(title) + ', "platforms": [')
            for index in range(count):
                row = json.loads(stream.readline())
                if (not isinstance(row, dict) or set(row) != {"name", "status"}
                        or not all(isinstance(value, str) for value in row.values())):
                    raise ValueError(f"invalid platform record {index + 1}")
                if index:
                    staged.write(", ")
                staged.write(json.dumps(row))
                if progress and index == 0:
                    print("Staging", file=sys.stderr, flush=True)
            if any(line.strip() for line in stream):
                raise ValueError("unexpected extra platform record")
            staged.write("]}\n")
        os.replace(path, destination)
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def main():
    """Publish a new report from stdin or display the current report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["publish", "read"])
    parser.add_argument("report", type=Path)
    parser.add_argument("--progress", action="store_true")
    args = parser.parse_args()
    try:
        if args.action == "publish":
            publish(args.report, sys.stdin, args.progress)
        else:
            print(json.dumps(json.loads(args.report.read_text(encoding="utf-8")), indent=2))
    except (OSError, ValueError, TypeError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0
