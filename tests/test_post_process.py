from pdf_to_latex.post_process import (
    _segment_class,
    _is_garbage,
    remove_footers,
    reposition_markers,
    join_lines,
    detect_sections,
    wrap_sections,
    enumerate_numbered,
    post_process,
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

    def test_garbage_single_digit_paren(self):
        assert _segment_class("3)") == "numbered"

    def test_garbage_single_digit_dot(self):
        assert _segment_class("3.") == "numbered"

    def test_garbage_by_ruangguru(self):
        assert _segment_class("By Ruangguru") == "garbage"


class TestIsGarbage:
    def test_by_name(self):
        assert _is_garbage("By Ruangguru")

    def test_digit_paren(self):
        assert _is_garbage("3)")

    def test_digit_dot(self):
        assert _is_garbage("3.")

    def test_good_text_not_garbage(self):
        assert not _is_garbage("1. Perhatikan tabel")


class TestRemoveFooters:
    def test_removes_footer_line(self):
        text = "Soal pertama.\n\nSMA MARSUDIRINI BEKASI | 2025-2026 | 1\n\nSoal kedua."
        assert "SMA MARSUDIRINI" not in remove_footers(text)

    def test_removes_garbage(self):
        text = "Teks\n\nBy Ruangguru\n\nLanjutan"
        assert "By Ruangguru" not in remove_footers(text)


class TestRepositionMarkers:
    def test_normal_marker_unchanged(self):
        text = "1. Ini soal pertama\n\n2. Ini soal kedua"
        assert reposition_markers(text) == text

    def test_marker_on_separate_line_moves_to_next(self):
        text = "Pendahuluan\n\n3.\n\nsampel dari percobaan"
        result = reposition_markers(text)
        assert "3. sampel" in result
        assert "\n\n3.\n\n" not in result  # no longer on its own line

    def test_empty_no_change(self):
        assert reposition_markers("") == ""

    def test_multiple_markers(self):
        text = "intro\n\n3.\n\nsampel\n\n4.\n\nsoal baru"
        result = reposition_markers(text)
        assert "3. sampel" in result
        assert "4. soal baru" in result


class TestJoinLines:
    def test_joins_broken_sentence(self):
        text = "Kanya ingin mengetahui tentang banyak\n\ntabungan rata-rata"
        result = join_lines(text)
        assert "banyak tabungan" in result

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

    def test_joins_multiple_lines(self):
        text = "baris1\n\nbaris2\n\nbaris3"
        result = join_lines(text)
        assert result == "baris1 baris2 baris3"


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


class TestEnumerateNumbered:
    def test_wraps_numbered_items(self):
        text = "1. Soal pertama\n\n2. Soal kedua"
        result = enumerate_numbered(text)
        assert "\\begin{enumerate}" in result
        assert "\\end{enumerate}" in result
        assert "% Nomor 1" in result
        assert "\\item Soal pertama" in result

    def test_handles_mc_in_enum(self):
        text = "1. Soal\n\nA. Opsi A\n\nB. Opsi B\n\n2. Soal baru"
        result = enumerate_numbered(text)
        assert "  A. Opsi A" in result
        assert "  B. Opsi B" in result
        assert result.count("\\begin{enumerate}") == 1

    def test_bare_marker_moves_to_next(self):
        text = "pendahuluan\n\n3.\n\nsampel dari percobaan"
        result = enumerate_numbered(text)
        assert "% Nomor 3" in result
        assert "\\item sampel dari percobaan" in result

    def test_continuation_text_in_enum(self):
        text = "1. Soal pertama\n\nlanjutan soal\n\n2. Soal kedua"
        result = enumerate_numbered(text)
        assert "\\item Soal pertama lanjutan soal" in result
        assert "\\item Soal kedua" in result
        assert result.count("\\begin{enumerate}") == 1

    def test_mixed_with_placeholder(self):
        text = "1. Soal\n\n\\begin{center}\\text{[Tabel]}\\end{center}\n\n2. Soal baru"
        result = enumerate_numbered(text)
        assert result.count("\\begin{enumerate}") == 2

    def test_no_numbered(self):
        assert enumerate_numbered("Teks biasa") == "Teks biasa"

    def test_empty(self):
        assert enumerate_numbered("") == ""


class TestPostProcess:
    def test_full_pipeline(self):
        text = "intro\n\nSMA MARSUDIRINI BEKASI | 2025-2026 | 1\n\n1. Soal\n\npertama\n\nA. Opsi A\n\n2. Soal\n\nkedua"
        result = post_process(text)
        assert "SMA MARSUDIRINI" not in result
        assert "\\begin{enumerate}" in result
        assert "% Nomor 1" in result
        assert "\\item Soal pertama" in result
        assert "  A. Opsi A" in result
        assert "% Nomor 2" in result
        assert "\\item Soal kedua" in result
