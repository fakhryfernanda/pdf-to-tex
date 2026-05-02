# LaTeX Template Guide — SNBT Math Worksheet Format

## 1. Structure Overview

Preamble uses: `inputenc`, `fontenc`, `amsmath`, `amssymb`, `geometry` (2.5cm margins), `enumitem`, `array`, `tabularx`, `colortbl`, `xcolor`, `tcolorbox`, `graphicx`, `tikz`, `pgfplots`. Define colors: `revieworange` (RGB 255,230,200), `tablegrey` (RGB 220,220,220).

```latex
\documentclass[12pt,a4paper]{article}
% [packages as above]
\definecolor{revieworange}{RGB}{255,230,200}
\definecolor{tablegrey}{RGB}{220,220,220}
\begin{document}
\noindent\textbf{SNBT | Penalaran Matematika | Latihan Soal Mirip Tahun 2025}
\vspace{0.5em}
\noindent\textit{Pembahasan oleh [Nama] ([Instansi])}
\vspace{1em}
% body
\end{document}
```

## 2. Section Handling

Use `\section*{}` only for `Soal` and `Pembahasan` headings. Context paragraphs (e.g. "Informasi berikut...") use `\noindent\textit{}` followed by `\medskip`. Sub-topic headings inside `Pembahasan` use `\noindent\textbf{}` + `\medskip`.

```latex
\section*{Soal}
\noindent\textit{Informasi berikut digunakan untuk menjawab soal nomor 1--4.}
\medskip
\noindent [context paragraph]

\section*{Pembahasan}
\noindent\textbf{Soal Nomor 1--4: Barisan Geometri}
\medskip
```

## 3. Enumerate Format

Question list: `\begin{enumerate}`. Subsequent groups use `[resume]`. Each item preceded by `% Nomor X` comment.

```latex
\begin{enumerate}
% Nomor 1
\item [question text]
\end{enumerate}

\begin{enumerate}[resume]
% Nomor 5
\item [question text]
\end{enumerate}
```

## 4. Multiple Choice

Nested enumerate with `[label=\Alph*.]` immediately after question text.

```latex
\item [question text]
\begin{enumerate}[label=\Alph*.]
\item option text
\item option text
\end{enumerate}
```

## 5. Image Embedding

```latex
\begin{center}
\includegraphics[width=0.6\textwidth]{images/filename.png}
\end{center}
```

## 6. Table Placeholder

When table cannot be parsed, insert:

```latex
\noindent\textit{[Tabel halaman X — tidak dapat diproses]}
```

Recognized tables use `tabular` with `\rowcolor{tablegrey}` header row, `\renewcommand{\arraystretch}{1.5}`, `\setlength{\tabcolsep}{10pt}`, wrapped in `\begin{center}`.

## 7. Math Preservation

Never alter content inside `$...$`, `\(...\)`, `\[...\]`, or `align*` environments. Copy verbatim.

```latex
% Input:  V_n = 2^{8(n-1)}
% Output: $V_n = 2^{8(n-1)}$   <- unchanged
```

## 8. Garbage Rules

Strip the following patterns before processing:

- Footer/header lines matching: `^\s*(halaman|page)\s*\d+\s*$` (case-insensitive)
- Watermarks: `^(By|Oleh|©|@)\s+\S+`
- Stray standalone digits on a line: `^\d+$`
- Repeated dashes/underscores used as dividers: `^[-_]{3,}$`
- Scan artifacts: lines with only non-alphanumeric chars: `^[^a-zA-Z0-9\s]{3,}$`