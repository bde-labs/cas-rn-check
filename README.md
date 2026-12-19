Check one saved CAS Registry Number by its published remainder.

[![Checks](https://github.com/bde-labs/cas-rn-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/cas-rn-check/actions/workflows/checks.yml) · Python 3.9+ · zero dependencies · MIT

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/cas-rn-check cas-rn-check samples/clean.txt
pipx install git+https://github.com/bde-labs/cas-rn-check
python3 -B -m cas_rn_check samples/clean.txt
```

```text
cas-rn 107-07-3
```

## What it checks

The file must contain one token, optionally followed by one line feed. The token has three groups of digits separated by hyphens. The final digit must equal the remainder modulo 10 of the weighted sum of the preceding digits, counting weights from one at the right.

## Scope and non-goals

The tool works offline. It does not look up a substance and does not use a ten's complement. A passing check does not establish that a number is assigned.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
