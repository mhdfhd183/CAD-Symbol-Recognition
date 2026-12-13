# import argparse, os, sys, subprocess, shutil, json
# from pathlib import Path
# from collections import Counter
# import numpy as np
#
# try:
#     import cv2
# except ImportError:
#     print("ERROR: opencv-python-headless required.")
#     sys.exit(1)
#
# WORK_DPI = 200
# SYMBOL_PAD = 0.12
# MERGE_DISTANCE = 15
# MAX_ASPECT = 6.0
#
# # --- v6 relaxed parameters ---
# LEAF_MIN_DEPTH = 2          # Was 4 -- lowered to keep solid shapes at depth 2-3
# PARENT_MIN_TEXT_SIZE = 25   # Was 32 -- tighter, combined with fill_ratio check
# PARENT_MAX_SIZE = 250       # Was 200 for grid_wiring, 400 cap on long side
# MAX_SYMBOL_AREA = 20000     # Keep at 20000 -- grid_wiring drawings are noisy at higher caps
# MAX_SYMBOL_AREA_LEGEND = 80000  # Keep at 80000 -- legends are cleaner
#
#
# def pdf_to_images(pdf_path, dpi, tmp_dir):
#     base = os.path.join(tmp_dir, "page")
#     r = subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf_path, base],
#                        capture_output=True, text=True)
#     if r.returncode != 0:
#         return []
#     return [str(f) for f in sorted(Path(tmp_dir).glob("page*"))]
#
#
# def get_depth(hier, idx):
#     d, p = 0, hier[idx][3]
#     while p != -1: d += 1; p = hier[p][3]
#     return d
#
#
# def classify_drawing(binary):
#     """
#     Analyze the drawing type by checking contour hierarchy depth distribution.
#     Returns 'grid_wiring' or 'legend'.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return "legend"
#
#     hier = hierarchy[0]
#     depth_hist = Counter()
#     for i in range(len(contours)):
#         area = cv2.contourArea(contours[i])
#         if 200 < area < 20000:
#             d = get_depth(hier, i)
#             depth_hist[d] += 1
#
#     deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
#     shallow_count = sum(v for d, v in depth_hist.items() if d < 3)
#
#     if deep_count > shallow_count * 1.5:
#         return "grid_wiring"
#     return "legend"
#
#
# def is_text_char(w, h, fill_ratio):
#     """
#     Tightened text filter: only skip small + nearly solid contours.
#     In v5 this was 'w < 32 and h < 32' which dropped small real symbols.
#     """
#     return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8
#
#
# def contour_extent(contour):
#     """Ratio of contour area to bounding box area. Compact shapes ~0.5-1.0, thin lines ~0.05-0.2."""
#     area = cv2.contourArea(contour)
#     if area == 0:
#         return 0
#     x, y, w, h = cv2.boundingRect(contour)
#     bbox_area = w * h
#     return area / bbox_area if bbox_area > 0 else 0
#
#
# def find_symbols_grid_wiring(binary):
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     # v6: Adaptive leaf depth threshold.
#     # Some drawings (like 22_PDFsam) have thousands of depth 2-3 leaf noise contours
#     # that overwhelm the merge step. Detect this and use depth >= 4 for noisy drawings.
#     shallow_leaf_count = sum(1 for i in range(n)
#                              if hier[i][2] == -1
#                              and 200 < cv2.contourArea(contours[i]) < MAX_SYMBOL_AREA
#                              and 2 <= depth_map[i] < 4)
#     leaf_depth_threshold = 4 if shallow_leaf_count > 500 else LEAF_MIN_DEPTH
#     if leaf_depth_threshold != LEAF_MIN_DEPTH:
#         print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
#             shallow_leaf_count, leaf_depth_threshold))
#
#     symbols = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area < 200 or area > MAX_SYMBOL_AREA:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#
#         asp = long / short
#         depth = depth_map[i]
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             max_child_area = 0
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 max_child_area = max(max_child_area, ca)
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries (large, has parent children, shallow)
#             if has_parent_child and depth <= 2 and area > 3000:
#                 continue
#
#             # Skip near-solid blocks (walls, filled rooms)
#             if fill_ratio > 0.9:
#                 continue
#
#             # v6: Tightened text filter -- must be small AND nearly solid
#             if is_text_char(w, h, fill_ratio):
#                 continue
#
#             # v6: Relaxed aspect filter for parents -- allow asp up to 8 if has children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit:
#                 continue
#
#             # Skip wire segments (depth 2, no parent children, thin)
#             if depth <= 2 and not has_parent_child and asp > 3:
#                 continue
#
#             # v6 UNIFIED SIZE CHECK: replace the old split 120px gap with single range
#             # Parent is a fixture if short >= 20px and long <= 200px at depth >= 2
#             if depth >= 2 and short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2),
#                     "type": "fixture",
#                 })
#
#         else:
#             # Leaf contour (solid shape, no children)
#             # v6: Adaptive leaf depth threshold based on drawing noise level
#             if depth < leaf_depth_threshold: continue
#             if short < 20 or long > 400: continue
#             # Reject wire segments: either small+thin or medium+elongated
#             if short < 25 and asp > 3: continue
#             if asp > 3.5 and short < 100: continue
#             # v6: Extent filter -- reject thin wire fragments (extent < 0.25)
#             ext = contour_extent(contours[i])
#             if ext < 0.25: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "fixture_solid",
#             })
#
#     return symbols
#
#
# def find_symbols_legend(binary):
#     """Extract symbols from legend/simple drawings (e.g. E0-00H)."""
#     # v6: Adaptive morphological opening for noisy legend drawings.
#     # Heavy wiring creates thousands of internal contours. Use RETR_TREE count
#     # to detect this and apply opening to thin lines before contour detection.
#     precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     noisy_count = sum(1 for c in precheck if 200 < cv2.contourArea(c) < 80000)
#     if noisy_count > 1000:
#         kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
#         binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
#         print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)
#
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     symbols = []
#
#     for i, contour in enumerate(contours):
#         area = cv2.contourArea(contour)
#         if area < 200 or area > MAX_SYMBOL_AREA_LEGEND:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contour)
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#         asp = long / short
#         depth = depth_map[i]
#         if asp > MAX_ASPECT: continue
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries
#             if has_parent_child and area > 5000: continue
#
#             # Skip near-solid blocks
#             if fill_ratio > 0.9: continue
#
#             # v6: Tightened text filter
#             if is_text_char(w, h, fill_ratio): continue
#
#             # v6: Relaxed aspect for parents with children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit: continue
#
#             # v6 UNIFIED SIZE CHECK -- single range, no gap
#             if short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2), "type": "symbol",
#                 })
#         else:
#             # Leaf: solid fixture shape
#             # v6: Extent filter -- reject thin wire fragments (extent < 0.25)
#             ext = contour_extent(contours[i])
#             if ext < 0.25: continue
#             # Reject wire segments
#             if short < 25 and asp > 3: continue
#             if asp > 3.5 and short < 100: continue
#             if short < 12 or long > 400: continue
#             if asp > MAX_ASPECT: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "symbol_solid",
#             })
#
#     return symbols
#
#
# def find_symbols(image_path):
#     """Auto-detect drawing type and extract symbols."""
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return []
#     _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     dtype = classify_drawing(binary)
#     print("    [drawing type: %s]" % dtype)
#
#     if dtype == "grid_wiring":
#         return find_symbols_grid_wiring(binary)
#     else:
#         return find_symbols_legend(binary)
#
#
# def merge_close(symbols, distance=MERGE_DISTANCE):
#     if not symbols:
#         return []
#     boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0]+s["bbox"][2],
#               s["bbox"][1]+s["bbox"][3], s] for s in symbols]
#     merged = True
#     while merged:
#         merged = False
#         new_boxes, used = [], set()
#         for i in range(len(boxes)):
#             if i in used: continue
#             bx1, by1, bx2, by2, sym = boxes[i]
#             for j in range(i+1, len(boxes)):
#                 if j in used: continue
#                 ax1, ay1, ax2, ay2, _ = boxes[j]
#                 if max(0, max(bx1,ax1)-min(bx2,ax2)) < distance and \
#                    max(0, max(by1,ay1)-min(by2,ay2)) < distance:
#                     bx1, by1 = min(bx1, ax1), min(by1, ay1)
#                     bx2, by2 = max(bx2, ax2), max(by2, ay2)
#                     used.add(j)
#                     merged = True
#             new_boxes.append([bx1, by1, bx2, by2, sym])
#             used.add(i)
#         boxes = new_boxes
#
#     result = []
#     for bx1, by1, bx2, by2, sym in boxes:
#         w, h = bx2-bx1, by2-by1
#         asp = max(w,h)/min(w,h) if min(w,h)>0 else 0
#         # v6: Post-merge noise filter
#         # Skip tiny fragments (both dimensions < 18px)
#         if w < 18 and h < 18:
#             continue
#         # Skip very elongated shapes (asp > 5) at small size -- wire fragments
#         if asp > 5 and (w < 40 or h < 40):
#             continue
#         result.append({
#             "bbox": (bx1, by1, w, h), "area": w*h,
#             "depth": sym.get("depth", 0),
#             "fill_ratio": sym.get("fill_ratio", 0),
#             "type": sym.get("type", "?"),
#             "asp": round(asp, 1),
#         })
#     return result
#
#
# def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
#     saved = []
#     ih, iw = img_bgr.shape[:2]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = sym["bbox"]
#         dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
#         x1, y1 = max(0, x-dx), max(0, y-dy)
#         x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
#         crop = img_bgr[y1:y2, x1:x2]
#         name = "%s_symbol_%04d.png" % (page_name, idx)
#         cv2.imwrite(os.path.join(output_dir, name), crop)
#         saved.append({"file": name, "bbox": [int(x1),int(y1),int(x2-x1),int(y2-y1)]})
#     return saved
#
#
# def draw_debug(img_bgr, symbols, page_name, output_dir):
#     if img_bgr is None:
#         return ""
#     scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
#     vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
#     colors = [(0,255,0),(255,0,0),(0,0,255),(0,255,255),(255,0,255)]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = [int(v*scale) for v in sym["bbox"]]
#         c = colors[idx % len(colors)]
#         cv2.rectangle(vis, (x,y), (x+w, y+h), c, 2)
#         cv2.putText(vis, str(idx), (x, max(y-5, 10)),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
#     cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)
#
#
# def process_pdf(pdf_path, output_dir, dpi):
#     pdf_name = Path(pdf_path).stem
#     print("Processing: " + pdf_name)
#     tmp_dir = os.path.join(output_dir, "_tmp_" + pdf_name)
#     pdf_out = os.path.join(output_dir, pdf_name)
#     os.makedirs(tmp_dir, exist_ok=True)
#     os.makedirs(pdf_out, exist_ok=True)
#
#     images = pdf_to_images(pdf_path, dpi, tmp_dir)
#     if not images:
#         shutil.rmtree(tmp_dir, ignore_errors=True)
#         return {"pdf": pdf_name, "pages": 0, "symbols_found": 0, "symbols_detail": []}
#
#     all_detail = []
#     for page_idx, img_path in enumerate(images):
#         page_name = "%s_page%03d" % (pdf_name, page_idx)
#         sys.stdout.write("  Page %d/%d ..." % (page_idx+1, len(images)))
#         syms = find_symbols(img_path)
#         raw_n = len(syms)
#         syms = merge_close(syms)
#         print(" raw=%d  merged=%d" % (raw_n, len(syms)))
#
#         img_bgr = cv2.imread(img_path)
#         if img_bgr is not None:
#             crops = extract_crops(img_bgr, syms, SYMBOL_PAD, pdf_out, page_name)
#             draw_debug(img_bgr, syms, page_name, pdf_out)
#         else:
#             crops = []
#
#         for ci, sym in zip(crops, syms):
#             detail = dict(ci)
#             detail["page"] = page_idx
#             detail["page_name"] = page_name
#             detail["features"] = {k:v for k,v in sym.items()}
#             all_detail.append(detail)
#
#     shutil.rmtree(tmp_dir, ignore_errors=True)
#     manifest = {"pdf": pdf_name, "source": pdf_path, "pages": len(images),
#                 "symbols_found": len(all_detail), "symbols": all_detail}
#     with open(os.path.join(pdf_out, "manifest.json"), "w") as f:
#         json.dump(manifest, f, indent=2)
#     print("  => %d symbols" % len(all_detail))
#     return manifest
#
#
# def main():
#     parser = argparse.ArgumentParser(description="Extract symbols from electrical drawings v6")
#     parser.add_argument("input_dir")
#     parser.add_argument("--output-dir", "-o", default="/home/linux/extracted_symbols_v6")
#     parser.add_argument("--dpi", type=int, default=WORK_DPI)
#     parser.add_argument("--single", "-s")
#     args = parser.parse_args()
#
#     if not shutil.which("pdftoppm"):
#         print("ERROR: pdftoppm not found"); sys.exit(1)
#
#     os.makedirs(args.output_dir, exist_ok=True)
#     pdf_files = [args.single] if args.single else sorted(str(p) for p in Path(args.input_dir).glob("*.pdf"))
#     if not pdf_files:
#         print("No PDFs found"); sys.exit(0)
#
#     print("Found %d PDF(s) -> %s" % (len(pdf_files), args.output_dir))
#     print("v6 params: leaf_min_depth=%d, area_max=%d, text_filter=%dpix+fill>%.1f, parent_max=%dpx" % (
#         LEAF_MIN_DEPTH, MAX_SYMBOL_AREA, PARENT_MIN_TEXT_SIZE, 0.8, PARENT_MAX_SIZE))
#     print("-"*60)
#     total, summary = 0, []
#     for p in pdf_files:
#         r = process_pdf(p, args.output_dir, args.dpi)
#         total += r["symbols_found"]
#         summary.append(r)
#
#     with open(os.path.join(args.output_dir, "summary.json"), "w") as f:
#         json.dump({"total_pdfs": len(pdf_files), "total_symbols": total,
#                    "pdfs": [{"pdf":r["pdf"],"pages":r["pages"],"symbols":r["symbols_found"]} for r in summary]},
#                   f, indent=2)
#     print("-"*60)
#     print("DONE: %d symbols from %d PDF(s)" % (total, len(pdf_files)))
#     for r in summary:
#         print("  %s: %d symbols, %d page(s)" % (r["pdf"], r["symbols_found"], r["pages"]))












