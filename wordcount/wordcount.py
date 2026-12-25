#!/usr/bin/env python3
"""wordcount CLI: counts lines, words, and characters in files.

This module provides functions that can be used programmatically
and a small CLI using argparse.
"""

from __future__ import annotations
import argparse
from pathlib import Path
from typing import Iterable, Tuple


def count_text(text: str) -> Tuple[int, int, int]:
    """Return (lines, words, characters) for the given text.

    - lines: number of lines (universal newlines)
    - words: number of whitespace-separated tokens
    - characters: number of Python characters (len(text))
    """
    lines = len(text.splitlines())
    words = len(text.split())
    chars = len(text)
    return lines, words, chars


def count_file(path: Path | str) -> Tuple[int, int, int]:
    """Count lines, words, characters in a single file path.

    The path may be a str or Path-like object.
    """
    p = Path(path)
    with p.open('r', encoding='utf-8') as fh:
        text = fh.read()
    return count_text(text)


def count_files(paths: Iterable[Path | str]) -> Tuple[int, int, int]:
    """Return totals for multiple file paths as (lines, words, characters)."""
    total_lines = total_words = total_chars = 0
    for p in paths:
        l, w, c = count_file(p)
        total_lines += l
        total_words += w
        total_chars += c
    return total_lines, total_words, total_chars


def format_totals(totals: Tuple[int, int, int]) -> str:
    """Return a human-readable string for the totals."""
    l, w, c = totals
    return f"Lines: {l}\nWords: {w}\nCharacters: {c}"


def main(argv: list[str] | None = None) -> Tuple[int, int, int]:
    """CLI entry point. Parse arguments, print totals, and return them.

    The optional argv parameter can be used for testing.
    """
    parser = argparse.ArgumentParser(
        prog="wordcount",
        description="Count lines, words, and characters in one or more files",
    )
    parser.add_argument("paths", nargs="+", help="One or more file paths")
    args = parser.parse_args(argv)
    totals = count_files(args.paths)
    print(format_totals(totals))
    return totals


if __name__ == "__main__":
    main()
