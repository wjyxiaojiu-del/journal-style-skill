# -*- coding: utf-8 -*-
"""Compatibility entry point; an explicit --profile is always required."""
from pathlib import Path
import runpy


def main(argv=None):
    namespace = runpy.run_path(str(Path(__file__).with_name("check.py")))
    return namespace["main"](argv)


if __name__ == "__main__":
    raise SystemExit(main())