# import os
# import sys
# import json
# from pathlib import Path
# from collections import Counter
# import numpy as np
#
# try:
#     import cv2
# except ImportError:
#     print("ERROR: opencv-python-headless required.")
#     sys.exit(1)
#
# WORK_DPI = 200
# SYMBOL_PAD = 0.12
# MERGE_DISTANCE = 15
# MAX_ASPECT = 6.0
#
# # --- v6 relaxed parameters ---
# LEAF_MIN_DEPTH = 2          # Was 4 -- lowered to keep solid shapes at depth 2-3
# PARENT_MIN_TEXT_SIZE = 25   # Was 32 -- tighter, combined with fill_ratio check
# PARENT_MAX_SIZE = 250       # Was 200 for grid_wiring, 400 cap on long side
# MAX_SYMBOL_AREA = 20000     # Keep at 20000 -- grid_wiring drawings are noisy at higher caps
# MAX_SYMBOL_AREA_LEGEND = 80000  # Keep at 80000 -- legends are cleaner
#
#
# def get_depth(hier, idx):
#     d, p = 0, hier[idx][3]
#     while p != -1: d += 1; p = hier[p][3]
#     return d
#
#
# def classify_drawing(binary):
#     """
#     Analyze the drawing type by checking contour hierarchy depth distribution.
#     Returns 'grid_wiring' or 'legend'.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return "legend"
#
#     hier = hierarchy[0]
#     depth_hist = Counter()
#     for i in range(len(contours)):
#         area = cv2.contourArea(contours[i])
#         if 200 < area < 20000:
#             d = get_depth(hier, i)
#             depth_hist[d] += 1
#
#     deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
#     shallow_count = sum(v for d, v in depth_hist.items() if d < 3)
#
#     if deep_count > shallow_count * 1.5:
#         return "grid_wiring"
#     return "legend"
#
#
# def is_text_char(w, h, fill_ratio):
#     """
#     Tightened text filter: only skip small + nearly solid contours.
#     """
#     return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8
#
#
# def contour_extent(contour):
#     """Ratio of contour area to bounding box area."""
#     area = cv2.contourArea(contour)
#     if area == 0:
#         return 0
#     x, y, w, h = cv2.boundingRect(contour)
#     bbox_area = w * h
#     return area / bbox_area if bbox_area > 0 else 0
#
#
# def find_symbols_grid_wiring(binary):
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     # Adaptive leaf depth threshold.
#     shallow_leaf_count = sum(1 for i in range(n)
#                              if hier[i][2] == -1
#                              and 200 < cv2.contourArea(contours[i]) < MAX_SYMBOL_AREA
#                              and 2 <= depth_map[i] < 4)
#     leaf_depth_threshold = 4 if shallow_leaf_count > 500 else LEAF_MIN_DEPTH
#     if leaf_depth_threshold != LEAF_MIN_DEPTH:
#         print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
#             shallow_leaf_count, leaf_depth_threshold))
#
#     symbols = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area < 200 or area > MAX_SYMBOL_AREA:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#
#         asp = long / short
#         depth = depth_map[i]
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             max_child_area = 0
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 max_child_area = max(max_child_area, ca)
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries (large, has parent children, shallow)
#             if has_parent_child and depth <= 2 and area > 3000:
#                 continue
#
#             # Skip near-solid blocks (walls, filled rooms)
#             if fill_ratio > 0.9:
#                 continue
#
#             # Tightened text filter
#             if is_text_char(w, h, fill_ratio):
#                 continue
#
#             # Relaxed aspect filter for parents -- allow asp up to 8 if has children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit:
#                 continue
#
#             # Skip wire segments
#             if depth <= 2 and not has_parent_child and asp > 3:
#                 continue
#
#             # Parent size check
#             if depth >= 2 and short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2),
#                     "type": "fixture",
#                 })
#
#         else:
#             # Leaf contour
#             if depth < leaf_depth_threshold: continue
#             if short < 20 or long > 400: continue
#             if short < 25 and asp > 3: continue
#             if asp > 3.5 and short < 100: continue
#             ext = contour_extent(contours[i])
#             if ext < 0.25: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "fixture_solid",
#             })
#
#     return symbols
#
#
# def find_symbols_legend(binary):
#     precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     noisy_count = sum(1 for c in precheck if 200 < cv2.contourArea(c) < 80000)
#     if noisy_count > 1000:
#         kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
#         binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
#         print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)
#
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     symbols = []
#
#     for i, contour in enumerate(contours):
#         area = cv2.contourArea(contour)
#         if area < 200 or area > MAX_SYMBOL_AREA_LEGEND:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contour)
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#         asp = long / short
#         depth = depth_map[i]
#         if asp > MAX_ASPECT: continue
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             if has_parent_child and area > 5000: continue
#             if fill_ratio > 0.9: continue
#             if is_text_char(w, h, fill_ratio): continue
#
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit: continue
#
#             if short >= 20 and long <= 200:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2), "type": "symbol",
#                 })
#         else:
#             ext = contour_extent(contours[i])
#             if ext < 0.25: continue
#             if short < 25 and asp > 3: continue
#             if asp > 3.5 and short < 100: continue
#             if short < 12 or long > 400: continue
#             if asp > MAX_ASPECT: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "symbol_solid",
#             })
#
#     return symbols
#
#
# def find_symbols(image_path):
#     """Auto-detect drawing type and extract symbols."""
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return []
#     _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     dtype = classify_drawing(binary)
#     print("    [drawing type: %s]" % dtype)
#
#     if dtype == "grid_wiring":
#         return find_symbols_grid_wiring(binary)
#     else:
#         return find_symbols_legend(binary)
#
#
# def merge_close(symbols, distance=MERGE_DISTANCE):
#     if not symbols:
#         return []
#     boxes = [[s["bbox"][0], s["bbox"][1], s["bbox"][0]+s["bbox"][2],
#               s["bbox"][1]+s["bbox"][3], s] for s in symbols]
#     merged = True
#     while merged:
#         merged = False
#         new_boxes, used = [], set()
#         for i in range(len(boxes)):
#             if i in used: continue
#             bx1, by1, bx2, by2, sym = boxes[i]
#             for j in range(i+1, len(boxes)):
#                 if j in used: continue
#                 ax1, ay1, ax2, ay2, _ = boxes[j]
#                 if max(0, max(bx1,ax1)-min(bx2,ax2)) < distance and \
#                    max(0, max(by1,ay1)-min(by2,ay2)) < distance:
#                     bx1, by1 = min(bx1, ax1), min(by1, ay1)
#                     bx2, by2 = max(bx2, ax2), max(by2, ay2)
#                     used.add(j)
#                     merged = True
#             new_boxes.append([bx1, by1, bx2, by2, sym])
#             used.add(i)
#         boxes = new_boxes
#
#     result = []
#     for bx1, by1, bx2, by2, sym in boxes:
#         w, h = bx2-bx1, by2-by1
#         asp = max(w,h)/min(w,h) if min(w,h)>0 else 0
#         if w < 18 and h < 18:
#             continue
#         if asp > 5 and (w < 40 or h < 40):
#             continue
#         result.append({
#             "bbox": (bx1, by1, w, h), "area": w*h,
#             "depth": sym.get("depth", 0),
#             "fill_ratio": sym.get("fill_ratio", 0),
#             "type": sym.get("type", "?"),
#             "asp": round(asp, 1),
#         })
#     return result
#
#
# def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
#     saved = []
#     ih, iw = img_bgr.shape[:2]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = sym["bbox"]
#         dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
#         x1, y1 = max(0, x-dx), max(0, y-dy)
#         x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
#         crop = img_bgr[y1:y2, x1:x2]
#         name = "%s_symbol_%04d.png" % (page_name, idx)
#         cv2.imwrite(os.path.join(output_dir, name), crop)
#         saved.append({"file": name, "bbox": [int(x1),int(y1),int(x2-x1),int(y2-y1)]})
#     return saved
#
#
# def draw_debug(img_bgr, symbols, page_name, output_dir):
#     if img_bgr is None:
#         return ""
#     scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
#     vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
#     colors = [(0,255,0),(255,0,0),(0,0,255),(0,255,255),(255,0,255)]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = [int(v*scale) for v in sym["bbox"]]
#         c = colors[idx % len(colors)]
#         cv2.rectangle(vis, (x,y), (x+w, y+h), c, 2)
#         cv2.putText(vis, str(idx), (x, max(y-5, 10)),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
#     cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)
#
#
# # --- New Single Image Processing function ---
# def process_image(image_path, output_dir):
#     """
#     Extracts symbols from a single provided image path.
#     """
#     path_obj = Path(image_path)
#     if not path_obj.exists():
#         print(f"ERROR: Image file not found: {image_path}")
#         return None
#
#     image_name = path_obj.stem
#     print(f"Processing image: {image_name}")
#
#     # Create subfolder inside output_dir for this specific image's crops
#     image_out_dir = os.path.join(output_dir, image_name)
#     os.makedirs(image_out_dir, exist_ok=True)
#
#     # 1. Detect contours and preliminary symbols
#     raw_symbols = find_symbols(str(path_obj))
#     raw_count = len(raw_symbols)
#
#     # 2. Merge overlapping or close boundaries
#     merged_symbols = merge_close(raw_symbols)
#     print(f"  Detected raw structures: {raw_count} | Merged symbols: {len(merged_symbols)}")
#
#     # 3. Read color image for visual cropping and debug annotations
#     img_bgr = cv2.imread(str(path_obj))
#     if img_bgr is None:
#         print(f"ERROR: Failed to load color data from image: {image_path}")
#         return None
#
#     # Crop out target features
#     crops = extract_crops(img_bgr, merged_symbols, SYMBOL_PAD, image_out_dir, image_name)
#     # Generate visual verification copy
#     draw_debug(img_bgr, merged_symbols, image_name, image_out_dir)
#
#     # 4. Construct Manifest details
#     all_details = []
#     for crop_info, sym in zip(crops, merged_symbols):
#         detail = dict(crop_info)
#         detail["features"] = {k: v for k, v in sym.items()}
#         all_details.append(detail)
#
#     manifest = {
#         "image_name": image_name,
#         "source": str(path_obj),
#         "symbols_found": len(all_details),
#         "symbols": all_details
#     }
#
#     # Save manifest output inside output directory
#     manifest_path = os.path.join(image_out_dir, "manifest.json")
#     with open(manifest_path, "w") as f:
#         json.dump(manifest, f, indent=2)
#
#     print(f"  => Process complete. Saved {len(all_details)} symbols to: {image_out_dir}")
#     return manifest
#
#
# def main():
#     # if len(sys.argv) < 2:
#     #     print("Usage: python script.py <path_to_image> [output_directory]")
#     #     sys.exit(1)
#
#     input_img = 'page_11.png'
#     output_dir = "./extracted_symbols_v6"
#
#     os.makedirs(output_dir, exist_ok=True)
#     process_image(input_img, output_dir)
#
#
# if __name__ == "__main__":
#     main()



















