#!/usr/bin/env python3
"""Generate the required test files and check huff.py against them.

Every compress and decompress runs as a separate process.
Files are written to the test_files folder.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HUFF = os.path.join(HERE, "huff.py")
FOLDER = os.path.join(HERE, "test_files")

BANANA_HEADER = b"HUF1\n3\n65 3\n66 1\n78 2\n"
BANANA_ARCHIVE = BANANA_HEADER + b"\x9b\x00"

# name, input, check on the archive
VALID = [
    ("empty", b"", lambda a: a == b"HUF1\n0\n" and len(a) == 7),
    ("repeated_A", b"A" * 1000, lambda a: a == b"HUF1\n1\n65 1000\n"),
    ("banana", b"BANANA", lambda a: a == BANANA_ARCHIVE),
    ("abcd", b"ABCD",
     lambda a: a == b"HUF1\n4\n65 1\n66 1\n67 1\n68 1\n\x1b"),
    ("all_bytes", bytes(range(256)), lambda a: a.startswith(b"HUF1\n256\n0 1\n")),
    ("banana_1000", b"BANANA" * 1000, lambda a: len(a) < 6000),
]

DAMAGED = [
    ("bad_signature", b"HUF2" + BANANA_ARCHIVE[4:]),
    ("missing_table_line", BANANA_ARCHIVE.replace(b"78 2\n", b"")),
    ("missing_payload_byte", BANANA_ARCHIVE[:-1]),
]


def path(name):
    return os.path.join(FOLDER, name)


def write(name, data):
    with open(path(name), "wb") as file:
        file.write(data)


def read(name):
    with open(path(name), "rb") as file:
        return file.read()


def huff(command, source, target):
    return subprocess.run([sys.executable, HUFF, command, path(source), path(target)],
                          capture_output=True, text=True)


def remove(name):
    if os.path.exists(path(name)):
        os.remove(path(name))


def main():
    os.makedirs(FOLDER, exist_ok=True)
    failures = 0

    print("%-22s %8s %8s %10s  %s" % ("Valid test", "Original", "Archive", "Saved", "Result"))
    for name, data, archive_ok in VALID:
        source, archive, restored = name + ".bin", name + ".huf", name + ".restored"
        remove(archive)
        remove(restored)
        write(source, data)
        first = huff("compress", source, archive)
        second = huff("decompress", archive, restored)
        passed = (first.returncode == 0 and second.returncode == 0
                  and read(source) == data        # input unchanged
                  and archive_ok(read(archive))   # expected format
                  and read(restored) == data)     # byte-for-byte recovery
        failures += not passed
        saved = first.stdout.strip().split(" ")[-1]
        size = len(read(archive)) if os.path.exists(path(archive)) else -1
        print("%-22s %8d %8d %10s  %s" % (name, len(data), size, saved,
                                          "PASS" if passed else "FAIL"))

    print("\nError tests (an error message and no output file are expected)")
    for name, archive in DAMAGED:
        write(name + ".huf", archive)
    for name in [case[0] for case in DAMAGED] + ["unreadable_input"]:
        target = name + ".restored"
        remove(target)
        run = huff("decompress", name + ".huf", target)
        passed = (run.returncode != 0 and run.stderr.startswith("Error:")
                  and not os.path.exists(path(target)))
        failures += not passed
        message = run.stderr.strip().replace(FOLDER + os.sep, "")
        print("%-22s %s  %s" % (name, "PASS" if passed else "FAIL", message))

    print("\n%s" % ("All tests passed." if not failures else "%d test(s) FAILED." % failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
