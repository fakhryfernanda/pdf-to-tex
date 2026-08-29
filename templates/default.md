# LaTeX Post-Processing Template Guide

Format referensi untuk output body LaTeX (tanpa preamble). Hanya konten di dalam `\begin{document}`...`\end{document}`.

## 1. Section Handling

```latex
\section*{Soal}
% content

\section*{Pembahasan}
% content
```

Hanya buat section jika keyword `PEMBAHASAN`, `PENYELESAIAN`, atau `KUNCI JAWABAN` terdeteksi. Jika hanya satu bagian, jangan buat section sama sekali.

## 2. Enumerate Format

```latex
\begin{enumerate}
% Nomor 1
\item Teks soal
% Nomor 2
\item Teks soal
\end{enumerate}
```

Setiap `\item` didahului `% Nomor X`. Jika ada lanjutan setelah section, gunakan `[resume]`.

```latex
\begin{enumerate}[resume]
% Nomor 5
\item Teks soal
\end{enumerate}
```

## 3. Multiple Choice

```latex
\item Teks soal
\begin{enumerate}[label=\Alph*.]
\item Opsi A
\item Opsi B
\item Opsi C
\item Opsi D
\end{enumerate}
```

## 4. Image / Diagram

```latex
\par\noindent\includegraphics[width=\textwidth]{images/fig_page1_0.png}\par
```

## 5. Table Placeholder

```latex
\par\noindent\text{[Tabel halaman X -- manual entry needed]}\par
```

## 6. Math Preservation

Jangan ubah apapun di dalam `$...$` atau `\[...\]`. Copy verbatim.

## 7. Garbage Removal

Hapus baris yang cocok dengan pola berikut:
- `By Ruangguru`, `SMA ... | 2025-2026 | N`
- Stray standalone digits
- Page header/footer: halaman, page, etc.