# Hermes script:
# import argparse, os, sys, subprocess, shutil, json
# from pathlib import Path
# from collections import Counter
# import numpy as np
#
# try:
#     import cv2
# except ImportError:
#     print("ERROR: opencv-python-headless required.")
#     sys.exit(1)
#
# WORK_DPI = 200
# SYMBOL_PAD = 0.12
# MERGE_DISTANCE = 15
# MAX_ASPECT = 6.0
#
# # --- v6 relaxed parameters (at reference 200 DPI) ---
# LEAF_MIN_DEPTH = 2
# PARENT_MIN_TEXT_SIZE = 25
# PARENT_MAX_SIZE = 250
# MAX_SYMBOL_AREA = 20000
# MAX_SYMBOL_AREA_LEGEND = 80000
#
#
# def scale_val(base_val, s):
#     """Scale a pixel threshold by scale factor s, with a minimum floor."""
#     return max(3, int(base_val * s))
#
#
# def pdf_to_images(pdf_path, dpi, tmp_dir):
#     base = os.path.join(tmp_dir, "page")
#     r = subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf_path, base],
#                        capture_output=True, text=True)
#     if r.returncode != 0:
#         return []
#     return [str(f) for f in sorted(Path(tmp_dir).glob("page*"))]
#
#
# def get_depth(hier, idx):
#     d, p = 0, hier[idx][3]
#     while p != -1: d += 1; p = hier[p][3]
#     return d
#
#
# def classify_drawing(binary, s=1.0):
#     """
#     Analyze the drawing type by checking contour hierarchy depth distribution.
#     Returns 'grid_wiring' or 'legend'.
#     s: scale factor (dpi / WORK_DPI) for threshold adaptation.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return "legend"
#
#     hier = hierarchy[0]
#     area_min = scale_val(200, s)
#     area_max = scale_val(20000, s)
#     depth_hist = Counter()
#     for i in range(len(contours)):
#         area = cv2.contourArea(contours[i])
#         if area_min < area < area_max:
#             d = get_depth(hier, i)
#             depth_hist[d] += 1
#
#     deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
#     shallow_count = sum(v for d, v in depth_hist.items() if d < 3)
#
#     if deep_count > shallow_count * 1.5:
#         return "grid_wiring"
#     return "legend"
#
#
# def is_text_char(w, h, fill_ratio):
#     """
#     Tightened text filter: only skip small + nearly solid contours.
#     In v5 this was 'w < 32 and h < 32' which dropped small real symbols.
#     """
#     return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8
#
#
# def contour_extent(contour):
#     """Ratio of contour area to bounding box area. Compact shapes ~0.5-1.0, thin lines ~0.05-0.2."""
#     area = cv2.contourArea(contour)
#     if area == 0:
#         return 0
#     x, y, w, h = cv2.boundingRect(contour)
#     bbox_area = w * h
#     return area / bbox_area if bbox_area > 0 else 0
#
#
# def find_symbols_unified(binary, s=1.0):
#     """Unified symbol extraction that doesn't depend on hierarchy depth.
#
#     Used when the contour hierarchy is shallow (max depth <= 2), which
#     happens when images are cropped and room boundaries disappear.
#     Relies purely on geometric properties: area, aspect, extent, fill.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#
#     # Scale-dependent thresholds
#     area_min = scale_val(200, s)
#     area_max = scale_val(MAX_SYMBOL_AREA, s)
#     short_min = scale_val(20, s)
#     long_max = scale_val(400, s)
#     text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)
#
#     symbols = []
#
#     for i, contour in enumerate(contours):
#         area = cv2.contourArea(contour)
#         if area < area_min or area > area_max:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contour)
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#
#         asp = long / short
#         depth = get_depth(hier, i)
#
#         # Skip very elongated shapes (wires)
#         if asp > MAX_ASPECT: continue
#         if short < scale_val(25, s) and asp > 3: continue
#         if asp > 3.5 and short < scale_val(100, s): continue
#
#         # Extent filter -- reject thin wire fragments
#         ext = contour_extent(contour)
#         if ext < 0.25: continue
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip near-solid blocks (walls, filled regions)
#             if fill_ratio > 0.9: continue
#
#             # Skip text
#             if w < text_size and h < text_size and fill_ratio > 0.8: continue
#
#             # Relaxed aspect for parents with children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit: continue
#
#             # Size check -- more permissive than depth-based strategies
#             if short >= short_min and long <= long_max:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2), "type": "symbol",
#                 })
#         else:
#             # Leaf contour -- solid shape
#             if short < short_min or long > long_max: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "symbol_solid",
#             })
#
#     return symbols
#
#
# def find_symbols_grid_wiring(binary, s=1.0):
#     """Extract symbols from grid-wiring style drawings.
#
#     s: scale factor relative to reference 200 DPI image (from compute_scale).
#         All pixel thresholds are scaled by s.
#     """
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     # Scale-dependent thresholds
#     area_min = scale_val(200, s)
#     area_max = scale_val(MAX_SYMBOL_AREA, s)
#     short_min = scale_val(20, s)
#     long_max = scale_val(200, s)
#     long_max_leaf = scale_val(400, s)
#     short_min_leaf = scale_val(12, s)
#     text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)
#     merge_dist = scale_val(MERGE_DISTANCE, s)
#
#     # v6: Adaptive leaf depth threshold.
#     shallow_leaf_count = sum(1 for i in range(n)
#                              if hier[i][2] == -1
#                              and area_min < cv2.contourArea(contours[i]) < area_max
#                              and 2 <= depth_map[i] < 4)
#     leaf_depth_thresh = 4 if shallow_leaf_count > scale_val(500, s) else LEAF_MIN_DEPTH
#     if leaf_depth_thresh != LEAF_MIN_DEPTH:
#         print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
#             shallow_leaf_count, leaf_depth_thresh))
#
#     symbols = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area < area_min or area > area_max:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#
#         asp = long / short
#         depth = depth_map[i]
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             max_child_area = 0
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 max_child_area = max(max_child_area, ca)
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries (large, has parent children, shallow)
#             if has_parent_child and depth <= 2 and area > scale_val(3000, s):
#                 continue
#
#             # Skip near-solid blocks (walls, filled rooms)
#             if fill_ratio > 0.9:
#                 continue
#
#             # v6: Tightened text filter -- must be small AND nearly solid
#             if w < text_size and h < text_size and fill_ratio > 0.8:
#                 continue
#
#             # v6: Relaxed aspect filter for parents -- allow asp up to 8 if has children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit:
#                 continue
#
#             # Skip wire segments (depth 2, no parent children, thin)
#             if depth <= 2 and not has_parent_child and asp > 3:
#                 continue
#
#             # v6 UNIFIED SIZE CHECK
#             if depth >= 2 and short >= short_min and long <= long_max:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2),
#                     "type": "fixture",
#                 })
#
#         else:
#             # Leaf contour (solid shape, no children)
#             if depth < leaf_depth_thresh: continue
#             if short < short_min or long > long_max_leaf: continue
#             # Reject wire segments
#             if short < scale_val(25, s) and asp > 3: continue
#             if asp > 3.5 and short < scale_val(100, s): continue
#             # v6: Extent filter
#             ext = contour_extent(contours[i])
#             if ext < 0.25: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "fixture_solid",
#             })
#
#     return symbols
#
#
# def find_symbols_legend(binary, s=1.0):
#     """Extract symbols from legend/simple drawings (e.g. E0-00H).
#
#     s: scale factor relative to reference 200 DPI image (from compute_scale).
#     """
#     # Scale-dependent thresholds
#     area_min = scale_val(200, s)
#     area_max = scale_val(MAX_SYMBOL_AREA_LEGEND, s)
#     short_min = scale_val(20, s)
#     long_max = scale_val(200, s)
#     long_max_leaf = scale_val(400, s)
#     text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)
#
#     # v6: Adaptive morphological opening for noisy legend drawings.
#     precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     noisy_count = sum(1 for c in precheck if area_min < cv2.contourArea(c) < area_max)
#     if noisy_count > scale_val(1000, s):
#         kernel_size = max(3, int(3 * s))
#         if kernel_size % 2 == 0: kernel_size += 1
#         kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
#         binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
#         print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)
#
#     contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours:
#         return []
#
#     hier = hierarchy[0]
#     n = len(contours)
#     is_parent = {i for i in range(n) if hier[i][2] != -1}
#     depth_map = {i: get_depth(hier, i) for i in range(n)}
#
#     symbols = []
#
#     for i, contour in enumerate(contours):
#         area = cv2.contourArea(contour)
#         if area < area_min or area > area_max:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contour)
#         short, long = min(w, h), max(w, h)
#         if short == 0: continue
#         asp = long / short
#         depth = depth_map[i]
#         if asp > MAX_ASPECT: continue
#
#         if i in is_parent:
#             child_idx = hier[i][2]
#             total_child_area = 0
#             has_parent_child = False
#             while child_idx != -1:
#                 ca = cv2.contourArea(contours[child_idx])
#                 total_child_area += ca
#                 if child_idx in is_parent: has_parent_child = True
#                 child_idx = hier[child_idx][0]
#
#             fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0
#
#             # Skip room boundaries
#             if has_parent_child and area > scale_val(5000, s): continue
#
#             # Skip near-solid blocks
#             if fill_ratio > 0.9: continue
#
#             # v6: Tightened text filter
#             if w < text_size and h < text_size and fill_ratio > 0.8: continue
#
#             # v6: Relaxed aspect for parents with children
#             real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
#             if asp > real_asp_limit: continue
#
#             # v6 UNIFIED SIZE CHECK -- single range, no gap
#             if short >= short_min and long <= long_max:
#                 symbols.append({
#                     "bbox": (x, y, w, h), "depth": depth,
#                     "fill_ratio": round(fill_ratio, 2), "type": "symbol",
#                 })
#         else:
#             # Leaf: solid fixture shape
#             # v6: Extent filter
#             ext = contour_extent(contour)
#             if ext < 0.25: continue
#             # Reject wire segments
#             if short < scale_val(25, s) and asp > 3: continue
#             if asp > 3.5 and short < scale_val(100, s): continue
#             if short < scale_val(12, s) or long > long_max_leaf: continue
#             if asp > MAX_ASPECT: continue
#
#             symbols.append({
#                 "bbox": (x, y, w, h), "depth": depth,
#                 "fill_ratio": 1.0, "type": "symbol_solid",
#             })
#
#     return symbols
#
#
# def find_symbols(image_path, s=1.0):
#     """Auto-detect drawing type and extract symbols.
#
#     s: scale factor (dpi / WORK_DPI). 1.0 = full 200 DPI.
#     """
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return []
#
#     if s < 0.9:
#         print("    [scale factor: %.3f (dpi=%d) -- thresholds adjusted]" % (s, int(s * WORK_DPI)))
#
#     _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     dtype = classify_drawing(binary, s)
#     print("    [drawing type: %s]" % dtype)
#
#     # Check hierarchy depth to detect if classification is reliable.
#     # Cropped images have shallow hierarchies where classification is unreliable.
#     contours_check, hier_check = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     max_depth = 0
#     if contours_check and hier_check is not None:
#         hier = hier_check[0]
#         for i in range(len(contours_check)):
#             d = get_depth(hier, i)
#             if d > max_depth:
#                 max_depth = d
#
#     # If hierarchy is shallow (max_depth <= 3), classification is unreliable.
#     # Try both strategies and pick the one that finds more symbols.
#     shallow = max_depth <= 3
#     if shallow:
#         print("    [shallow hierarchy (max_depth=%d), trying both strategies]" % max_depth)
#         syms_gw = find_symbols_grid_wiring(binary, s)
#         syms_leg = find_symbols_legend(binary, s)
#         if len(syms_leg) > len(syms_gw):
#             print("    [using legend: %d > grid_wiring: %d]" % (len(syms_leg), len(syms_gw)))
#             syms = syms_leg
#         else:
#             print("    [using grid_wiring: %d > legend: %d]" % (len(syms_gw), len(syms_leg)))
#             syms = syms_gw
#
#         # If both are sparse, try unified
#         if len(syms) < 10:
#             syms_unified = find_symbols_unified(binary, s)
#             if len(syms_unified) > len(syms):
#                 print("    [using unified: %d > %d]" % (len(syms_unified), len(syms)))
#                 return syms_unified
#         return syms
#     else:
#         # Deep hierarchy -- classification is reliable, use the chosen strategy
#         if dtype == "grid_wiring":
#             return find_symbols_grid_wiring(binary, s)
#         else:
#             return find_symbols_legend(binary, s)
#
#
# def merge_close(symbols, distance=MERGE_DISTANCE, s=1.0):
#     """Merge nearby duplicate detections using single-pass union-find.
#
#     Only merges original symbols whose bounding boxes are within `distance`
#     of each other. Prevents chain-merging where a merged box grows and
#     absorbs distant symbols.
#     """
#     if not symbols:
#         return []
#     scaled_dist = max(3, int(distance * s))
#     n = len(symbols)
#
#     # Compute centers
#     centers = []
#     for sym in symbols:
#         x, y, w, h = sym["bbox"]
#         centers.append((x + w / 2, y + h / 2))
#
#     # Union-find
#     parent = list(range(n))
#
#     def find(x):
#         while parent[x] != x:
#             parent[x] = parent[parent[x]]
#             x = parent[x]
#         return x
#
#     def union(a, b):
#         ra, rb = find(a), find(b)
#         if ra != rb:
#             parent[ra] = rb
#
#     # Only check pairs within a reasonable distance (spatial indexing)
#     # Sort by x-coordinate for sweep-line approach
#     indices = sorted(range(n), key=lambda i: centers[i][0])
#     for ii in range(n):
#         i = indices[ii]
#         cx1, cy1 = centers[i]
#         for jj in range(ii + 1, n):
#             j = indices[jj]
#             cx2, cy2 = centers[j]
#             if cx2 - cx1 > scaled_dist:
#                 break  # All further j are even farther in x
#             if abs(cy2 - cy1) <= scaled_dist:
#                 union(i, j)
#
#     # Group by cluster
#     from collections import defaultdict
#     clusters = defaultdict(list)
#     for i in range(n):
#         clusters[find(i)].append(i)
#
#     result = []
#     min_dim = max(3, int(18 * s))
#     min_asp_dim = max(3, int(40 * s))
#     for root, members in clusters.items():
#         if len(members) == 1:
#             sym = symbols[members[0]]
#             x, y, w, h = sym["bbox"]
#             asp = max(w, h) / min(w, h) if min(w, h) > 0 else 0
#             if w < min_dim and h < min_dim:
#                 continue
#             if asp > 5 and (w < min_asp_dim or h < min_asp_dim):
#                 continue
#             result.append({
#                 "bbox": (x, y, w, h), "area": w * h,
#                 "depth": sym.get("depth", 0),
#                 "fill_ratio": sym.get("fill_ratio", 0),
#                 "type": sym.get("type", "?"),
#                 "asp": round(asp, 1),
#             })
#         else:
#             # Merge cluster: take the largest symbol by area (most likely the real detection)
#             best = max(members, key=lambda i: symbols[i]["bbox"][2] * symbols[i]["bbox"][3])
#             sym = symbols[best]
#             x, y, w, h = sym["bbox"]
#             asp = max(w, h) / min(w, h) if min(w, h) > 0 else 0
#             if w < min_dim and h < min_dim:
#                 continue
#             if asp > 5 and (w < min_asp_dim or h < min_asp_dim):
#                 continue
#             result.append({
#                 "bbox": (x, y, w, h), "area": w * h,
#                 "depth": sym.get("depth", 0),
#                 "fill_ratio": sym.get("fill_ratio", 0),
#                 "type": sym.get("type", "?"),
#                 "asp": round(asp, 1),
#             })
#
#     return result
#
#
# def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
#     saved = []
#     ih, iw = img_bgr.shape[:2]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = sym["bbox"]
#         dx, dy = max(1, int(w*pad)), max(1, int(h*pad))
#         x1, y1 = max(0, x-dx), max(0, y-dy)
#         x2, y2 = min(iw, w+x+dx), min(ih, h+y+dy)
#         crop = img_bgr[y1:y2, x1:x2]
#         name = "%s_symbol_%04d.png" % (page_name, idx)
#         cv2.imwrite(os.path.join(output_dir, name), crop)
#         saved.append({"file": name, "bbox": [int(x1),int(y1),int(x2-x1),int(y2-y1)]})
#     return saved
#
#
# def draw_debug(img_bgr, symbols, page_name, output_dir):
#     if img_bgr is None:
#         return ""
#     scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
#     vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
#     colors = [(0,255,0),(255,0,0),(0,0,255),(0,255,255),(255,0,255)]
#     for idx, sym in enumerate(symbols):
#         x, y, w, h = [int(v*scale) for v in sym["bbox"]]
#         c = colors[idx % len(colors)]
#         cv2.rectangle(vis, (x,y), (x+w, y+h), c, 2)
#         cv2.putText(vis, str(idx), (x, max(y-5, 10)),
#                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
#     cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)
#
#
# def process_pdf(pdf_path, output_dir, dpi):
#     pdf_name = Path(pdf_path).stem
#     print("Processing: " + pdf_name)
#     tmp_dir = os.path.join(output_dir, "_tmp_" + pdf_name)
#     pdf_out = os.path.join(output_dir, pdf_name)
#     os.makedirs(tmp_dir, exist_ok=True)
#     os.makedirs(pdf_out, exist_ok=True)
#
#     images = pdf_to_images(pdf_path, dpi, tmp_dir)
#     if not images:
#         shutil.rmtree(tmp_dir, ignore_errors=True)
#         return {"pdf": pdf_name, "pages": 0, "symbols_found": 0, "symbols_detail": []}
#
#     # Compute scale factor from DPI (not from image dimensions, which change with crop)
#     s = dpi / WORK_DPI
#
#     all_detail = []
#     for page_idx, img_path in enumerate(images):
#         page_name = "%s_page%03d" % (pdf_name, page_idx)
#         sys.stdout.write("  Page %d/%d ..." % (page_idx+1, len(images)))
#         syms = find_symbols(img_path, s=s)
#         raw_n = len(syms)
#         syms = merge_close(syms, s=s)
#         print(" raw=%d  merged=%d" % (raw_n, len(syms)))
#
#         img_bgr = cv2.imread(img_path)
#         if img_bgr is not None:
#             crops = extract_crops(img_bgr, syms, SYMBOL_PAD, pdf_out, page_name)
#             draw_debug(img_bgr, syms, page_name, pdf_out)
#         else:
#             crops = []
#
#         for ci, sym in zip(crops, syms):
#             detail = dict(ci)
#             detail["page"] = page_idx
#             detail["page_name"] = page_name
#             detail["features"] = {k:v for k,v in sym.items()}
#             all_detail.append(detail)
#
#     shutil.rmtree(tmp_dir, ignore_errors=True)
#     manifest = {"pdf": pdf_name, "source": pdf_path, "pages": len(images),
#                 "symbols_found": len(all_detail), "symbols": all_detail}
#     with open(os.path.join(pdf_out, "manifest.json"), "w") as f:
#         json.dump(manifest, f, indent=2)
#     print("  => %d symbols" % len(all_detail))
#     return manifest
#
#
# def main():
#     parser = argparse.ArgumentParser(description="Extract symbols from electrical drawings v6")
#     parser.add_argument("input_dir")
#     parser.add_argument("--output-dir", "-o", default="/home/linux/extracted_symbols_v6")
#     parser.add_argument("--dpi", type=int, default=WORK_DPI)
#     parser.add_argument("--single", "-s")
#     args = parser.parse_args()
#
#     if not shutil.which("pdftoppm"):
#         print("ERROR: pdftoppm not found"); sys.exit(1)
#
#     os.makedirs(args.output_dir, exist_ok=True)
#     pdf_files = [args.single] if args.single else sorted(str(p) for p in Path(args.input_dir).glob("*.pdf"))
#     if not pdf_files:
#         print("No PDFs found"); sys.exit(0)
#
#     print("Found %d PDF(s) -> %s" % (len(pdf_files), args.output_dir))
#     print("v6 params: leaf_min_depth=%d, area_max=%d, text_filter=%dpix+fill>%.1f, parent_max=%dpx" % (
#         LEAF_MIN_DEPTH, MAX_SYMBOL_AREA, PARENT_MIN_TEXT_SIZE, 0.8, PARENT_MAX_SIZE))
#     print("-"*60)
#     total, summary = 0, []
#     for p in pdf_files:
#         r = process_pdf(p, args.output_dir, args.dpi)
#         total += r["symbols_found"]
#         summary.append(r)
#
#     with open(os.path.join(args.output_dir, "summary.json"), "w") as f:
#         json.dump({"total_pdfs": len(pdf_files), "total_symbols": total,
#                    "pdfs": [{"pdf":r["pdf"],"pages":r["pages"],"symbols":r["symbols_found"]} for r in summary]},
#                   f, indent=2)
#     print("-"*60)
#     print("DONE: %d symbols from %d PDF(s)" % (total, len(pdf_files)))
#     for r in summary:
#         print("  %s: %d symbols, %d page(s)" % (r["pdf"], r["symbols_found"], r["pages"]))
#
#
# if __name__ == "__main__":
#     main()


