from wordcount.wordcount import count_file, count_files, main


def test_empty_file(tmp_path):
    p = tmp_path / "empty.txt"
    p.write_text("", encoding="utf-8")
    assert count_file(p) == (0, 0, 0)
    assert count_files([p]) == (0, 0, 0)


def test_single_file_counts(tmp_path):
    p = tmp_path / "one.txt"
    s = "hello world\nthis is a test\n"
    p.write_text(s, encoding="utf-8")
    assert count_file(p) == (2, 6, len(s))
    assert count_files([p]) == (2, 6, len(s))


def test_multiple_files_totals(tmp_path):
    p1 = tmp_path / "a.txt"
    p2 = tmp_path / "b.txt"
    s1 = "a b c\n"
    s2 = "d e\nf g\n"
    p1.write_text(s1, encoding="utf-8")
    p2.write_text(s2, encoding="utf-8")
    expected = (
        len(s1.splitlines()) + len(s2.splitlines()),
        len(s1.split()) + len(s2.split()),
        len(s1) + len(s2),
    )
    assert count_files([p1, p2]) == expected


def test_unicode_counts(tmp_path):
    p = tmp_path / "uni.txt"
    s = "你好 世界\n"
    p.write_text(s, encoding="utf-8")
    assert count_file(p) == (1, 2, len(s))


def test_main_returns_totals(tmp_path):
    p = tmp_path / "x.txt"
    s = "1 2 3\n"
    p.write_text(s, encoding="utf-8")
    assert main([str(p)]) == count_files([str(p)])
