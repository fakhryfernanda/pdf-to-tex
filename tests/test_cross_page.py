from pdf_to_latex.cross_page import detect_dangling_line, merge_across_pages


class TestDetectDanglingLine:
    def test_continuation_lowercase(self):
        assert detect_dangling_line("belajar", "matematika")

    def test_no_join_with_terminator(self):
        assert not detect_dangling_line("Selesai.", "Halaman")

    def test_no_join_question_mark(self):
        assert not detect_dangling_line("Benarkah?", "Kata")

    def test_no_join_exclamation(self):
        assert not detect_dangling_line("Awas!", "Jangan")

    def test_no_join_colon(self):
        assert not detect_dangling_line("Berikut:", "soal")

    def test_no_join_uppercase_first(self):
        assert not detect_dangling_line("belajar", "Matematika")

    def test_no_join_numbered_item(self):
        assert not detect_dangling_line("soal", "10. Tentukan")

    def test_no_join_numbered_item_paren(self):
        assert not detect_dangling_line("soal", "10) Tentukan")

    def test_no_join_empty_last(self):
        assert not detect_dangling_line("", "hello")

    def test_no_join_empty_first(self):
        assert not detect_dangling_line("hello", "")

    def test_hyphen_continuation(self):
        assert detect_dangling_line("menggu-", "nakan")

    def test_allcaps_section_header(self):
        assert not detect_dangling_line("teks", "PEMBAHASAN")


class TestMergeAcrossPages:
    def test_joins_dangling_lines(self):
        pages = ["page one end", "continues here"]
        raw = [["page one end"], ["continues here"]]
        assert merge_across_pages(pages, raw) == ["page one end\n\ncontinues here"]

    def test_no_join_with_terminator(self):
        pages = ["Selesai.", "Halaman baru"]
        raw = [["Selesai."], ["Halaman baru"]]
        assert merge_across_pages(pages, raw) == pages

    def test_single_page(self):
        assert merge_across_pages(["only page"], [["only page"]]) == ["only page"]

    def test_empty_input(self):
        assert merge_across_pages([], []) == []

    def test_merge_chain(self):
        pages = ["page1", "page2", "page3"]
        raw = [["page1"], ["page2"], ["page3"]]
        result = merge_across_pages(pages, raw)
        assert result == ["page1\n\npage2\n\npage3"]

    def test_merge_breaks_on_terminator(self):
        pages = ["page1 end", "continues", "stop.", "new part"]
        raw = [["page1 end"], ["continues"], ["stop."], ["new part"]]
        result = merge_across_pages(pages, raw)
        assert result == ["page1 end\n\ncontinues\n\nstop.", "new part"]

    def test_empty_page_raw_skipped(self):
        pages = ["page1 end", "page2 content"]
        raw = [["page1 end"], []]
        assert merge_across_pages(pages, raw) == ["page1 end", "page2 content"]