import os
import sys
import shutil
import json
from pathlib import Path
from collections import Counter
import numpy as np

try:
    import cv2
except ImportError:
    print("ERROR: opencv-python-headless required.")
    sys.exit(1)

WORK_DPI = 200
SYMBOL_PAD = 0.12
MERGE_DISTANCE = 15
MAX_ASPECT = 6.0

# --- relaxed parameters (at reference 200 DPI) ---
LEAF_MIN_DEPTH = 2
PARENT_MIN_TEXT_SIZE = 25
PARENT_MAX_SIZE = 250
MAX_SYMBOL_AREA = 20000
MAX_SYMBOL_AREA_LEGEND = 80000


def scale_val(base_val, s):
    """Scale a pixel threshold by scale factor s, with a minimum floor."""
    return max(3, int(base_val * s))


def get_depth(hier, idx):
    d, p = 0, hier[idx][3]
    while p != -1:
        d += 1
        p = hier[p][3]
    return d


def classify_drawing(binary, s=1.0):
    """
    Analyze the drawing type by checking contour hierarchy depth distribution.
    Returns 'grid_wiring' or 'legend'.
    s: scale factor (dpi / WORK_DPI) for threshold adaptation.
    """
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return "legend"

    hier = hierarchy[0]
    area_min = scale_val(200, s)
    area_max = scale_val(20000, s)
    depth_hist = Counter()
    for i in range(len(contours)):
        area = cv2.contourArea(contours[i])
        if area_min < area < area_max:
            d = get_depth(hier, i)
            depth_hist[d] += 1

    deep_count = sum(v for d, v in depth_hist.items() if d >= 3)
    shallow_count = sum(v for d, v in depth_hist.items() if d < 3)

    if deep_count > shallow_count * 1.5:
        return "grid_wiring"
    return "legend"


