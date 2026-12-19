"""Command line interface for checking one saved token."""

import os
import sys

USAGE = "usage: cas-rn-check <file>\n"


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ("-h", "--help"):
        sys.stdout.write(USAGE + "Check one saved CAS Registry Number.\n")
        return 0
    if len(args) != 1 or (args[0].startswith("-") and args[0] != "-"):
        sys.stderr.write(USAGE)
        return 2

    try:
        fd = os.open(args[0], os.O_RDONLY)
        try:
            data = os.read(fd, 65)
        finally:
            os.close(fd)
    except OSError:
        return error("unreadable")

    if len(data) > 64:
        return error("too-large")
    if data.endswith(b"\n"):
        data = data[:-1]
    for byte in data:
        if not (48 <= byte <= 57 or byte == 45):
            return error("bad-char")
    if data.count(b"-") != 2:
        return error("bad-shape")
    first, second, last = data.split(b"-")
    if not (2 <= len(first) <= 7 and len(second) == 2 and len(last) == 1):
        return error("bad-length")
    body = (first + second).decode("ascii")
    total = 0
    for i, char in enumerate(body):
        total += (ord(char) - 48) * (len(body) - i)
    if total % 10 != ord(last.decode("ascii")) - 48:
        return error("bad-check")
    sys.stdout.write("cas-rn " + data.decode("ascii") + "\n")
    return 0


def error(code: str) -> int:
    sys.stdout.write("error " + code + "\n")
    return 1


if __name__ == "__main__":
    sys.exit(main())
