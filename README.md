# openhands
Repo for openhands usage

## wordcount

A small CLI tool to count lines, words, and characters in one or more files.

Usage
-----

Run as a module:

    python3 -m wordcount.wordcount file1.txt file2.txt

Example
-------

    printf "hello world\n" > a.txt
    printf "foo bar\nbaz\n" > b.txt
    python3 -m wordcount.wordcount a.txt b.txt

This prints totals, for example:

Lines: 3
Words: 5
Characters: 29