def is_text_char(w, h, fill_ratio):
    """
    Tightened text filter: only skip small + nearly solid contours.
    """
    return w < PARENT_MIN_TEXT_SIZE and h < PARENT_MIN_TEXT_SIZE and fill_ratio > 0.8


def contour_extent(contour):
    """Ratio of contour area to bounding box area. Compact shapes ~0.5-1.0, thin lines ~0.05-0.2."""
    area = cv2.contourArea(contour)
    if area == 0:
        return 0
    x, y, w, h = cv2.boundingRect(contour)
    bbox_area = w * h
    return area / bbox_area if bbox_area > 0 else 0


def find_symbols_unified(binary, s=1.0):
    """Unified symbol extraction that doesn't depend on hierarchy depth.

    Used when the contour hierarchy is shallow (max depth <= 2), which
    happens when images are cropped and room boundaries disappear.
    Relies purely on geometric properties: area, aspect, extent, fill.
    """
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}

    # Scale-dependent thresholds
    area_min = scale_val(200, s)
    area_max = scale_val(MAX_SYMBOL_AREA, s)
    short_min = scale_val(20, s)
    long_max = scale_val(400, s)
    text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)

    symbols = []

    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < area_min or area > area_max:
            continue

        x, y, w, h = cv2.boundingRect(contour)
        short, long = min(w, h), max(w, h)
        if short == 0: continue

        asp = long / short
        depth = get_depth(hier, i)

        # Skip very elongated shapes (wires)
        if asp > MAX_ASPECT: continue
        if short < scale_val(25, s) and asp > 3: continue
        if asp > 3.5 and short < scale_val(100, s): continue

        # Extent filter -- reject thin wire fragments
        ext = contour_extent(contour)
        if ext < 0.25: continue

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                if child_idx in is_parent: has_parent_child = True
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            # Skip near-solid blocks (walls, filled regions)
            if fill_ratio > 0.9: continue

            # Skip text
            if w < text_size and h < text_size and fill_ratio > 0.8: continue

            # Relaxed aspect for parents with children
            real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
            if asp > real_asp_limit: continue

            # Size check -- more permissive than depth-based strategies
            if short >= short_min and long <= long_max:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                })
        else:
            # Leaf contour -- solid shape
            if short < short_min or long > long_max_leaf: continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "symbol_solid",
            })

    return symbols


def find_symbols_grid_wiring(binary, s=1.0):
    """Extract symbols from grid-wiring style drawings.

    s: scale factor relative to reference 200 DPI image.
        All pixel thresholds are scaled by s.
    """
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    # Scale-dependent thresholds
    area_min = scale_val(200, s)
    area_max = scale_val(MAX_SYMBOL_AREA, s)
    short_min = scale_val(20, s)
    long_max = scale_val(200, s)
    long_max_leaf = scale_val(400, s)
    text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)

    # Adaptive leaf depth threshold.
    shallow_leaf_count = sum(1 for i in range(n)
                             if hier[i][2] == -1
                             and area_min < cv2.contourArea(contours[i]) < area_max
                             and 2 <= depth_map[i] < 4)
    leaf_depth_thresh = 4 if shallow_leaf_count > scale_val(500, s) else LEAF_MIN_DEPTH
    if leaf_depth_thresh != LEAF_MIN_DEPTH:
        print("    [noisy drawing detected: %d shallow leaves, using depth >= %d]" % (
            shallow_leaf_count, leaf_depth_thresh))

    symbols = []

    for i in range(n):
        area = cv2.contourArea(contours[i])
        if area < area_min or area > area_max:
            continue

        x, y, w, h = cv2.boundingRect(contours[i])
        short, long = min(w, h), max(w, h)
        if short == 0: continue

        asp = long / short
        depth = depth_map[i]

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            max_child_area = 0
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                max_child_area = max(max_child_area, ca)
                if child_idx in is_parent: has_parent_child = True
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            # Skip room boundaries (large, has parent children, shallow)
            if has_parent_child and depth <= 2 and area > scale_val(3000, s):
                continue

            # Skip near-solid blocks (walls, filled rooms)
            if fill_ratio > 0.9:
                continue

            # Tightened text filter -- must be small AND nearly solid
            if w < text_size and h < text_size and fill_ratio > 0.8:
                continue

            # Relaxed aspect filter for parents -- allow asp up to 8 if has children
            real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
            if asp > real_asp_limit:
                continue

            # Skip wire segments (depth 2, no parent children, thin)
            if depth <= 2 and not has_parent_child and asp > 3:
                continue

            # UNIFIED SIZE CHECK
            if depth >= 2 and short >= short_min and long <= long_max:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2),
                    "type": "fixture",
                })

        else:
            # Leaf contour (solid shape, no children)
            if depth < leaf_depth_thresh: continue
            if short < short_min or long > long_max_leaf: continue
            # Reject wire segments
            if short < scale_val(25, s) and asp > 3: continue
            if asp > 3.5 and short < scale_val(100, s): continue
            # Extent filter
            ext = contour_extent(contours[i])
            if ext < 0.25: continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "fixture_solid",
            })

    return symbols


