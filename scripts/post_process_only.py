"""Post-processing only: run a PDF through the pipeline, save intermediate
text, then benchmark the post-processing step in any mode with full timing.

Usage:
  # Run pipeline (GPU), save intermediate text, then test post-processing:
  uv run python scripts/post_process_only.py raw/soal-1.pdf --mode llm
  uv run python scripts/post_process_only.py raw/soal-1.pdf --mode hybrid

  # Skip GPU — reuse saved intermediate from previous run:
  uv run python scripts/post_process_only.py --intermediate output/soal-1/intermediate.txt --mode llm
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Ensure src is on the path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def save_intermediate(pdf_path: str) -> tuple[list[str], str, str]:
    """Run the full pipeline in code mode and save intermediate text.

    Returns (merged_segments, stem, output_dir).
    """
    from pdf_to_latex import pdf_to_tex  # noqa — triggers model imports

    # We monkey-patch the post-processing to just save intermediate
    import pdf_to_latex.pdf_to_tex as pm

    original_main = pm.main

    intermediate_path = None
    result_merged = None
    result_stem = None
    result_output_dir = None

    def capturing_main(pdf_path_inner, out_path=None):
        nonlocal intermediate_path, result_merged, result_stem, result_output_dir

        stem = Path(pdf_path_inner).stem
        clean_stem = stem.removeprefix("raw-")
        result_stem = stem
        output_dir = Path("output") / clean_stem
        result_output_dir = str(output_dir)

        import fitz
        from PIL import Image
        import torch
        import gc

        from surya.layout import LayoutPredictor
        from surya.detection import DetectionPredictor
        from surya.foundation import FoundationPredictor
        from surya.recognition import RecognitionPredictor
        from pdf_to_latex.pdf_to_tex import (
            pdf_to_images, crop_formulas, build_tex,
            assemble_page, surya_to_latex_inline,
        )
        from surya.common.surya.schema import TaskNames
        from pdf_to_latex.pipeline_helpers import (
            extract_detection_bboxes, get_page_batch_size,
            get_recognition_batch_size, save_phase_json,
        )
        from pdf_to_latex.image_embed import process_page_images
        from pdf_to_latex.cross_page import merge_across_pages
        from pdf_to_latex.post_process import post_process

        print("Rendering PDF pages...")
        images = pdf_to_images(pdf_path_inner)
        batch_size = get_recognition_batch_size()

        # Phase 1: Layout
        print("Phase 1: Layout pass...")
        t0 = time.time()
        layout_predictor = LayoutPredictor()
        layout_results = layout_predictor(images)
        del layout_predictor
        gc.collect()
        torch.cuda.empty_cache()
        t1 = time.time()
        print(f"  Layout: {t1-t0:.1f}s")

        # Phase 2: Detection
        print("Phase 2: Detection pass...")
        det_predictor = DetectionPredictor()
        page_batch = get_page_batch_size()
        detection_results = []
        for i in range(0, len(images), page_batch):
            detection_results.extend(det_predictor(images[i:i + page_batch]))
            gc.collect()
            torch.cuda.empty_cache()
        bboxes = extract_detection_bboxes(detection_results)
        del det_predictor
        gc.collect()
        torch.cuda.empty_cache()
        t2 = time.time()
        print(f"  Detection: {t2-t1:.1f}s")

        # Phase 3: Recognition
        print("Phase 3: Recognition pass...")
        foundation = FoundationPredictor()
        rec_predictor = RecognitionPredictor(foundation)
        rec_results = []
        for i in range(0, len(images), page_batch):
            chunk_imgs = images[i:i + page_batch]
            chunk_bboxes = bboxes[i:i + page_batch]
            chunk_results = rec_predictor(
                chunk_imgs, bboxes=chunk_bboxes, recognition_batch_size=batch_size,
            )
            rec_results.extend(chunk_results)
            gc.collect()
            torch.cuda.empty_cache()

        pages_content = []
        raw_pages = []
        for page_idx, (image, layout, rec) in enumerate(
            zip(images, layout_results, rec_results), 1
        ):
            formula_bboxes = [b.bbox for b in layout.bboxes if b.label == "Formula"]
            crops = crop_formulas(image, formula_bboxes)
            if crops:
                tasks = [TaskNames.block_without_boxes] * len(crops)
                crop_bboxes = [[[0, 0, c.width, c.height]] for c in crops]
                tex_results = rec_predictor(crops, tasks, bboxes=crop_bboxes)
                block_formula_latex = [
                    (bbox, res.text_lines[0].text if res.text_lines else "")
                    for bbox, res in zip(formula_bboxes, tex_results)
                ]
            else:
                block_formula_latex = []

            image_embeds = process_page_images(
                image, layout.bboxes, clean_stem, page_idx, output_dir,
            )
            content = assemble_page(
                layout.bboxes, rec.text_lines, block_formula_latex,
                page_idx, image.size[0], image_embeds=image_embeds,
            )
            pages_content.append(content)
            raw_lines = [line.text.strip() for line in rec.text_lines if line.text.strip()]
            raw_pages.append(raw_lines)

        del rec_predictor, foundation
        gc.collect()
        torch.cuda.empty_cache()
        t3 = time.time()
        print(f"  Recognition + assemble: {t3-t2:.1f}s")

        # Cross-page merge
        merged = merge_across_pages(pages_content, raw_pages)
        t4 = time.time()
        print(f"  Cross-page merge: {t4-t3:.1f}s")

        # Save intermediate (no post-processing)
        intermediate_path = output_dir / "intermediate.txt"
        intermediate_path.write_text("\n\n==SEGMENT==\n\n".join(merged), encoding="utf-8")
        print(f"  Intermediate saved to {intermediate_path}")

        result_merged = merged
        print(f"Total GPU pipeline: {t4-t0:.1f}s")

    pm.main = capturing_main
    try:
        pm.main(str(pdf_path))
    finally:
        pm.main = original_main

    return result_merged, result_stem, result_output_dir


def post_process_file(
    text_path: str,
    mode: str = "llm",
    template_path: str | None = None,
    out_path: str | None = None,
) -> tuple[list[str], float]:
    """Run post-processing on a saved intermediate file.

    Returns (result_segments, total_time_seconds).
    """
    text = Path(text_path).read_text(encoding="utf-8")
    merged = text.split("\n\n==SEGMENT==\n\n")

    from pdf_to_latex.opencode_post import post_process_opencode, load_template, _build_prompt
    from pdf_to_latex.post_process import post_process

    if template_path:
        os.environ["POST_PROCESS_TEMPLATE"] = template_path
    else:
        os.environ.pop("POST_PROCESS_TEMPLATE", None)

    # Measure template loading
    t0 = time.time()
    tpl = load_template()
    t1 = time.time()
    template_time = t1 - t0
    print(f"  Template load: {template_time:.3f}s ({'loaded' if tpl else 'none'})")

    if mode == "code":
        t2 = time.time()
        result = [post_process(seg) for seg in merged]
        t3 = time.time()
        print(f"  Post-process: {t3-t2:.3f}s for {len(merged)} segment(s)")
        total = t3 - t2
        return result, total

    # hybrid or llm
    chunk_size = 2
    post_processed = []
    opencode_times = []
    total_start = time.time()

    for i in range(0, len(merged), chunk_size):
        chunk = merged[i:i + chunk_size]
        combined = "\n\n".join(chunk)

        start = time.time()
        processed = post_process_opencode(combined, mode=mode)
        elapsed = time.time() - start

        post_processed.append(processed)
        opencode_times.append(elapsed)
        print(f"  Chunk {i//chunk_size + 1}/{(len(merged) + chunk_size - 1)//chunk_size}: {elapsed:.1f}s")

    total = time.time() - total_start
    avg = sum(opencode_times) / len(opencode_times) if opencode_times else 0
    print(f"  OpenCode total: {sum(opencode_times):.1f}s over {len(opencode_times)} call(s)")
    print(f"  OpenCode avg: {avg:.1f}s per call")
    print(f"  Total post-process: {total:.1f}s")

    if out_path:
        combined = "\n\n".join(post_processed)
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(combined, encoding="utf-8")
        print(f"  Output saved to {out_path}")

    return post_processed, total


def main():
    parser = argparse.ArgumentParser(description="Post-processing benchmark")
    parser.add_argument("input", nargs="?", help="PDF path or intermediate text file")
    parser.add_argument("--mode", default="llm", choices=["code", "hybrid", "llm"],
                        help="Post-processing mode")
    parser.add_argument("--intermediate", help="Reuse saved intermediate file (skip GPU)")
    parser.add_argument("--template", help="Custom template path")
    parser.add_argument("--out", help="Output file path")

    args = parser.parse_args()

    if args.intermediate:
        # Skip GPU, process existing intermediate
        print(f"Using intermediate: {args.intermediate}")
        results, total = post_process_file(
            args.intermediate, args.mode, args.template, args.out,
        )
        print(f"Done in {total:.1f}s")
        return

    if not args.input:
        parser.print_help()
        sys.exit(1)

    input_path = Path(args.input)
    if input_path.suffix.lower() == ".pdf":
        # Run GPU pipeline, capture intermediate
        print(f"Running pipeline on {args.input}...")
        merged, stem, output_dir = save_intermediate(args.input)

        if merged is None:
            print("Pipeline failed to capture intermediate", file=sys.stderr)
            sys.exit(1)

        intermediate_path = Path(output_dir) / "intermediate.txt"
        print(f"\nPost-processing (mode={args.mode})...")
        results, total = post_process_file(
            str(intermediate_path), args.mode, args.template, args.out,
        )
        print(f"Total time: {total:.1f}s")
    else:
        # Treat as intermediate text file
        print(f"Processing intermediate: {args.input}")
        results, total = post_process_file(
            args.input, args.mode, args.template, args.out,
        )
        print(f"Done in {total:.1f}s")


if __name__ == "__main__":
    main()
