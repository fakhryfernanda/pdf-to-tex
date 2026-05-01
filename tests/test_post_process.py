from post_process import (
    _segment_class,
    remove_footers,
    join_lines,
    detect_sections,
    wrap_sections,
    enumerate_numbered,
)


class TestSegmentClass:
    def test_text_segment(self):
        assert _segment_class("Ini adalah teks biasa.") == "text"

    def test_numbered_item(self):
        assert _segment_class("1. Perhatikan tabel") == "numbered"

    def test_numbered_paren(self):
        assert _segment_class("1) Perhatikan tabel") == "numbered"

    def test_mc_option(self):
        assert _segment_class("A. $P = Q$") == "mc"

    def test_mc_paren(self):
        assert _segment_class("A) $P = Q$") == "mc"

    def test_block_formula(self):
        assert _segment_class("\\[\n\\lim_{x \\to 2} f(x)\n\\]") == "formula"

    def test_placeholder(self):
        assert _segment_class("\\begin{center}\n\\text{[Gambar]}\n\\end{center}") == "placeholder"

    def test_section_header(self):
        assert _segment_class("\\subsection*{PEMBAHASAN}") == "section"

    def test_footer_pattern(self):
        assert _segment_class("SMA MARSUDIRINI BEKASI | 2025-2026 | 1") == "footer"

    def test_footer_with_dot(self):
        assert _segment_class("SMA MARSUDIRINI BEKASI | 2025-2026 | 2") == "footer"


class TestRemoveFooters:
    def test_removes_footer_line(self):
        text = "Soal pertama.\n\nSMA MARSUDIRINI BEKASI | 2025-2026 | 1\n\nSoal kedua."
        assert "SMA MARSUDIRINI" not in remove_footers(text)

    def test_preserves_non_footer(self):
        text = "SMA adalah sekolah menengah atas"
        assert remove_footers(text) == text


class TestJoinLines:
    def test_joins_broken_sentence(self):
        text = "Kanya ingin mengetahui tentang banyak\n\ntabungan rata-rata"
        result = join_lines(text)
        assert "banyak tabungan" in result
        assert "\n\n" not in result

    def test_keeps_break_at_terminator(self):
        text = "Selesai.\n\nHalaman baru."
        result = join_lines(text)
        assert result == text

    def test_keeps_break_at_uppercase(self):
        text = "di sekolah\n\nMurid-murid"
        result = join_lines(text)
        assert "\n\n" in result

    def test_keeps_break_at_numbered(self):
        text = "teks sebelumnya\n\n1. Soal baru"
        result = join_lines(text)
        assert "\n\n" in result

    def test_keeps_break_at_mc(self):
        text = "Pilihan:\n\nA. Opsi pertama"
        result = join_lines(text)
        assert "Pilihan:\n\nA." in result

    def test_keeps_break_at_formula(self):
        text = "teks\n\n\\[\nf(x)=x^2\n\\]"
        result = join_lines(text)
        assert "teks\n\n\\[" in result

    def test_keeps_break_at_placeholder(self):
        text = "teks\n\n\\begin{center}\n\\text{[Gambar]}\n\\end{center}"
        result = join_lines(text)
        assert "teks\n\n\\begin{center}" in result

    def test_joins_multiple_lines(self):
        text = "baris1\n\nbaris2\n\nbaris3"
        result = join_lines(text)
        assert result == "baris1 baris2 baris3"

    def test_break_at_question_mark(self):
        text = "Apakah benar?\n\nTentu saja."
        result = join_lines(text)
        assert result == text

    def test_removes_footer_during_join(self):
        text = "teks\n\nSMA MARSUDIRINI BEKASI | 2025-2026 | 1\n\nlanjutan"
        result = join_lines(text)
        assert "SMA MARSUDIRINI" not in result
        assert "teks lanjutan" in result

    def test_mixed_joins_and_breaks(self):
        text = "baris1\n\nbaris2\n\nBaris baru\n\nbaris3"
        result = join_lines(text)
        assert "baris1 baris2" in result
        assert "Baris baru" in result


class TestDetectSections:
    def test_single_section_soal(self):
        text = "Soal nomor satu.\n\nSoal nomor dua."
        sections = detect_sections(text)
        assert len(sections) == 1
        assert sections[0][0] == "Soal"

    def test_two_sections_with_pembahasan(self):
        text = "Soal nomor satu.\n\nPEMBAHASAN\n\nJawaban nomor satu."
        sections = detect_sections(text)
        assert len(sections) == 2
        assert sections[0][0] == "Soal"
        assert sections[1][0] == "Pembahasan"

    def test_keyword_removed_from_content(self):
        text = "Soal.\n\nPEMBAHASAN\n\nJawaban."
        sections = detect_sections(text)
        assert "PEMBAHASAN" not in sections[1][1]

    def test_three_sections_all_grouped(self):
        text = "Soal 1.\n\nPEMBAHASAN\n\nJawab 1.\n\nPENYELESAIAN\n\nJawab 2."
        sections = detect_sections(text)
        assert len(sections) == 3

    def test_no_section_without_keyword(self):
        text = "Teks biasa."
        sections = detect_sections(text)
        assert len(sections) == 1
        assert sections[0][0] == "Soal"


class TestWrapSections:
    def test_no_wrap_for_single_section(self):
        sections = [("Soal", "Content")]
        assert wrap_sections(sections) == "Content"

    def test_wraps_two_sections(self):
        sections = [("Soal", "Soal content"), ("Pembahasan", "Pembahasan content")]
        result = wrap_sections(sections)
        assert "\\section*{Soal}" in result
        assert "\\section*{Pembahasan}" in result
        assert "Soal content" in result

    def test_empty_sections(self):
        assert wrap_sections([]) == ""


class TestEnumerateNumbered:
    def test_wraps_numbered_items(self):
        text = "1. Soal pertama\n\n2. Soal kedua"
        result = enumerate_numbered(text)
        assert "\\begin{enumerate}" in result
        assert "\\end{enumerate}" in result
        assert "% Nomor 1" in result
        assert "\\item Soal pertama" in result
        assert "% Nomor 2" in result
        assert "\\item Soal kedua" in result

    def test_handles_mc_in_enum(self):
        text = "1. Soal\n\nA. Opsi A\n\n2. Soal baru\n\nA. Opsi baru"
        result = enumerate_numbered(text)
        assert "  A. Opsi A" in result
        assert "  A. Opsi baru" in result

    def test_no_numbered_returns_unchanged(self):
        text = "Teks biasa saja."
        assert enumerate_numbered(text) == text

    def test_handles_empty_text(self):
        assert enumerate_numbered("") == ""

    def test_mixed_with_non_numbered(self):
        text = "Pendahuluan\n\n1. Soal satu\n\nPEMBAHASAN\n\n1. Jawab satu"
        result = enumerate_numbered(text)
        assert result.count("\\begin{enumerate}") == 2
        assert result.count("\\end{enumerate}") == 2