def find_symbols_legend(binary, s=1.0):
    """Extract symbols from legend/simple drawings.

    s: scale factor relative to reference 200 DPI image.
    """
    # Scale-dependent thresholds
    area_min = scale_val(200, s)
    area_max = scale_val(MAX_SYMBOL_AREA_LEGEND, s)
    short_min = scale_val(20, s)
    long_max = scale_val(200, s)
    long_max_leaf = scale_val(400, s)
    text_size = scale_val(PARENT_MIN_TEXT_SIZE, s)

    # Adaptive morphological opening for noisy legend drawings.
    precheck, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    noisy_count = sum(1 for c in precheck if area_min < cv2.contourArea(c) < area_max)
    if noisy_count > scale_val(1000, s):
        kernel_size = max(3, int(3 * s))
        if kernel_size % 2 == 0: kernel_size += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
        print("    [noisy legend: %d tree contours, applied opening]" % noisy_count)

    contours, hierarchy = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    hier = hierarchy[0]
    n = len(contours)
    is_parent = {i for i in range(n) if hier[i][2] != -1}
    depth_map = {i: get_depth(hier, i) for i in range(n)}

    symbols = []

    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < area_min or area > area_max:
            continue

        x, y, w, h = cv2.boundingRect(contour)
        short, long = min(w, h), max(w, h)
        if short == 0: continue
        asp = long / short
        depth = depth_map[i]
        if asp > MAX_ASPECT: continue

        if i in is_parent:
            child_idx = hier[i][2]
            total_child_area = 0
            has_parent_child = False
            while child_idx != -1:
                ca = cv2.contourArea(contours[child_idx])
                total_child_area += ca
                if child_idx in is_parent: has_parent_child = True
                child_idx = hier[child_idx][0]

            fill_ratio = 1.0 - (total_child_area / area) if area > 0 else 0

            # Skip room boundaries
            if has_parent_child and area > scale_val(5000, s): continue

            # Skip near-solid blocks
            if fill_ratio > 0.9: continue

            # Tightened text filter
            if w < text_size and h < text_size and fill_ratio > 0.8: continue

            # Relaxed aspect for parents with children
            real_asp_limit = 8.0 if has_parent_child else MAX_ASPECT
            if asp > real_asp_limit: continue

            # UNIFIED SIZE CHECK -- single range, no gap
            if short >= short_min and long <= long_max:
                symbols.append({
                    "bbox": (x, y, w, h), "depth": depth,
                    "fill_ratio": round(fill_ratio, 2), "type": "symbol",
                })
        else:
            # Leaf: solid fixture shape
            # Extent filter
            ext = contour_extent(contour)
            if ext < 0.25: continue
            # Reject wire segments
            if short < scale_val(25, s) and asp > 3: continue
            if asp > 3.5 and short < scale_val(100, s): continue
            if short < scale_val(12, s) or long > long_max_leaf: continue
            if asp > MAX_ASPECT: continue

            symbols.append({
                "bbox": (x, y, w, h), "depth": depth,
                "fill_ratio": 1.0, "type": "symbol_solid",
            })

    return symbols


def find_symbols(image_path, s=1.0):
    """Auto-detect drawing type and extract symbols.

    s: scale factor (dpi / WORK_DPI). 1.0 = full 200 DPI.
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return []

    if s < 0.9:
        print("    [scale factor: %.3f (dpi=%d) -- thresholds adjusted]" % (s, int(s * WORK_DPI)))

    _, binary = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dtype = classify_drawing(binary, s)
    print("    [drawing type: %s]" % dtype)

    # Check hierarchy depth to detect if classification is reliable.
    contours_check, hier_check = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    max_depth = 0
    if contours_check and hier_check is not None:
        hier = hier_check[0]
        for i in range(len(contours_check)):
            d = get_depth(hier, i)
            if d > max_depth:
                max_depth = d

    # If hierarchy is shallow (max_depth <= 3), classification is unreliable.
    shallow = max_depth <= 3
    if shallow:
        print("    [shallow hierarchy (max_depth=%d), trying both strategies]" % max_depth)
        syms_gw = find_symbols_grid_wiring(binary, s)
        syms_leg = find_symbols_legend(binary, s)
        if len(syms_leg) > len(syms_gw):
            print("    [using legend: %d > grid_wiring: %d]" % (len(syms_leg), len(syms_gw)))
            syms = syms_leg
        else:
            print("    [using grid_wiring: %d > legend: %d]" % (len(syms_gw), len(syms_leg)))
            syms = syms_gw

        # If both are sparse, try unified
        if len(syms) < 10:
            syms_unified = find_symbols_unified(binary, s)
            if len(syms_unified) > len(syms):
                print("    [using unified: %d > %d]" % (len(syms_unified), len(syms)))
                return syms_unified
        return syms
    else:
        # Deep hierarchy -- classification is reliable, use the chosen strategy
        if dtype == "grid_wiring":
            return find_symbols_grid_wiring(binary, s)
        else:
            return find_symbols_legend(binary, s)


def merge_close(symbols, distance=MERGE_DISTANCE, s=1.0):
    """Merge nearby duplicate detections using single-pass union-find.

    Only merges original symbols whose bounding boxes are within `distance`
    of each other.
    """
    if not symbols:
        return []
    scaled_dist = max(3, int(distance * s))
    n = len(symbols)

    # Compute centers
    centers = []
    for sym in symbols:
        x, y, w, h = sym["bbox"]
        centers.append((x + w / 2, y + h / 2))

    # Union-find
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    # Sort by x-coordinate for sweep-line approach
    indices = sorted(range(n), key=lambda i: centers[i][0])
    for ii in range(n):
        i = indices[ii]
        cx1, cy1 = centers[i]
        for jj in range(ii + 1, n):
            j = indices[jj]
            cx2, cy2 = centers[j]
            if cx2 - cx1 > scaled_dist:
                break  # All further j are even farther in x
            if abs(cy2 - cy1) <= scaled_dist:
                union(i, j)

    # Group by cluster
    from collections import defaultdict
    clusters = defaultdict(list)
    for i in range(n):
        clusters[find(i)].append(i)

    result = []
    min_dim = max(3, int(18 * s))
    min_asp_dim = max(3, int(40 * s))
    for root, members in clusters.items():
        if len(members) == 1:
            sym = symbols[members[0]]
            x, y, w, h = sym["bbox"]
            asp = max(w, h) / min(w, h) if min(w, h) > 0 else 0
            if w < min_dim and h < min_dim:
                continue
            if asp > 5 and (w < min_asp_dim or h < min_asp_dim):
                continue
            result.append({
                "bbox": (x, y, w, h), "area": w * h,
                "depth": sym.get("depth", 0),
                "fill_ratio": sym.get("fill_ratio", 0),
                "type": sym.get("type", "?"),
                "asp": round(asp, 1),
            })
        else:
            # Merge cluster: take the largest symbol by area (most likely the real detection)
            best = max(members, key=lambda i: symbols[i]["bbox"][2] * symbols[i]["bbox"][3])
            sym = symbols[best]
            x, y, w, h = sym["bbox"]
            asp = max(w, h) / min(w, h) if min(w, h) > 0 else 0
            if w < min_dim and h < min_dim:
                continue
            if asp > 5 and (w < min_asp_dim or h < min_asp_dim):
                continue
            result.append({
                "bbox": (x, y, w, h), "area": w * h,
                "depth": sym.get("depth", 0),
                "fill_ratio": sym.get("fill_ratio", 0),
                "type": sym.get("type", "?"),
                "asp": round(asp, 1),
            })

    return result


def extract_crops(img_bgr, symbols, pad, output_dir, page_name):
    saved = []
    ih, iw = img_bgr.shape[:2]
    for idx, sym in enumerate(symbols):
        x, y, w, h = sym["bbox"]
        dx, dy = max(1, int(w * pad)), max(1, int(h * pad))
        x1, y1 = max(0, x - dx), max(0, y - dy)
        x2, y2 = min(iw, w + x + dx), min(ih, h + y + dy)
        crop = img_bgr[y1:y2, x1:x2]
        name = "%s_symbol_%04d.png" % (page_name, idx)
        cv2.imwrite(os.path.join(output_dir, name), crop)
        saved.append({"file": name, "bbox": [int(x1), int(y1), int(x2 - x1), int(y2 - y1)]})
    return saved


def draw_debug(img_bgr, symbols, page_name, output_dir):
    if img_bgr is None:
        return ""
    scale = 8000.0 / img_bgr.shape[1] if img_bgr.shape[1] > 8000 else 1.0
    vis = cv2.resize(img_bgr, None, fx=scale, fy=scale) if scale < 1 else img_bgr.copy()
    colors = [(0, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 255), (255, 0, 255)]
    for idx, sym in enumerate(symbols):
        x, y, w, h = [int(v * scale) for v in sym["bbox"]]
        c = colors[idx % len(colors)]
        cv2.rectangle(vis, (x, y), (x + w, y + h), c, 2)
        cv2.putText(vis, str(idx), (x, max(y - 5, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, c, 1)
    cv2.imwrite(os.path.join(output_dir, page_name + "_debug.png"), vis)


def process_single_image(image_path, output_dir, dpi=WORK_DPI):
    """Processes a single input image through the symbol detection and cropping pipeline.

    Args:
        image_path (str): Path to the source drawing image (PNG, JPG, etc.).
        output_dir (str): Folder where crops, debug visual, and manifest will be saved.
        dpi (int): Processing resolution to compute the layout threshold scale factor.

    Returns:
        dict: Manifest metadata listing the found symbols and bounding boxes.
    """
    img_path = Path(image_path)
    if not img_path.exists():
        print(f"ERROR: Image not found at {image_path}")
        return None

    image_name = img_path.stem
    print(f"Processing image: {image_name}")

    # Set up output directories
    image_out = os.path.join(output_dir, image_name)
    os.makedirs(image_out, exist_ok=True)

    # Compute scale factor relative to reference WORK_DPI
    s = dpi / WORK_DPI

    # Detect raw symbols
    syms = find_symbols(str(img_path), s=s)
    raw_n = len(syms)

    # Merge duplicates / near-identical hits
    syms = merge_close(syms, s=s)
    print(f"  raw={raw_n}  merged={len(syms)}")

    # Read image content for crop extraction and debug output
    img_bgr = cv2.imread(str(img_path))
    if img_bgr is not None:
        crops = extract_crops(img_bgr, syms, SYMBOL_PAD, image_out, image_name)
        draw_debug(img_bgr, syms, image_name, image_out)
    else:
        print(f"ERROR: Failed to open image structure at {img_path}")
        return None

    # Map cropped file metadata to corresponding symbol features
    all_detail = []
    for ci, sym in zip(crops, syms):
        detail = dict(ci)
        detail["features"] = {k: v for k, v in sym.items()}
        all_detail.append(detail)

    # Create and write manifest
    manifest = {
        "image": image_name,
        "source": str(img_path),
        "symbols_found": len(all_detail),
        "symbols": all_detail
    }

    with open(os.path.join(image_out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"  => {len(all_detail)} symbols extracted to {image_out}")
    return manifest


if __name__ == "__main__":
    # Example usage:
    input_image = "page_11.png"
    output_folder = "./extracted_symbols"
    process_single_image(input_image, output_folder, dpi=300)
    pass











###########################################################################
# Filtering Duplicate
###########################################################################


def _shift(mask, dy, dx):
    h, w = mask.shape
    out = np.zeros_like(mask)
    ys1, ys2 = max(0, dy), min(h, h + dy)
    xs1, xs2 = max(0, dx), min(w, w + dx)
    yd1, yd2 = max(0, -dy), min(h, h - dy)
    xd1, xd2 = max(0, -dx), min(w, w - dx)
    out[ys1:ys2, xs1:xs2] = mask[yd1:yd2, xd1:xd2]
    return out

def _canonical_mask(img_gray, size=64):
    """Despeckle, crop to ink, binarize, resize to a canonical square mask.
    Returns (mask uint8 0/255, ink_area_px_original, aspect, fill_ratio) or None."""
    _, binary_full = cv2.threshold(img_gray, 0, 255,
                                   cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if not np.any(binary_full):
        return None

    # Despeckle: drop tiny stray components (scan noise / dust) so they
    # don't distort the bounding box and misalign the canonical mask.
    num, labels, stats, _ = cv2.connectedComponentsWithStats(binary_full)
    if num > 2:
        largest = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num))
        min_keep = max(4, int(0.01 * largest))
        clean = np.zeros_like(binary_full)
        for i in range(1, num):
            if stats[i, cv2.CC_STAT_AREA] >= min_keep:
                clean[labels == i] = 255
        binary_full = clean

    coords = cv2.findNonZero(binary_full)
    if coords is None:
        return None
    x, y, w, h = cv2.boundingRect(coords)
    if w < 3 or h < 3:
        return None
    binary = binary_full[y:y + h, x:x + w]

    ink_area = int(np.count_nonzero(binary))
    if ink_area == 0:
        return None

    mask = cv2.resize(binary, (size, size), interpolation=cv2.INTER_AREA)
    _, mask = cv2.threshold(mask, 60, 255, cv2.THRESH_BINARY)
    # 1px dilation tolerates stroke-width / anti-aliasing differences
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)

    aspect = w / float(h)
    fill = ink_area / float(w * h)
    return mask, ink_area, aspect, fill

def _shape_similarity(mask_a, mask_b, max_shift=3):
    """Shift-tolerant shape comparison of two equal-size binary masks.

    Returns (best_iou, best_coverage) where coverage is the MUTUAL ink
    coverage: min(fraction of A's ink inside dilated B,
                  fraction of B's ink inside dilated A).
    Coverage is stroke-width tolerant; IoU is overlap-strict. Using both
    means thicker/thinner renderings of the same symbol still match, while
    genuinely different shapes do not."""
    a = (mask_a > 0)
    kernel = np.ones((5, 5), np.uint8)
    a_dil = cv2.dilate(mask_a, kernel) > 0
    a_ink = np.count_nonzero(a)
    best_iou, best_cov = 0.0, 0.0
    for dy in range(-max_shift, max_shift + 1):
        for dx in range(-max_shift, max_shift + 1):
            b = _shift(mask_b, dy, dx) > 0
            inter = np.count_nonzero(a & b)
            union = np.count_nonzero(a | b)
            iou = inter / union if union else 0.0

            b_dil = cv2.dilate(b.astype(np.uint8) * 255, kernel) > 0
            b_ink = np.count_nonzero(b)
            cov_ab = np.count_nonzero(a & b_dil) / a_ink if a_ink else 0.0
            cov_ba = np.count_nonzero(b & a_dil) / b_ink if b_ink else 0.0
            cov = min(cov_ab, cov_ba)

            # track the jointly best alignment
            if iou + cov > best_iou + best_cov:
                best_iou, best_cov = iou, cov
                if best_iou > 0.95 and best_cov > 0.98:
                    return best_iou, best_cov
    return best_iou, best_cov

def remove_duplicate_symbols(template_paths,
                             iou_thresh=0.62,
                             coverage_thresh=0.90,
                             aspect_tol=0.30,
                             fill_tol=0.55,
                             delete_files=False,
                             size=64):
    """Remove visually duplicate symbols from extracted crops.

    Scale-, padding- and stroke-width-tolerant: each crop is reduced to a
    canonical ink mask, and two symbols are duplicates when their masks
    agree (shift-tolerant IoU >= iou_thresh) AND their aspect/fill ratios
    are compatible. The highest-resolution copy of each group is kept.

    Args:
        template_paths: list of image file paths.
        iou_thresh:     min mask IoU (overlap strictness).\n        coverage_thresh: min mutual ink coverage (stroke-width tolerant).
        aspect_tol:     max |log(aspect_a / aspect_b)| allowed.
        fill_tol:       max relative difference in ink fill ratio.
        delete_files:   if True, duplicate files are deleted from disk.
        size:           canonical mask size.

    Returns:
        (unique_paths, duplicate_map) where duplicate_map[kept] = [removed...]
    """
    entries = []  # (path, mask, ink_area, aspect, fill, hash16)
    for path in template_paths:
        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        feat = _canonical_mask(img, size=size)
        if feat is None:
            continue
        mask, ink_area, aspect, fill = feat
        # cheap 16x16 pre-gate hash
        small = cv2.resize(mask, (16, 16), interpolation=cv2.INTER_AREA)
        h16 = (small > 127).astype(np.uint8).flatten()
        entries.append((path, mask, ink_area, aspect, fill, h16))

    # Highest-resolution (most ink pixels) first, so the kept
    # representative of each group is the best-quality crop.
    entries.sort(key=lambda e: e[2], reverse=True)

    kept = []          # indices into entries
    duplicate_map = {}

    for i, (path, mask, ink, asp, fill, h16) in enumerate(entries):
        match_idx = None
        for k in kept:
            kpath, kmask, kink, kasp, kfill, kh16 = entries[k]

            # ---- cheap gates ----
            if abs(np.log(max(asp, 1e-6) / max(kasp, 1e-6))) > aspect_tol:
                continue
            denom = max(fill, kfill, 1e-6)
            if abs(fill - kfill) / denom > fill_tol:
                continue
            if np.count_nonzero(h16 != kh16) > 110:  # >~43% of 256 bits differ
                continue

            # ---- expensive confirmation ----
            iou, cov = _shape_similarity(mask, kmask)
            if iou >= iou_thresh and cov >= coverage_thresh:
                match_idx = k
                break

        if match_idx is None:
            kept.append(i)
        else:
            kpath = entries[match_idx][0]
            duplicate_map.setdefault(kpath, []).append(path)
            if delete_files:
                try:
                    os.remove(path)
                except OSError:
                    pass

    unique_paths = [entries[k][0] for k in kept]
    removed = sum(len(v) for v in duplicate_map.values())
    print(f"    [Dedup: {len(template_paths)} crops → {len(unique_paths)} unique "
          f"({removed} duplicates removed)]")
    return unique_paths, duplicate_map

###########################################################################
# Filtering Duplicate Ends
###########################################################################






###########################################################################
# Filtering Blank symbols #
###########################################################################


def filter_by_black_pixel_ratio(template_paths, min_black_percent=0.5):
    valid_templates = []
    for path in template_paths:
        try:
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            img = crop_to_ink(img)
            if img.size == 0:
                continue

            total_pixels = img.size
            black_pixels = np.sum(img < 240)
            black_percent = (black_pixels / total_pixels) * 100

            if black_percent >= min_black_percent:
                valid_templates.append(path)
            else:
                print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
        except Exception as e:
            print(f"Error processing {path}: {e}")

    return valid_templates

###########################################################################
# Filtering Blank symbols ends #
###########################################################################







###############################################################################
# Matching Functions #
###############################################################################

def crop_to_ink(tpl_img):
    _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
    coords = cv2.findNonZero(thresh)
    if coords is None:
        return tpl_img
    x, y, w, h = cv2.boundingRect(coords)
    margin = 2
    min_x, min_y = max(0, x - margin), max(0, y - margin)
    max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
    return tpl_img[min_y:max_y, min_x:max_x]

def non_max_suppression(boxes, overlapThresh=0.3):
    if len(boxes) == 0:
        return []
    if boxes.dtype.kind == "i":
        boxes = boxes.astype("float")

    pick = []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    score = boxes[:, 4]
    area = (x2 - x1 + 1) * (y2 - y1 + 1)
    idxs = np.argsort(score)

    while len(idxs) > 0:
        last = len(idxs) - 1
        i = idxs[last]
        pick.append(i)

        xx1 = np.maximum(x1[i], x1[idxs[:last]])
        yy1 = np.maximum(y1[i], y1[idxs[:last]])
        xx2 = np.minimum(x2[i], x2[idxs[:last]])
        yy2 = np.minimum(y2[i], y2[idxs[:last]])

        w = np.maximum(0, xx2 - xx1 + 1)
        h = np.maximum(0, yy2 - yy1 + 1)

        overlap = (w * h) / area[idxs[:last]]
        idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))

    return boxes[pick].astype("int")

def validate_match(main_img, x, y, tw, th, tpl_img=None, min_edge_density=0.02):
    """Verify the matched region actually contains ink structure.
    v8: also compares ink density against the template — a region with far
    less or far more ink than the template is a false positive even if the
    normalized correlation is high."""
    if y + th > main_img.shape[0] or x + tw > main_img.shape[1]:
        return False
    roi = main_img[y:y + th, x:x + tw]
    edges = cv2.Canny(roi, 50, 150)
    edge_density = np.sum(edges > 0) / (tw * th)
    if edge_density < min_edge_density:
        return False

    if tpl_img is not None and tpl_img.size > 0:
        tpl_ink = np.mean(tpl_img < 200)
        roi_ink = np.mean(roi < 200)
        if tpl_ink > 0.005:
            ratio = roi_ink / tpl_ink
            if ratio < 0.25 or ratio > 3.0:
                return False

    return True

def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png",
                              strict_thresh=0.62, main_scale=1.0):

    start_time = time.time()

    main_img = cv2.imread(main_img_path, 0)
    if main_img is None:
        print("Error loading main image.")
        return {}

    h_orig, w_orig = main_img.shape[:2]
    longest = max(h_orig, w_orig)

    if longest > 2000:
        SCALE = 2000.0 / longest
    else:
        SCALE = 1.0

    if SCALE < 1.0:
        main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE,
                                interpolation=cv2.INTER_AREA)
    else:
        main_small = main_img

    tags_n_boxes = {}
    group_id = 1

    OUTPUT_DIR_RUN = "./output/extracted_symbols/"
    os.makedirs(OUTPUT_DIR_RUN, exist_ok=True)

    for template_path in template_paths:
        tpl_name = os.path.splitext(os.path.basename(template_path))[0]
        tpl_img = cv2.imread(template_path, 0)
        if tpl_img is None:
            continue

        tpl_img = crop_to_ink(tpl_img)
        th, tw = tpl_img.shape

        if th < 5 or tw < 5:
            continue

        if SCALE < 1.0:
            tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE,
                                   interpolation=cv2.INTER_AREA)
        else:
            tpl_small = tpl_img

        if tpl_small.shape[0] >= main_small.shape[0] or tpl_small.shape[1] >= main_small.shape[1]:
            continue

        broad_thresh = max(0.40, 0.55 - 0.15 * max(0, 1.0 - longest / 2000))
        res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
        mask = (res_small >= broad_thresh).astype(np.uint8)
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)

        candidates = []
        for i in range(1, num_labels):
            x, y, w, h, _ = stats[i]
            blob = res_small[y:y + h, x:x + w]
            _, _, _, max_loc = cv2.minMaxLoc(blob)
            best_x = int((x + max_loc[0]) / SCALE) if SCALE < 1 else (x + max_loc[0])
            best_y = int((y + max_loc[1]) / SCALE) if SCALE < 1 else (y + max_loc[1])
            candidates.append((best_x, best_y))

        verified_boxes = []

        for (x, y) in candidates:
            margin = 8
            y1 = max(0, y - margin)
            y2 = min(main_img.shape[0], y + th + margin)
            x1 = max(0, x - margin)
            x2 = min(main_img.shape[1], x + tw + margin)

            roi = main_img[y1:y2, x1:x2]
            if roi.shape[0] < th or roi.shape[1] < tw:
                continue

            res_strict = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res_strict)

            if max_val > strict_thresh:
                final_x = x1 + max_loc[0]
                final_y = y1 + max_loc[1]

                # v8: structural + ink-density validation against the template
                if not validate_match(main_img, final_x, final_y, tw, th, tpl_img=tpl_img):
                    continue

                rx = int(final_x / main_scale)
                ry = int(final_y / main_scale)
                rw = int(tw / main_scale)
                rh = int(th / main_scale)
                verified_boxes.append([rx, ry, rx + rw, ry + rh, max_val])

        if len(verified_boxes) > 0:
            verified_boxes = np.array(verified_boxes)
            final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
        else:
            final_boxes = []

        gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]

        if gui_boxes:
            tags_n_boxes[group_id] = gui_boxes
            print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
            group_id += 1

    print(f"Time: {round(time.time() - start_time, 2)} sec")
    return tags_n_boxes


###############################################################################
# Matching Functions End #
###############################################################################








######################################################################
# Post Filter after detection #
######################################################################

def filter_outlier_huge_boxes(tags_n_boxes, max_area_multiplier=10.0):
    """Uses IQR for robustness against legitimate large symbols."""
    filtered_dict = {}

    for group_id, boxes in tags_n_boxes.items():
        if not boxes:
            continue

        areas = [w * h for (x, y, w, h) in boxes]
        median_area = np.median(areas)

        q75 = np.percentile(areas, 75)
        q25 = np.percentile(areas, 25)
        iqr = q75 - q25

        max_allowed_area = (q75 + 3.0 * iqr) if iqr > 0 else (median_area * max_area_multiplier)
        if max_allowed_area < median_area * max_area_multiplier:
            max_allowed_area = median_area * max_area_multiplier

        valid_boxes = []
        for (x, y, w, h) in boxes:
            area = w * h
            if area <= max_allowed_area:
                valid_boxes.append((x, y, w, h))
            else:
                print(
                    f"🗑️ Removed huge outlier box in Group {group_id} (Area: {area}, Max Allowed: {max_allowed_area})")

        if valid_boxes:
            filtered_dict[group_id] = valid_boxes

    return filtered_dict


def filter_contained_symbols(symbols, containment_thresh=0.70):
    """Remove symbols whose bbox is mostly inside a larger symbol's bbox.

    When an enclosing symbol (rectangular box with circle + letter) is
    detected, inner elements should NOT appear as separate symbols.
    """
    if len(symbols) <= 1:
        return symbols

    symbols_with_area = [(s, s["bbox"][2] * s["bbox"][3]) for s in symbols]
    symbols_with_area.sort(key=lambda x: x[1], reverse=True)

    kept = []
    for sym, sym_area in symbols_with_area:
        sx, sy, sw, sh = sym["bbox"]
        contained = False
        for kept_sym in kept:
            kx, ky, kw, kh = kept_sym["bbox"]
            ix1 = max(sx, kx)
            iy1 = max(sy, ky)
            ix2 = min(sx + sw, kx + kw)
            iy2 = min(sy + sh, ky + kh)
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                if sym_area > 0 and inter / sym_area > containment_thresh:
                    contained = True
                    break
        if not contained:
            kept.append(sym)

    removed = len(symbols) - len(kept)
    if removed > 0:
        print(f"    [filter_contained: removed {removed} inner symbols, kept {len(kept)} outer symbols]")
    return kept


def filter_small_symbols(symbols, params=None, min_short_multiplier=1.0, min_area_multiplier=3):
    """Remove symbols that are too small to be meaningful standalone symbols.

    Filters out:
      - Symbols whose shorter bbox dimension is below threshold (dots, dashes)
      - Symbols whose area is below threshold (specks, tiny marks)
    """
    if not symbols:
        return symbols

    if params is not None:
        min_short = params.get('leaf_min_short', 10) * min_short_multiplier
        min_area = params.get('min_contour_area', 15) * min_area_multiplier
    else:
        min_short = 15
        min_area = 120
        text_h = 35

    result = []
    for sym in symbols:
        x, y, w, h = sym["bbox"]
        short = min(w, h)
        area = w * h
        if short < min_short:
            continue
        if area < min_area:
            continue

        fill = sym.get("fill_ratio", 1.0)
        text_h = 35
        if h < text_h * 0.85 and w < text_h * 4.0 and fill > 0.45:
            continue

        result.append(sym)

    removed = len(symbols) - len(result)
    if removed > 0:
        print(f"    [filter_small: removed {removed} tiny symbols, kept {len(result)}]")
    return result


######################################################################
# Post Filter after detection Ends #
######################################################################






######################################################################
# Post Duplicate Removal #
######################################################################

def remove_global_duplicates(tags_n_boxes, iou_thresh=0.40, containment_thresh=0.65):
    """v8 FIX: Smallest-first priority + containment rule.

    Old version sorted LARGEST first, so a box covering TWO symbols (from a
    bad double-template) would be accepted and then delete the two correct
    single-symbol boxes underneath it. Now:
      - Smaller boxes are accepted first (single-symbol detections win).
      - A box is a duplicate if IoU > iou_thresh OR if it mostly CONTAINS
        already-accepted boxes (intersection / smaller-area > containment_thresh)
        — which kills double-symbol boxes instead of the singles."""
    flat_boxes = []
    for group_id, boxes in tags_n_boxes.items():
        for (x, y, w, h) in boxes:
            flat_boxes.append((group_id, x, y, w, h, w * h))

    # Smallest first → single-symbol boxes take priority
    flat_boxes = sorted(flat_boxes, key=lambda b: b[5])

    accepted_boxes = []
    filtered_dict = {}

    for group_id, x, y, w, h, area in flat_boxes:
        is_duplicate = False
        contained_hits = 0

        for (ax, ay, aw, ah) in accepted_boxes:
            ix1 = max(x, ax)
            iy1 = max(y, ay)
            ix2 = min(x + w, ax + aw)
            iy2 = min(y + h, ay + ah)

            iw = max(0, ix2 - ix1)
            ih = max(0, iy2 - iy1)

            if iw > 0 and ih > 0:
                inter_area = iw * ih
                a_area = aw * ah
                union_area = area + a_area - inter_area

                if union_area > 0 and (inter_area / union_area) > iou_thresh:
                    is_duplicate = True
                    break

                # Containment: candidate swallows an accepted (smaller) box
                min_area = min(area, a_area)
                if min_area > 0 and (inter_area / min_area) > containment_thresh:
                    contained_hits += 1
                    if contained_hits >= 1 and area > a_area:
                        # Big box covering already-counted symbol(s) → reject
                        is_duplicate = True
                        break

        if not is_duplicate:
            accepted_boxes.append((x, y, w, h))
            if group_id not in filtered_dict:
                filtered_dict[group_id] = []
            filtered_dict[group_id].append((x, y, w, h))

    return filtered_dict

######################################################################
# Post Duplicate Removal Ends #
######################################################################