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
#     print("ERROR: opencv-python required.")
#     sys.exit(1)
# try:
#     from sklearn.preprocessing import StandardScaler
#     from sklearn.cluster import DBSCAN
#     from sklearn.decomposition import PCA
#     from sklearn.neighbors import NearestNeighbors
# except ImportError:
#     print("ERROR: scikit-learn required.")
#     sys.exit(1)
#
# PATCH_SIZE = 64
# PAD_FRAC = 0.15
# REF_HEIGHT = 18.0
#
#
# # =====================================================================
# # PART 1: Helper Functions for Scale, Binarization, and Extraction
# # =====================================================================
#
# def adaptive_binarize(gray):
#     """Adaptive thresholding with Otsu fallback. Handles uneven lighting/scans."""
#     binary_adaptive = cv2.adaptiveThreshold(
#         gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#         cv2.THRESH_BINARY_INV, 21, 10
#     )
#     white_ratio = cv2.countNonZero(binary_adaptive) / gray.size
#
#     if 0.05 < white_ratio < 0.90:
#         return binary_adaptive
#
#     _, binary_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     white_ratio_otsu = cv2.countNonZero(binary_otsu) / gray.size
#
#     if 0.05 < white_ratio_otsu < 0.90:
#         return binary_otsu
#
#     if abs(white_ratio - 0.3) < abs(white_ratio_otsu - 0.3):
#         return binary_adaptive
#     return binary_otsu
#
#
# def estimate_scale(binary):
#     """
#     Robust scale estimation for both full pages and crops.
#     Uses multiple heuristics and handles sparse/cropped images.
#     """
#     num, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
#     if num <= 1:
#         return 1.0
#
#     hs = stats[1:, 3]
#     ws = stats[1:, 2]
#     areas = stats[1:, 4]
#
#     if len(hs) < 3:
#         # Very few CCs — likely a cropped single symbol
#         # Use the largest CC as reference (assume ~50px at reference scale)
#         max_h = max(hs)
#         scale = max_h / 50.0
#         return max(0.3, min(scale, 5.0))
#
#     # Multiple scale estimates
#     h_p25 = np.percentile(hs[hs > 3], 25) if np.any(hs > 3) else np.median(hs)
#     h_med = np.median(hs)
#
#     scale_h = h_p25 / 18.0
#     scale_med = h_med / 40.0
#
#     # Check if this is a sparse crop (few CCs relative to image size)
#     img_area = binary.shape[0] * binary.shape[1]
#     cc_density = (num - 1) / (img_area / 10000)
#     if cc_density < 2 and img_area < 50000:
#         scale_crop = 0.5
#     else:
#         scale_crop = scale_h
#
#     scale = np.median([scale_h, scale_med, scale_crop])
#     return max(0.2, min(scale, 10.0))
#
#
# def remove_line_artifacts(binary, scale):
#     """
#     Conservative line removal.
#     Only removes very long thin structures that are clearly wires/pipes.
#     Uses aspect ratio + fill ratio to distinguish lines from symbols.
#     """
#     num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
#     remove_mask = np.zeros_like(binary)
#
#     for i in range(1, num_labels):
#         w = stats[i, cv2.CC_STAT_WIDTH]
#         h = stats[i, cv2.CC_STAT_HEIGHT]
#         area = stats[i, cv2.CC_STAT_AREA]
#
#         if area == 0:
#             continue
#
#         short, long = min(w, h), max(w, h)
#         fill = area / (w * h)
#         aspect = long / (short + 1)
#
#         if aspect > 15 and fill < 0.15 and long > 100 * scale:
#             remove_mask[labels == i] = 255
#
#     cleaned = binary.copy()
#     cleaned[remove_mask > 0] = 0
#     return cleaned
#
#
# def is_likely_text(roi_binary, scale):
#     """
#     Geometric text filter.
#     Identifies small, solid, near-square shapes with consistent stroke width
#     that are likely text characters rather than symbols.
#     """
#     h, w = roi_binary.shape[:2]
#     if h == 0 or w == 0:
#         return False
#
#     area = cv2.countNonZero(roi_binary)
#     if area == 0:
#         return False
#
#     short, long = min(w, h), max(w, h)
#     fill = area / (w * h)
#     aspect = long / (short + 1)
#
#     if short > 20 * scale:
#         return False
#     if fill < 0.80:
#         return False
#     if aspect > 2.5 or aspect < 0.4:
#         return False
#
#     dt = cv2.distanceTransform(roi_binary, cv2.DIST_L2, 5)
#     if dt.max() > 0:
#         mean_thickness = np.mean(dt[dt > 0])
#         std_thickness = np.std(dt[dt > 0])
#         if mean_thickness > 0:
#             cv_thickness = std_thickness / mean_thickness
#             if cv_thickness > 0.5:
#                 return False
#     return True
#
#
# def extract_robust_features(roi_binary):
#     """
#     Rotation-invariant features using Centroid-Distance Signature.
#     """
#     h, w = roi_binary.shape[:2]
#     if h == 0 or w == 0:
#         return None
#
#     kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
#     cleaned = cv2.morphologyEx(roi_binary, cv2.MORPH_CLOSE, kernel, iterations=1)
#     cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel, iterations=1)
#
#     scale = PATCH_SIZE / max(w, h)
#     rw, rh = max(1, int(w * scale)), max(1, int(h * scale))
#     resized = cv2.resize(cleaned, (rw, rh), interpolation=cv2.INTER_AREA)
#
#     canvas = np.zeros((PATCH_SIZE, PATCH_SIZE), dtype=np.uint8)
#     ox, oy = (PATCH_SIZE - rw) // 2, (PATCH_SIZE - rh) // 2
#     canvas[oy:oy + rh, ox:ox + rw] = resized
#
#     features = []
#     contours, _ = cv2.findContours(canvas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     if not contours:
#         return np.zeros(24, dtype=np.float64)
#
#     cnt = max(contours, key=cv2.contourArea)
#     if len(cnt) < 5:
#         return np.zeros(24, dtype=np.float64)
#
#     moments = cv2.moments(cnt)
#     if moments["m00"] <= 0:
#         return np.zeros(24, dtype=np.float64)
#
#     cx_c = moments["m10"] / moments["m00"]
#     cy_c = moments["m01"] / moments["m00"]
#
#     dists_to_centroid = np.sqrt((cnt[:, 0, 0] - cx_c) ** 2 + (cnt[:, 0, 1] - cy_c) ** 2)
#     dists_to_centroid = np.sort(dists_to_centroid)
#
#     if len(dists_to_centroid) >= 20:
#         indices = np.linspace(0, len(dists_to_centroid) - 1, 20, dtype=int)
#         sampled_dists = dists_to_centroid[indices]
#     else:
#         sampled_dists = np.zeros(20)
#         sampled_dists[:len(dists_to_centroid)] = dists_to_centroid
#
#     max_d = sampled_dists[-1] if sampled_dists[-1] > 0 else 1.0
#     normalized_sig = sampled_dists / max_d
#     features.extend(normalized_sig.tolist())
#
#     roi_area = cv2.countNonZero(canvas)
#     perim = cv2.arcLength(cnt, True)
#     x, y, w, h = cv2.boundingRect(cnt)
#     short, long = min(w, h), max(w, h)
#
#     circularity = 4 * np.pi * roi_area / (perim ** 2) if perim > 0 else 0
#     extent = roi_area / (w * h) if w * h > 0 else 0
#
#     hull = cv2.convexHull(cnt)
#     hull_area = cv2.contourArea(hull)
#     solidity = roi_area / hull_area if hull_area > 0 else 0
#     aspect = long / short if short > 0 else 1
#
#     features.extend([circularity, extent, solidity, aspect])
#     return np.array(features, dtype=np.float64)
#
#
# def merge_nearby_symbols(binary, candidates, scale):
#     """Merge nearby detections that are parts of the same multi-stroke symbol."""
#     if not candidates:
#         return []
#
#     sizes = [max(c["bbox"][2], c["bbox"][3]) for c in candidates]
#     median_size = np.median(sizes) if sizes else 50
#     merge_dist = max(3, int(median_size * 0.5))
#
#     n = len(candidates)
#     centers = []
#     for c in candidates:
#         x, y, w, h = c["bbox"]
#         centers.append((x + w / 2, y + h / 2))
#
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
#     indices = sorted(range(n), key=lambda i: centers[i][0])
#     for ii in range(n):
#         i = indices[ii]
#         cx1, cy1 = centers[i]
#         for jj in range(ii + 1, n):
#             j = indices[jj]
#             cx2, cy2 = centers[j]
#             if cx2 - cx1 > merge_dist:
#                 break
#             if abs(cy2 - cy1) <= merge_dist:
#                 union(i, j)
#
#     groups = {}
#     for i in range(n):
#         root = find(i)
#         if root not in groups:
#             groups[root] = []
#         groups[root].append(i)
#
#     merged = []
#     for root, members in groups.items():
#         xs = [candidates[i]["bbox"][0] for i in members]
#         ys = [candidates[i]["bbox"][1] for i in members]
#         xe = [candidates[i]["bbox"][0] + candidates[i]["bbox"][2] for i in members]
#         ye = [candidates[i]["bbox"][1] + candidates[i]["bbox"][3] for i in members]
#         x, y = min(xs), min(ys)
#         w, h = max(xe) - x, max(ye) - y
#         max_area = max(candidates[i]["area"] for i in members)
#         merged.append({"bbox": (x, y, w, h), "area": max_area, "n_merged": len(members)})
#
#     return merged
#
#
# def extract_symbols(image_path, mode="normal", eps=None, min_samples=2):
#     """Main extraction pipeline with parameters parsed programmatically."""
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return [], {}
#
#     img_h, img_w = img.shape
#     img_area = img_h * img_w
#
#     mode_params = {
#         "strict": {"short_lo": 25, "short_hi": 120, "extent_min": 0.35, "fill_lo": 0.25, "fill_hi": 0.85,
#                    "solidity_min": 0.50, "aspect_max": 4},
#         "normal": {"short_lo": 18, "short_hi": 150, "extent_min": 0.25, "fill_lo": 0.15, "fill_hi": 0.92,
#                    "solidity_min": 0.35, "aspect_max": 6},
#         "loose": {"short_lo": 12, "short_hi": 250, "extent_min": 0.15, "fill_lo": 0.08, "fill_hi": 0.97,
#                   "solidity_min": 0.25, "aspect_max": 8},
#     }
#     params = mode_params.get(mode, mode_params["normal"])
#
#     binary = adaptive_binarize(img)
#     scale = estimate_scale(binary)
#     binary_clean = remove_line_artifacts(binary, scale)
#
#     thick = max(2, int(3 * scale))
#     kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (thick, thick))
#     binary_closed = cv2.morphologyEx(binary_clean, cv2.MORPH_CLOSE, kernel)
#
#     contours, hierarchy = cv2.findContours(binary_closed, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours or hierarchy is None:
#         return [], {"scale": round(scale, 2)}
#
#     hier = hierarchy[0]
#     n = len(contours)
#
#     short_lo = max(params["short_lo"] * scale, 10)
#     short_hi = min(params["short_hi"] * scale, 400)
#     long_hi = min(300 * scale, 600)
#     area_max = max(img_area * 0.03, (150 * scale) ** 2)
#
#     parent_candidates = []
#     leaf_candidates = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area <= 0:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#
#         if short < short_lo or short > short_hi or long > long_hi or area > area_max:
#             continue
#
#         extent = area / (w * h) if w * h > 0 else 0
#         if extent < params["extent_min"]:
#             continue
#
#         asp = long / short if short > 0 else 999
#         if asp > params["aspect_max"]:
#             continue
#
#         hull = cv2.convexHull(contours[i])
#         hull_area = cv2.contourArea(hull)
#         solidity = area / hull_area if hull_area > 0 else 0
#         if solidity < params["solidity_min"]:
#             continue
#
#         entry = {"idx": i, "bbox": (x, y, w, h), "area": area, "is_parent": hier[i][2] != -1}
#
#         if hier[i][2] != -1:
#             child_idx = hier[i][2]
#             child_area = 0
#             has_grandchild = False
#             while child_idx != -1:
#                 child_area += cv2.contourArea(contours[child_idx])
#                 if hier[child_idx][2] != -1:
#                     has_grandchild = True
#                 child_idx = hier[child_idx][0]
#             fill = 1.0 - (child_area / area) if area > 0 else 0
#
#             if fill > params["fill_hi"]:
#                 continue
#             if fill < params["fill_lo"] and not has_grandchild:
#                 continue
#
#             entry["fill"] = fill
#             parent_candidates.append(entry)
#         else:
#             if extent > 0.3 and solidity > 0.5:
#                 entry["fill"] = 1.0
#                 leaf_candidates.append(entry)
#
#     all_candidates = parent_candidates + leaf_candidates
#
#     if not all_candidates:
#         return [], {"scale": round(scale, 2), "n_parents": len(parent_candidates),
#                     "n_leaves": len(leaf_candidates)}
#
#     merged = merge_nearby_symbols(binary_closed, all_candidates, scale)
#
#     merged.sort(key=lambda c: c["area"], reverse=True)
#     kept = []
#     for c in merged:
#         cx, cy, cw, ch = c["bbox"]
#         overlap = False
#         for k in kept:
#             kx, ky, kw, kh = k["bbox"]
#             ix1, iy1 = max(cx, kx), max(cy, ky)
#             ix2, iy2 = min(cx + cw, kx + kw), min(cy + ch, ky + kh)
#             if ix1 < ix2 and iy1 < iy2:
#                 inter = (ix2 - ix1) * (iy2 - iy1)
#                 union = cw * ch + kw * kh - inter
#                 if inter / union > 0.4:
#                     overlap = True
#                     break
#         if not overlap:
#             kept.append(c)
#
#     text_filtered = []
#     aggression = 1.0
#     if len(kept) > 500:
#         aggression = 1.5
#     elif len(kept) > 200:
#         aggression = 1.2
#
#     for cand in kept:
#         x, y, w, h = cand["bbox"]
#         roi = binary_closed[y:y + h, x:x + w]
#         if is_likely_text(roi, scale * aggression):
#             continue
#         text_filtered.append(cand)
#     kept = text_filtered
#
#     if not kept:
#         return [], {"scale": round(scale, 2), "n_after_text_filter": 0}
#
#     features_list = []
#     valid_cands = []
#     for cand in kept:
#         x, y, w, h = cand["bbox"]
#         roi = binary_closed[y:y + h, x:x + w]
#         feat = extract_robust_features(roi)
#         if feat is not None:
#             features_list.append(feat)
#             valid_cands.append(cand)
#
#     if not valid_cands:
#         return [], {"scale": round(scale, 2), "n_candidates": len(kept)}
#
#     eps_initial = None
#     cluster_counts = None
#
#     if len(valid_cands) < max(10, min_samples * 3):
#         symbols = []
#         for i, cand in enumerate(valid_cands):
#             symbols.append({
#                 "bbox": cand["bbox"],
#                 "cluster_id": i,
#                 "cluster_size": 1,
#             })
#         n_clusters = len(valid_cands)
#         n_noise = 0
#     else:
#         X_all = np.array(features_list)
#         feat_scaler_all = StandardScaler()
#         X_all_scaled = feat_scaler_all.fit_transform(X_all)
#
#         n_comp = min(8, X_all_scaled.shape[1], X_all_scaled.shape[0])
#         if n_comp >= 2:
#             pca_all = PCA(n_components=n_comp)
#             X_all_pca = pca_all.fit_transform(X_all_scaled)
#         else:
#             X_all_pca = X_all_scaled
#
#         if eps is not None:
#             eps_initial = eps
#         else:
#             nn_neighbors = min(5, len(X_all_pca))
#             nn = NearestNeighbors(n_neighbors=nn_neighbors)
#             nn.fit(X_all_pca)
#             distances, _ = nn.kneighbors(X_all_pca)
#             k_dist = np.sort(distances[:, -1])
#             if len(k_dist) > 10:
#                 diffs = np.diff(k_dist)
#                 threshold = np.median(diffs) * 2
#                 elbow_idx = np.argmax(diffs > threshold) if max(diffs) > threshold else len(k_dist) // 3
#                 eps_initial = max(0.8, min(k_dist[elbow_idx], 3.0))
#             else:
#                 eps_initial = 1.0
#
#         db_all = DBSCAN(eps=eps_initial, min_samples=min_samples)
#         cl_all = db_all.fit_predict(X_all_pca)
#         cluster_counts = Counter(cl_all)
#
#         symbols = []
#         for i, cand in enumerate(valid_cands):
#             cid = int(cl_all[i])
#             csize = int(cluster_counts[cid])
#             if csize >= min_samples:
#                 symbols.append({
#                     "bbox": cand["bbox"],
#                     "cluster_id": cid,
#                     "cluster_size": csize,
#                 })
#
#         n_clusters = len(set(cl_all) - {-1})
#         n_noise = sum(1 for i in range(len(valid_cands)) if cluster_counts[cl_all[i]] < min_samples)
#
#     debug = {
#         "scale": round(scale, 2),
#         "mode": mode,
#         "n_parents": len(parent_candidates),
#         "n_leaves": len(leaf_candidates),
#         "n_merged": len(merged),
#         "n_after_text_filter": len(kept),
#         "eps": round(eps_initial, 3) if eps_initial is not None else "sparse",
#         "n_clusters": n_clusters,
#         "n_noise": n_noise,
#         "cluster_sizes": {str(k): int(v) for k, v in cluster_counts.items() if
#                           v >= min_samples} if cluster_counts is not None else {},
#     }
#     return symbols, debug
#
#
# def save_crop(img, bbox, pad_frac, out_path):
#     h, w = img.shape[:2]
#     x, y, bw, bh = bbox
#     px, py = int(bw * pad_frac), int(bh * pad_frac)
#     x1, y1 = max(0, x - px), max(0, y - py)
#     x2, y2 = min(w, x + bw + px), min(h, y + bh + py)
#     cv2.imwrite(out_path, img[y1:y2, x1:x2])
#
#
# # =====================================================================
# # PART 2: Ink-Ratio Verification Logic
# # =====================================================================
#
# def crop_to_ink(tpl_img):
#     """Crops a template grayscale image to its bounding box of non-white pixels."""
#     _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
#     coords = cv2.findNonZero(thresh)
#     if coords is None:
#         return tpl_img
#     x, y, w, h = cv2.boundingRect(coords)
#     margin = 2
#     min_x, min_y = max(0, x - margin), max(0, y - margin)
#     max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
#     return tpl_img[min_y:max_y, min_x:max_x]
#
#
# def filter_by_black_pixel_ratio(template_paths, min_black_percent=15, delete_files=False):
#     """Filters out template crops that have insufficient dark pixel ratios (low ink)."""
#     valid_templates = []
#     for path in template_paths:
#         try:
#             img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#             if img is None:
#                 continue
#
#             img_cropped = crop_to_ink(img)
#             if img_cropped.size == 0:
#                 if delete_files:
#                     try:
#                         os.remove(path)
#                     except OSError:
#                         pass
#                 continue
#
#             total_pixels = img_cropped.size
#             black_pixels = np.sum(img_cropped < 240)
#             black_percent = (black_pixels / total_pixels) * 100
#
#             if black_percent >= min_black_percent:
#                 valid_templates.append(path)
#             else:
#                 print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
#                 if delete_files:
#                     try:
#                         os.remove(path)
#                     except OSError:
#                         pass
#         except Exception as e:
#             print(f"Error processing {path}: {e}")
#
#     return valid_templates
#
#
# # =====================================================================
# # PART 3: Duplicate Symbol Removal Helpers
# # =====================================================================
#
# def _shift(mask, dy, dx):
#     h, w = mask.shape
#     out = np.zeros_like(mask)
#     ys1, ys2 = max(0, dy), min(h, h + dy)
#     xs1, xs2 = max(0, dx), min(w, w + dx)
#     yd1, yd2 = max(0, -dy), min(h, h - dy)
#     xd1, xd2 = max(0, -dx), min(w, w - dx)
#     out[ys1:ys2, xs1:xs2] = mask[yd1:yd2, xd1:xd2]
#     return out
#
#
# def _canonical_mask(img_gray, size=64):
#     """Despeckle, crop to ink, binarize, resize to a canonical square mask."""
#     _, binary_full = cv2.threshold(img_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     if not np.any(binary_full):
#         return None
#
#     num, labels, stats, _ = cv2.connectedComponentsWithStats(binary_full)
#     if num > 2:
#         largest = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num))
#         min_keep = max(4, int(0.01 * largest))
#         clean = np.zeros_like(binary_full)
#         for i in range(1, num):
#             if stats[i, cv2.CC_STAT_AREA] >= min_keep:
#                 clean[labels == i] = 255
#         binary_full = clean
#
#     coords = cv2.findNonZero(binary_full)
#     if coords is None:
#         return None
#     x, y, w, h = cv2.boundingRect(coords)
#     if w < 3 or h < 3:
#         return None
#     binary = binary_full[y:y + h, x:x + w]
#
#     ink_area = int(np.count_nonzero(binary))
#     if ink_area == 0:
#         return None
#
#     mask = cv2.resize(binary, (size, size), interpolation=cv2.INTER_AREA)
#     _, mask = cv2.threshold(mask, 60, 255, cv2.THRESH_BINARY)
#     mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
#
#     aspect = w / float(h)
#     fill = ink_area / float(w * h)
#     return mask, ink_area, aspect, fill
#
#
# def _shape_similarity(mask_a, mask_b, max_shift=3):
#     """Shift-tolerant shape comparison of two equal-size binary masks."""
#     a = (mask_a > 0)
#     kernel = np.ones((5, 5), np.uint8)
#     a_dil = cv2.dilate(mask_a, kernel) > 0
#     a_ink = np.count_nonzero(a)
#     best_iou, best_cov = 0.0, 0.0
#     for dy in range(-max_shift, max_shift + 1):
#         for dx in range(-max_shift, max_shift + 1):
#             b = _shift(mask_b, dy, dx) > 0
#             inter = np.count_nonzero(a & b)
#             union = np.count_nonzero(a | b)
#             iou = inter / union if union else 0.0
#
#             b_dil = cv2.dilate(b.astype(np.uint8) * 255, kernel) > 0
#             b_ink = np.count_nonzero(b)
#             cov_ab = np.count_nonzero(a & b_dil) / a_ink if a_ink else 0.0
#             cov_ba = np.count_nonzero(b & a_dil) / b_ink if b_ink else 0.0
#             cov = min(cov_ab, cov_ba)
#
#             if iou + cov > best_iou + best_cov:
#                 best_iou, best_cov = iou, cov
#                 if best_iou > 0.95 and best_cov > 0.98:
#                     return best_iou, best_cov
#     return best_iou, best_cov
#
#
# def remove_duplicate_symbols(template_paths,
#                              iou_thresh=0.62,
#                              coverage_thresh=0.90,
#                              aspect_tol=0.30,
#                              fill_tol=0.55,
#                              delete_files=False,
#                              size=64):
#     """Remove visually duplicate symbols from extracted crops."""
#     entries = []
#     for path in template_paths:
#         img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#         if img is None:
#             continue
#         feat = _canonical_mask(img, size=size)
#         if feat is None:
#             continue
#         mask, ink_area, aspect, fill = feat
#         small = cv2.resize(mask, (16, 16), interpolation=cv2.INTER_AREA)
#         h16 = (small > 127).astype(np.uint8).flatten()
#         entries.append((path, mask, ink_area, aspect, fill, h16))
#
#     entries.sort(key=lambda e: e[2], reverse=True)
#
#     kept = []
#     duplicate_map = {}
#
#     for i, (path, mask, ink, asp, fill, h16) in enumerate(entries):
#         match_idx = None
#         for k in kept:
#             kpath, kmask, kink, kasp, kfill, kh16 = entries[k]
#
#             if abs(np.log(max(asp, 1e-6) / max(kasp, 1e-6))) > aspect_tol:
#                 continue
#             denom = max(fill, kfill, 1e-6)
#             if abs(fill - kfill) / denom > fill_tol:
#                 continue
#             if np.count_nonzero(h16 != kh16) > 110:
#                 continue
#
#             iou, cov = _shape_similarity(mask, kmask)
#             if iou >= iou_thresh and cov >= coverage_thresh:
#                 match_idx = k
#                 break
#
#         if match_idx is None:
#             kept.append(i)
#         else:
#             kpath = entries[match_idx][0]
#             duplicate_map.setdefault(kpath, []).append(path)
#             if delete_files:
#                 try:
#                     os.remove(path)
#                 except OSError:
#                     pass
#
#     unique_paths = [entries[k][0] for k in kept]
#     removed = sum(len(v) for v in duplicate_map.values())
#     print(f"    [Dedup: {len(template_paths)} crops -> {len(unique_paths)} unique "
#           f"({removed} duplicates removed)]")
#     return unique_paths, duplicate_map
#
#
# # =====================================================================
# # PART 4: Debug Visualization & Central Orchestration
# # =====================================================================
#
# def draw_debug(img_bgr, symbols, show_all=False):
#     """Draw bounding boxes and cluster indices on the original drawing."""
#     rng = np.random.RandomState(42)
#     colors = {}
#
#     for s in symbols:
#         if s.get("is_filtered_blank", False) and not show_all:
#             continue
#         if s.get("is_duplicate", False) and not show_all:
#             continue
#         cid = s["cluster_id"]
#         if cid not in colors:
#             colors[cid] = tuple(int(v) for v in rng.randint(50, 255, 3))
#
#     for s in symbols:
#         is_blank = s.get("is_filtered_blank", False)
#         is_dup = s.get("is_duplicate", False)
#         if (is_blank or is_dup) and not show_all:
#             continue
#
#         x, y, w, h = s["bbox"]
#         if is_blank:
#             color = (128, 128, 128)
#             label = "BLANK"
#         elif is_dup:
#             color = (128, 128, 128)
#             label = f"C{s['cluster_id']}({s['cluster_size']}) [DUP]"
#         else:
#             color = colors.get(s["cluster_id"], (128, 128, 128))
#             label = f"C{s['cluster_id']}({s['cluster_size']})"
#
#         cv2.rectangle(img_bgr, (x, y), (x + w, y + h), color, 2)
#         cv2.putText(img_bgr, label, (x, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1)
#
#     return img_bgr
#
#
# def process_single_image(input_image, output_folder, mode="normal", eps=None,
#                          min_samples=2, debug=True, filter_blank=True, min_black_percent=15,
#                          deduplicate=True, delete_files=True):
#     """
#     Extracts, filters, clusters, removes low-ink blank elements, and eliminates visual duplicates.
#     Outputs unique crop files, a details manifest, and an optional debug visualizer.
#     """
#     input_path = Path(input_image)
#     if not input_path.exists():
#         print(f"ERROR: File not found: {input_path}")
#         return 0
#
#     out_dir = Path(output_folder)
#     out_dir.mkdir(parents=True, exist_ok=True)
#
#     print(f"Extracting symbols from {input_path.name} (mode={mode})...", flush=True)
#     symbols, dbg = extract_symbols(
#         str(input_path), mode=mode, eps=eps, min_samples=min_samples,
#     )
#
#     print(f"  scale={dbg.get('scale', '?')}  parents={dbg.get('n_parents', '?')}  "
#           f"leaves={dbg.get('n_leaves', '?')}  text_filt={dbg.get('n_after_text_filter', '?')}  "
#           f"eps={dbg.get('eps', '?')}  clusters={dbg.get('n_clusters', '?')}  "
#           f"noise={dbg.get('n_noise', '?')}")
#
#     for k, v in sorted(dbg.get('cluster_sizes', {}).items(), key=lambda x: -x[1])[:10]:
#         print(f"    C{k}: {v}")
#
#     sym_dir = out_dir / "symbols"
#     sym_dir.mkdir(parents=True, exist_ok=True)
#
#     img_gray = cv2.imread(str(input_path), cv2.IMREAD_GRAYSCALE)
#     if img_gray is None:
#         print(f"ERROR: Could not open or parse image at {input_path}")
#         return 0
#
#     # 1. Save all initial variations to disk
#     saved_paths = []
#     for j, s in enumerate(symbols):
#         fname = f"sym_{j:04d}_c{s['cluster_id']}.png"
#         crop_path = sym_dir / fname
#         save_crop(img_gray, s["bbox"], PAD_FRAC, str(crop_path))
#         saved_paths.append(str(crop_path))
#
#     # 2. Filter blank or low-ink templates
#     valid_paths = saved_paths
#     if filter_blank and saved_paths:
#         print("Filtering low-ink/blank templates...", flush=True)
#         valid_paths = filter_by_black_pixel_ratio(
#             saved_paths,
#             min_black_percent=min_black_percent,
#             delete_files=delete_files
#         )
#         valid_set = set(valid_paths)
#         for j, s in enumerate(symbols):
#             s["is_filtered_blank"] = saved_paths[j] not in valid_set
#     else:
#         for s in symbols:
#             s["is_filtered_blank"] = False
#
#     # 3. Perform duplicate removal post-processing
#     if deduplicate and valid_paths:
#         print("Running visual deduplication...", flush=True)
#         unique_paths, duplicate_map = remove_duplicate_symbols(
#             valid_paths,
#             delete_files=delete_files
#         )
#         unique_set = set(unique_paths)
#
#         # Map details to metadata list
#         for j, s in enumerate(symbols):
#             path_str = saved_paths[j]
#             if s["is_filtered_blank"]:
#                 s["is_duplicate"] = False
#                 s["duplicate_of"] = None
#                 continue
#
#             is_uniq = path_str in unique_set
#             s["is_duplicate"] = not is_uniq
#
#             if not is_uniq:
#                 s["duplicate_of"] = None
#                 for kept_path, dup_list in duplicate_map.items():
#                     if path_str in dup_list:
#                         s["duplicate_of"] = Path(kept_path).name
#                         break
#             else:
#                 s["duplicate_of"] = None
#     else:
#         for s in symbols:
#             s["is_duplicate"] = False
#             s["duplicate_of"] = None
#
#     # 4. Create debug visualization
#     if debug:
#         img_bgr = cv2.imread(str(input_path))
#         if img_bgr is not None:
#             cv2.imwrite(str(out_dir / "debug.png"), draw_debug(img_bgr, symbols, show_all=False))
#
#     # 5. Save structured metadata manifest
#     with open(out_dir / "manifest.json", "w") as f:
#         json.dump({
#             "debug": dbg,
#             "symbols": [
#                 {
#                     "bbox": s["bbox"],
#                     "cluster_id": s["cluster_id"],
#                     "cluster_size": s["cluster_size"],
#                     "is_filtered_blank": s["is_filtered_blank"],
#                     "is_duplicate": s["is_duplicate"],
#                     "duplicate_of": s["duplicate_of"]
#                 }
#                 for s in symbols
#             ]
#         }, f, indent=2)
#
#     n_kept = sum(1 for s in symbols if not s["is_duplicate"] and not s["is_filtered_blank"])
#     print(f"\n[DONE] {n_kept} unique active symbols saved to -> {out_dir}")
#     return n_kept
#
#
# if __name__ == "__main__":
#     input_image = "test_page.png"
#     output_folder = "./extracted_symbols"
#
#     if Path(input_image).exists():
#         process_single_image(input_image, output_folder, mode="normal", debug=True,
#                              filter_blank=True, min_black_percent=15,
#                              deduplicate=True, delete_files=True)
#     else:
#         print(f"Please place an image named '{input_image}' in the directory to execute the pipeline.")













# This runs fine:
# import os
# import sys
# import json
# import time
# import tempfile
# import shutil
# from pathlib import Path
# from collections import Counter
# import numpy as np
#
# # Verify dependencies
# try:
#     import cv2
# except ImportError:
#     print("ERROR: opencv-python required.")
#     sys.exit(1)
# try:
#     from sklearn.preprocessing import StandardScaler
#     from sklearn.cluster import DBSCAN
#     from sklearn.decomposition import PCA
#     from sklearn.neighbors import NearestNeighbors
# except ImportError:
#     print("ERROR: scikit-learn required.")
#     sys.exit(1)
#
# PATCH_SIZE = 64
# PAD_FRAC = 0.15
# REF_HEIGHT = 18.0
#
#
# # =====================================================================
# # PART 1: Helper Functions for Scale, Binarization, and Extraction
# # =====================================================================
#
# def adaptive_binarize(gray):
#     """Adaptive thresholding with Otsu fallback. Handles uneven lighting/scans."""
#     binary_adaptive = cv2.adaptiveThreshold(
#         gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#         cv2.THRESH_BINARY_INV, 21, 10
#     )
#     white_ratio = cv2.countNonZero(binary_adaptive) / gray.size
#
#     if 0.05 < white_ratio < 0.90:
#         return binary_adaptive
#
#     _, binary_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     white_ratio_otsu = cv2.countNonZero(binary_otsu) / gray.size
#
#     if 0.05 < white_ratio_otsu < 0.90:
#         return binary_otsu
#
#     if abs(white_ratio - 0.3) < abs(white_ratio_otsu - 0.3):
#         return binary_adaptive
#     return binary_otsu
#
#
# def estimate_scale(binary):
#     """
#     Robust scale estimation for both full pages and crops.
#     Uses multiple heuristics and handles sparse/cropped images.
#     """
#     num, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
#     if num <= 1:
#         return 1.0
#
#     hs = stats[1:, 3]
#     ws = stats[1:, 2]
#     areas = stats[1:, 4]
#
#     if len(hs) < 3:
#         # Very few CCs — likely a cropped single symbol
#         # Use the largest CC as reference (assume ~50px at reference scale)
#         max_h = max(hs)
#         scale = max_h / 50.0
#         return max(0.3, min(scale, 5.0))
#
#     # Multiple scale estimates
#     h_p25 = np.percentile(hs[hs > 3], 25) if np.any(hs > 3) else np.median(hs)
#     h_med = np.median(hs)
#
#     scale_h = h_p25 / 18.0
#     scale_med = h_med / 40.0
#
#     # Check if this is a sparse crop (few CCs relative to image size)
#     img_area = binary.shape[0] * binary.shape[1]
#     cc_density = (num - 1) / (img_area / 10000)
#     if cc_density < 2 and img_area < 50000:
#         scale_crop = 0.5
#     else:
#         scale_crop = scale_h
#
#     scale = np.median([scale_h, scale_med, scale_crop])
#     return max(0.2, min(scale, 10.0))
#
#
# def remove_line_artifacts(binary, scale):
#     """
#     Conservative line removal.
#     Only removes very long thin structures that are clearly wires/pipes.
#     Uses aspect ratio + fill ratio to distinguish lines from symbols.
#     """
#     num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
#     remove_mask = np.zeros_like(binary)
#
#     for i in range(1, num_labels):
#         w = stats[i, cv2.CC_STAT_WIDTH]
#         h = stats[i, cv2.CC_STAT_HEIGHT]
#         area = stats[i, cv2.CC_STAT_AREA]
#
#         if area == 0:
#             continue
#
#         short, long = min(w, h), max(w, h)
#         fill = area / (w * h)
#         aspect = long / (short + 1)
#
#         if aspect > 15 and fill < 0.15 and long > 100 * scale:
#             remove_mask[labels == i] = 255
#
#     cleaned = binary.copy()
#     cleaned[remove_mask > 0] = 0
#     return cleaned
#
#
# def is_likely_text(roi_binary, scale):
#     """
#     Geometric text filter.
#     Identifies small, solid, near-square shapes with consistent stroke width
#     that are likely text characters rather than symbols.
#     """
#     h, w = roi_binary.shape[:2]
#     if h == 0 or w == 0:
#         return False
#
#     area = cv2.countNonZero(roi_binary)
#     if area == 0:
#         return False
#
#     short, long = min(w, h), max(w, h)
#     fill = area / (w * h)
#     aspect = long / (short + 1)
#
#     if short > 20 * scale:
#         return False
#     if fill < 0.80:
#         return False
#     if aspect > 2.5 or aspect < 0.4:
#         return False
#
#     dt = cv2.distanceTransform(roi_binary, cv2.DIST_L2, 5)
#     if dt.max() > 0:
#         mean_thickness = np.mean(dt[dt > 0])
#         std_thickness = np.std(dt[dt > 0])
#         if mean_thickness > 0:
#             cv_thickness = std_thickness / mean_thickness
#             if cv_thickness > 0.5:
#                 return False
#     return True
#
#
# def extract_robust_features(roi_binary):
#     """
#     Rotation-invariant features using Centroid-Distance Signature.
#     """
#     h, w = roi_binary.shape[:2]
#     if h == 0 or w == 0:
#         return None
#
#     kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
#     cleaned = cv2.morphologyEx(roi_binary, cv2.MORPH_CLOSE, kernel, iterations=1)
#     cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel, iterations=1)
#
#     scale = PATCH_SIZE / max(w, h)
#     rw, rh = max(1, int(w * scale)), max(1, int(h * scale))
#     resized = cv2.resize(cleaned, (rw, rh), interpolation=cv2.INTER_AREA)
#
#     canvas = np.zeros((PATCH_SIZE, PATCH_SIZE), dtype=np.uint8)
#     ox, oy = (PATCH_SIZE - rw) // 2, (PATCH_SIZE - rh) // 2
#     canvas[oy:oy + rh, ox:ox + rw] = resized
#
#     features = []
#     contours, _ = cv2.findContours(canvas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
#
#     if not contours:
#         return np.zeros(24, dtype=np.float64)
#
#     cnt = max(contours, key=cv2.contourArea)
#     if len(cnt) < 5:
#         return np.zeros(24, dtype=np.float64)
#
#     moments = cv2.moments(cnt)
#     if moments["m00"] <= 0:
#         return np.zeros(24, dtype=np.float64)
#
#     cx_c = moments["m10"] / moments["m00"]
#     cy_c = moments["m01"] / moments["m00"]
#
#     dists_to_centroid = np.sqrt((cnt[:, 0, 0] - cx_c) ** 2 + (cnt[:, 0, 1] - cy_c) ** 2)
#     dists_to_centroid = np.sort(dists_to_centroid)
#
#     if len(dists_to_centroid) >= 20:
#         indices = np.linspace(0, len(dists_to_centroid) - 1, 20, dtype=int)
#         sampled_dists = dists_to_centroid[indices]
#     else:
#         sampled_dists = np.zeros(20)
#         sampled_dists[:len(dists_to_centroid)] = dists_to_centroid
#
#     max_d = sampled_dists[-1] if sampled_dists[-1] > 0 else 1.0
#     normalized_sig = sampled_dists / max_d
#     features.extend(normalized_sig.tolist())
#
#     roi_area = cv2.countNonZero(canvas)
#     perim = cv2.arcLength(cnt, True)
#     x, y, w, h = cv2.boundingRect(cnt)
#     short, long = min(w, h), max(w, h)
#
#     circularity = 4 * np.pi * roi_area / (perim ** 2) if perim > 0 else 0
#     extent = roi_area / (w * h) if w * h > 0 else 0
#
#     hull = cv2.convexHull(cnt)
#     hull_area = cv2.contourArea(hull)
#     solidity = roi_area / hull_area if hull_area > 0 else 0
#     aspect = long / short if short > 0 else 1
#
#     features.extend([circularity, extent, solidity, aspect])
#     return np.array(features, dtype=np.float64)
#
#
# def merge_nearby_symbols(binary, candidates, scale):
#     """Merge nearby detections that are parts of the same multi-stroke symbol."""
#     if not candidates:
#         return []
#
#     sizes = [max(c["bbox"][2], c["bbox"][3]) for c in candidates]
#     median_size = np.median(sizes) if sizes else 50
#     merge_dist = max(3, int(median_size * 0.5))
#
#     n = len(candidates)
#     centers = []
#     for c in candidates:
#         x, y, w, h = c["bbox"]
#         centers.append((x + w / 2, y + h / 2))
#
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
#     indices = sorted(range(n), key=lambda i: centers[i][0])
#     for ii in range(n):
#         i = indices[ii]
#         cx1, cy1 = centers[i]
#         for jj in range(ii + 1, n):
#             j = indices[jj]
#             cx2, cy2 = centers[j]
#             if cx2 - cx1 > merge_dist:
#                 break
#             if abs(cy2 - cy1) <= merge_dist:
#                 union(i, j)
#
#     groups = {}
#     for i in range(n):
#         root = find(i)
#         if root not in groups:
#             groups[root] = []
#         groups[root].append(i)
#
#     merged = []
#     for root, members in groups.items():
#         xs = [candidates[i]["bbox"][0] for i in members]
#         ys = [candidates[i]["bbox"][1] for i in members]
#         xe = [candidates[i]["bbox"][0] + candidates[i]["bbox"][2] for i in members]
#         ye = [candidates[i]["bbox"][1] + candidates[i]["bbox"][3] for i in members]
#         x, y = min(xs), min(ys)
#         w, h = max(xe) - x, max(ye) - y
#         max_area = max(candidates[i]["area"] for i in members)
#         merged.append({"bbox": (x, y, w, h), "area": max_area, "n_merged": len(members)})
#
#     return merged
#
#
# def extract_symbols(image_path, mode="normal", eps=None, min_samples=2):
#     """Main extraction pipeline with parameters parsed programmatically."""
#     img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
#     if img is None:
#         return [], {}
#
#     img_h, img_w = img.shape
#     img_area = img_h * img_w
#
#     mode_params = {
#         "strict": {"short_lo": 25, "short_hi": 120, "extent_min": 0.35, "fill_lo": 0.25, "fill_hi": 0.85,
#                    "solidity_min": 0.50, "aspect_max": 4},
#         "normal": {"short_lo": 18, "short_hi": 150, "extent_min": 0.25, "fill_lo": 0.15, "fill_hi": 0.92,
#                    "solidity_min": 0.35, "aspect_max": 6},
#         "loose": {"short_lo": 12, "short_hi": 250, "extent_min": 0.15, "fill_lo": 0.08, "fill_hi": 0.97,
#                   "solidity_min": 0.25, "aspect_max": 8},
#     }
#     params = mode_params.get(mode, mode_params["normal"])
#
#     binary = adaptive_binarize(img)
#     scale = estimate_scale(binary)
#     binary_clean = remove_line_artifacts(binary, scale)
#
#     thick = max(2, int(3 * scale))
#     kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (thick, thick))
#     binary_closed = cv2.morphologyEx(binary_clean, cv2.MORPH_CLOSE, kernel)
#
#     contours, hierarchy = cv2.findContours(binary_closed, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     if not contours or hierarchy is None:
#         return [], {"scale": round(scale, 2)}
#
#     hier = hierarchy[0]
#     n = len(contours)
#
#     short_lo = max(params["short_lo"] * scale, 10)
#     short_hi = min(params["short_hi"] * scale, 400)
#     long_hi = min(300 * scale, 600)
#     area_max = max(img_area * 0.03, (150 * scale) ** 2)
#
#     parent_candidates = []
#     leaf_candidates = []
#
#     for i in range(n):
#         area = cv2.contourArea(contours[i])
#         if area <= 0:
#             continue
#
#         x, y, w, h = cv2.boundingRect(contours[i])
#         short, long = min(w, h), max(w, h)
#
#         if short < short_lo or short > short_hi or long > long_hi or area > area_max:
#             continue
#
#         extent = area / (w * h) if w * h > 0 else 0
#         if extent < params["extent_min"]:
#             continue
#
#         asp = long / short if short > 0 else 999
#         if asp > params["aspect_max"]:
#             continue
#
#         hull = cv2.convexHull(contours[i])
#         hull_area = cv2.contourArea(hull)
#         solidity = area / hull_area if hull_area > 0 else 0
#         if solidity < params["solidity_min"]:
#             continue
#
#         entry = {"idx": i, "bbox": (x, y, w, h), "area": area, "is_parent": hier[i][2] != -1}
#
#         if hier[i][2] != -1:
#             child_idx = hier[i][2]
#             child_area = 0
#             has_grandchild = False
#             while child_idx != -1:
#                 child_area += cv2.contourArea(contours[child_idx])
#                 if hier[child_idx][2] != -1:
#                     has_grandchild = True
#                 child_idx = hier[child_idx][0]
#             fill = 1.0 - (child_area / area) if area > 0 else 0
#
#             if fill > params["fill_hi"]:
#                 continue
#             if fill < params["fill_lo"] and not has_grandchild:
#                 continue
#
#             entry["fill"] = fill
#             parent_candidates.append(entry)
#         else:
#             if extent > 0.3 and solidity > 0.5:
#                 entry["fill"] = 1.0
#                 leaf_candidates.append(entry)
#
#     all_candidates = parent_candidates + leaf_candidates
#
#     if not all_candidates:
#         return [], {"scale": round(scale, 2), "n_parents": len(parent_candidates),
#                     "n_leaves": len(leaf_candidates)}
#
#     merged = merge_nearby_symbols(binary_closed, all_candidates, scale)
#
#     merged.sort(key=lambda c: c["area"], reverse=True)
#     kept = []
#     for c in merged:
#         cx, cy, cw, ch = c["bbox"]
#         overlap = False
#         for k in kept:
#             kx, ky, kw, kh = k["bbox"]
#             ix1, iy1 = max(cx, kx), max(cy, ky)
#             ix2, iy2 = min(cx + cw, kx + kw), min(cy + ch, ky + kh)
#             if ix1 < ix2 and iy1 < iy2:
#                 inter = (ix2 - ix1) * (iy2 - iy1)
#                 union = cw * ch + kw * kh - inter
#                 if inter / union > 0.4:
#                     overlap = True
#                     break
#         if not overlap:
#             kept.append(c)
#
#     text_filtered = []
#     aggression = 1.0
#     if len(kept) > 500:
#         aggression = 1.5
#     elif len(kept) > 200:
#         aggression = 1.2
#
#     for cand in kept:
#         x, y, w, h = cand["bbox"]
#         roi = binary_closed[y:y + h, x:x + w]
#         if is_likely_text(roi, scale * aggression):
#             continue
#         text_filtered.append(cand)
#     kept = text_filtered
#
#     if not kept:
#         return [], {"scale": round(scale, 2), "n_after_text_filter": 0}
#
#     features_list = []
#     valid_cands = []
#     for cand in kept:
#         x, y, w, h = cand["bbox"]
#         roi = binary_closed[y:y + h, x:x + w]
#         feat = extract_robust_features(roi)
#         if feat is not None:
#             features_list.append(feat)
#             valid_cands.append(cand)
#
#     if not valid_cands:
#         return [], {"scale": round(scale, 2), "n_candidates": len(kept)}
#
#     eps_initial = None
#     cluster_counts = None
#
#     if len(valid_cands) < max(10, min_samples * 3):
#         symbols = []
#         for i, cand in enumerate(valid_cands):
#             symbols.append({
#                 "bbox": cand["bbox"],
#                 "cluster_id": i,
#                 "cluster_size": 1,
#             })
#         n_clusters = len(valid_cands)
#         n_noise = 0
#     else:
#         X_all = np.array(features_list)
#         feat_scaler_all = StandardScaler()
#         X_all_scaled = feat_scaler_all.fit_transform(X_all)
#
#         n_comp = min(8, X_all_scaled.shape[1], X_all_scaled.shape[0])
#         if n_comp >= 2:
#             pca_all = PCA(n_components=n_comp)
#             X_all_pca = pca_all.fit_transform(X_all_scaled)
#         else:
#             X_all_pca = X_all_scaled
#
#         if eps is not None:
#             eps_initial = eps
#         else:
#             nn_neighbors = min(5, len(X_all_pca))
#             nn = NearestNeighbors(n_neighbors=nn_neighbors)
#             nn.fit(X_all_pca)
#             distances, _ = nn.kneighbors(X_all_pca)
#             k_dist = np.sort(distances[:, -1])
#             if len(k_dist) > 10:
#                 diffs = np.diff(k_dist)
#                 threshold = np.median(diffs) * 2
#                 elbow_idx = np.argmax(diffs > threshold) if max(diffs) > threshold else len(k_dist) // 3
#                 eps_initial = max(0.8, min(k_dist[elbow_idx], 3.0))
#             else:
#                 eps_initial = 1.0
#
#         db_all = DBSCAN(eps=eps_initial, min_samples=min_samples)
#         cl_all = db_all.fit_predict(X_all_pca)
#         cluster_counts = Counter(cl_all)
#
#         symbols = []
#         for i, cand in enumerate(valid_cands):
#             cid = int(cl_all[i])
#             csize = int(cluster_counts[cid])
#             if csize >= min_samples:
#                 symbols.append({
#                     "bbox": cand["bbox"],
#                     "cluster_id": cid,
#                     "cluster_size": csize,
#                 })
#
#         n_clusters = len(set(cl_all) - {-1})
#         n_noise = sum(1 for i in range(len(valid_cands)) if cluster_counts[cl_all[i]] < min_samples)
#
#     debug = {
#         "scale": round(scale, 2),
#         "mode": mode,
#         "n_parents": len(parent_candidates),
#         "n_leaves": len(leaf_candidates),
#         "n_merged": len(merged),
#         "n_after_text_filter": len(kept),
#         "eps": round(eps_initial, 3) if eps_initial is not None else "sparse",
#         "n_clusters": n_clusters,
#         "n_noise": n_noise,
#         "cluster_sizes": {str(k): int(v) for k, v in cluster_counts.items() if
#                           v >= min_samples} if cluster_counts is not None else {},
#     }
#     return symbols, debug
#
#
# def save_crop(img, bbox, pad_frac, out_path):
#     h, w = img.shape[:2]
#     x, y, bw, bh = bbox
#     px, py = int(bw * pad_frac), int(bh * pad_frac)
#     x1, y1 = max(0, x - px), max(0, y - py)
#     x2, y2 = min(w, x + bw + px), min(h, y + bh + py)
#     cv2.imwrite(out_path, img[y1:y2, x1:x2])
#
#
# # =====================================================================
# # PART 2: Ink-Ratio Verification Logic
# # =====================================================================
#
# def crop_to_ink(tpl_img):
#     """Crops a template grayscale image to its bounding box of non-white pixels."""
#     _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
#     coords = cv2.findNonZero(thresh)
#     if coords is None:
#         return tpl_img
#     x, y, w, h = cv2.boundingRect(coords)
#     margin = 2
#     min_x, min_y = max(0, x - margin), max(0, y - margin)
#     max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
#     return tpl_img[min_y:max_y, min_x:max_x]
#
#
# def filter_by_black_pixel_ratio(template_paths, min_black_percent=15, delete_files=False):
#     """Filters out template crops that have insufficient dark pixel ratios (low ink)."""
#     valid_templates = []
#     for path in template_paths:
#         try:
#             img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#             if img is None:
#                 continue
#
#             img_cropped = crop_to_ink(img)
#             if img_cropped.size == 0:
#                 if delete_files:
#                     try:
#                         os.remove(path)
#                     except OSError:
#                         pass
#                 continue
#
#             total_pixels = img_cropped.size
#             black_pixels = np.sum(img_cropped < 240)
#             black_percent = (black_pixels / total_pixels) * 100
#
#             if black_percent >= min_black_percent:
#                 valid_templates.append(path)
#             else:
#                 print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
#                 if delete_files:
#                     try:
#                         os.remove(path)
#                     except OSError:
#                         pass
#         except Exception as e:
#             print(f"Error processing {path}: {e}")
#
#     return valid_templates
#
#
# # =====================================================================
# # PART 3: Duplicate Symbol Removal Helpers
# # =====================================================================
#
# def _shift(mask, dy, dx):
#     h, w = mask.shape
#     out = np.zeros_like(mask)
#     ys1, ys2 = max(0, dy), min(h, h + dy)
#     xs1, xs2 = max(0, dx), min(w, w + dx)
#     yd1, yd2 = max(0, -dy), min(h, h - dy)
#     xd1, xd2 = max(0, -dx), min(w, w - dx)
#     out[ys1:ys2, xs1:xs2] = mask[yd1:yd2, xd1:xd2]
#     return out
#
#
# def _canonical_mask(img_gray, size=64):
#     """Despeckle, crop to ink, binarize, resize to a canonical square mask."""
#     _, binary_full = cv2.threshold(img_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
#     if not np.any(binary_full):
#         return None
#
#     num, labels, stats, _ = cv2.connectedComponentsWithStats(binary_full)
#     if num > 2:
#         largest = max(stats[i, cv2.CC_STAT_AREA] for i in range(1, num))
#         min_keep = max(4, int(0.01 * largest))
#         clean = np.zeros_like(binary_full)
#         for i in range(1, num):
#             if stats[i, cv2.CC_STAT_AREA] >= min_keep:
#                 clean[labels == i] = 255
#         binary_full = clean
#
#     coords = cv2.findNonZero(binary_full)
#     if coords is None:
#         return None
#     x, y, w, h = cv2.boundingRect(coords)
#     if w < 3 or h < 3:
#         return None
#     binary = binary_full[y:y + h, x:x + w]
#
#     ink_area = int(np.count_nonzero(binary))
#     if ink_area == 0:
#         return None
#
#     mask = cv2.resize(binary, (size, size), interpolation=cv2.INTER_AREA)
#     _, mask = cv2.threshold(mask, 60, 255, cv2.THRESH_BINARY)
#     mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
#
#     aspect = w / float(h)
#     fill = ink_area / float(w * h)
#     return mask, ink_area, aspect, fill
#
#
# def _shape_similarity(mask_a, mask_b, max_shift=3):
#     """Shift-tolerant shape comparison of two equal-size binary masks."""
#     a = (mask_a > 0)
#     kernel = np.ones((5, 5), np.uint8)
#     a_dil = cv2.dilate(mask_a, kernel) > 0
#     a_ink = np.count_nonzero(a)
#     best_iou, best_cov = 0.0, 0.0
#     for dy in range(-max_shift, max_shift + 1):
#         for dx in range(-max_shift, max_shift + 1):
#             b = _shift(mask_b, dy, dx) > 0
#             inter = np.count_nonzero(a & b)
#             union = np.count_nonzero(a | b)
#             iou = inter / union if union else 0.0
#
#             b_dil = cv2.dilate(b.astype(np.uint8) * 255, kernel) > 0
#             b_ink = np.count_nonzero(b)
#             cov_ab = np.count_nonzero(a & b_dil) / a_ink if a_ink else 0.0
#             cov_ba = np.count_nonzero(b & a_dil) / b_ink if b_ink else 0.0
#             cov = min(cov_ab, cov_ba)
#
#             if iou + cov > best_iou + best_cov:
#                 best_iou, best_cov = iou, cov
#                 if best_iou > 0.95 and best_cov > 0.98:
#                     return best_iou, best_cov
#     return best_iou, best_cov
#
#
# def remove_duplicate_symbols(template_paths,
#                              iou_thresh=0.82,
#                              coverage_thresh=0.90,
#                              aspect_tol=0.30,
#                              fill_tol=0.55,
#                              delete_files=False,
#                              size=64):
#     """Remove visually duplicate symbols from extracted crops."""
#     entries = []
#     for path in template_paths:
#         img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
#         if img is None:
#             continue
#         feat = _canonical_mask(img, size=size)
#         if feat is None:
#             continue
#         mask, ink_area, aspect, fill = feat
#         small = cv2.resize(mask, (16, 16), interpolation=cv2.INTER_AREA)
#         h16 = (small > 127).astype(np.uint8).flatten()
#         entries.append((path, mask, ink_area, aspect, fill, h16))
#
#     entries.sort(key=lambda e: e[2], reverse=True)
#
#     kept = []
#     duplicate_map = {}
#
#     for i, (path, mask, ink, asp, fill, h16) in enumerate(entries):
#         match_idx = None
#         for k in kept:
#             kpath, kmask, kink, kasp, kfill, kh16 = entries[k]
#
#             if abs(np.log(max(asp, 1e-6) / max(kasp, 1e-6))) > aspect_tol:
#                 continue
#             denom = max(fill, kfill, 1e-6)
#             if abs(fill - kfill) / denom > fill_tol:
#                 continue
#             if np.count_nonzero(h16 != kh16) > 110:
#                 continue
#
#             iou, cov = _shape_similarity(mask, kmask)
#             if iou >= iou_thresh and cov >= coverage_thresh:
#                 match_idx = k
#                 break
#
#         if match_idx is None:
#             kept.append(i)
#         else:
#             kpath = entries[match_idx][0]
#             duplicate_map.setdefault(kpath, []).append(path)
#             if delete_files:
#                 try:
#                     os.remove(path)
#                 except OSError:
#                     pass
#
#     unique_paths = [entries[k][0] for k in kept]
#     removed = sum(len(v) for v in duplicate_map.values())
#     print(f"    [Dedup: {len(template_paths)} crops -> {len(unique_paths)} unique "
#           f"({removed} duplicates removed)]")
#     return unique_paths, duplicate_map
#
#
# # =====================================================================
# # PART 4: Template Matching, NMS & Verification Logic
# # =====================================================================
#
# def non_max_suppression(boxes, overlapThresh=0.3):
#     if len(boxes) == 0:
#         return []
#     if boxes.dtype.kind == "i":
#         boxes = boxes.astype("float")
#
#     pick = []
#     x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
#     score = boxes[:, 4]
#     area = (x2 - x1 + 1) * (y2 - y1 + 1)
#     idxs = np.argsort(score)
#
#     while len(idxs) > 0:
#         last = len(idxs) - 1
#         i = idxs[last]
#         pick.append(i)
#
#         xx1 = np.maximum(x1[i], x1[idxs[:last]])
#         yy1 = np.maximum(y1[i], y1[idxs[:last]])
#         xx2 = np.minimum(x2[i], x2[idxs[:last]])
#         yy2 = np.minimum(y2[i], y2[idxs[:last]])
#
#         w = np.maximum(0, xx2 - xx1 + 1)
#         h = np.maximum(0, yy2 - yy1 + 1)
#
#         overlap = (w * h) / area[idxs[:last]]
#         idxs = np.delete(idxs, np.concatenate(([last], np.where(overlap > overlapThresh)[0])))
#
#     return boxes[pick].astype("int")
#
#
# def validate_match(main_img, x, y, tw, th, tpl_img=None, min_edge_density=0.02):
#     """Verify the matched region actually contains ink structure.
#     Compares ink density against the template."""
#     if y + th > main_img.shape[0] or x + tw > main_img.shape[1]:
#         return False
#     roi = main_img[y:y + th, x:x + tw]
#     edges = cv2.Canny(roi, 50, 150)
#     edge_density = np.sum(edges > 0) / (tw * th)
#     if edge_density < min_edge_density:
#         return False
#
#     if tpl_img is not None and tpl_img.size > 0:
#         tpl_ink = np.mean(tpl_img < 200)
#         roi_ink = np.mean(roi < 200)
#         if tpl_ink > 0.005:
#             ratio = roi_ink / tpl_ink
#             if ratio < 0.25 or ratio > 3.0:
#                 return False
#
#     return True
#
#
# def detect_symbols_ultra_fast(main_img_path, template_paths, output_name="result.png",
#                               strict_thresh=0.85, main_scale=1.0):
#
#     start_time = time.time()
#
#     main_img = cv2.imread(main_img_path, 0)
#     if main_img is None:
#         print("Error loading main image.")
#         return {}
#
#     h_orig, w_orig = main_img.shape[:2]
#     longest = max(h_orig, w_orig)
#
#     if longest > 2000:
#         SCALE = 2000.0 / longest
#     else:
#         SCALE = 1.0
#
#     if SCALE < 1.0:
#         main_small = cv2.resize(main_img, (0, 0), fx=SCALE, fy=SCALE,
#                                 interpolation=cv2.INTER_AREA)
#     else:
#         main_small = main_img
#
#     tags_n_boxes = {}
#     group_id = 1
#
#     OUTPUT_DIR_RUN = "./output/extracted_symbols/"
#     if os.path.exists(OUTPUT_DIR_RUN):
#         shutil.rmtree(OUTPUT_DIR_RUN)
#     os.makedirs(OUTPUT_DIR_RUN, exist_ok=True)
#
#     for template_path in template_paths:
#         tpl_name = os.path.splitext(os.path.basename(template_path))[0]
#         tpl_img = cv2.imread(template_path, 0)
#         if tpl_img is None:
#             continue
#
#         tpl_img = crop_to_ink(tpl_img)
#         th, tw = tpl_img.shape
#
#         if th < 5 or tw < 5:
#             continue
#
#         if SCALE < 1.0:
#             tpl_small = cv2.resize(tpl_img, (0, 0), fx=SCALE, fy=SCALE,
#                                    interpolation=cv2.INTER_AREA)
#         else:
#             tpl_small = tpl_img
#
#         if tpl_small.shape[0] >= main_small.shape[0] or tpl_small.shape[1] >= main_small.shape[1]:
#             continue
#
#         broad_thresh = max(0.40, 0.55 - 0.15 * max(0, 1.0 - longest / 2000))
#         res_small = cv2.matchTemplate(main_small, tpl_small, cv2.TM_CCOEFF_NORMED)
#         mask = (res_small >= broad_thresh).astype(np.uint8)
#         num_labels, _, stats, _ = cv2.connectedComponentsWithStats(mask)
#
#         candidates = []
#         for i in range(1, num_labels):
#             x, y, w, h, _ = stats[i]
#             blob = res_small[y:y + h, x:x + w]
#             _, _, _, max_loc = cv2.minMaxLoc(blob)
#             best_x = int((x + max_loc[0]) / SCALE) if SCALE < 1 else (x + max_loc[0])
#             best_y = int((y + max_loc[1]) / SCALE) if SCALE < 1 else (y + max_loc[1])
#             candidates.append((best_x, best_y))
#
#         verified_boxes = []
#
#         for (x, y) in candidates:
#             margin = 8
#             y1 = max(0, y - margin)
#             y2 = min(main_img.shape[0], y + th + margin)
#             x1 = max(0, x - margin)
#             x2 = min(main_img.shape[1], x + tw + margin)
#
#             roi = main_img[y1:y2, x1:x2]
#             if roi.shape[0] < th or roi.shape[1] < tw:
#                 continue
#
#             res_strict = cv2.matchTemplate(roi, tpl_img, cv2.TM_CCOEFF_NORMED)
#             _, max_val, _, max_loc = cv2.minMaxLoc(res_strict)
#
#             if max_val > strict_thresh:
#                 final_x = x1 + max_loc[0]
#                 final_y = y1 + max_loc[1]
#
#                 # Structural + ink-density validation against the template
#                 if not validate_match(main_img, final_x, final_y, tw, th, tpl_img=tpl_img):
#                     continue
#
#                 rx = int(final_x / main_scale)
#                 ry = int(final_y / main_scale)
#                 rw = int(tw / main_scale)
#                 rh = int(th / main_scale)
#                 verified_boxes.append([rx, ry, rx + rw, ry + rh, max_val])
#
#         if len(verified_boxes) > 0:
#             verified_boxes = np.array(verified_boxes)
#             final_boxes = non_max_suppression(verified_boxes, overlapThresh=0.3)
#         else:
#             final_boxes = []
#
#         gui_boxes = [(x1, y1, x2 - x1, y2 - y1) for (x1, y1, x2, y2, s) in final_boxes]
#
#         if gui_boxes:
#             tags_n_boxes[group_id] = gui_boxes
#             print(f"Group {group_id} ({tpl_name}) -> {len(gui_boxes)} matches")
#             out_path = os.path.join(OUTPUT_DIR_RUN, f"Group_{group_id}_{tpl_name}.png")
#             cv2.imwrite(out_path, tpl_img)
#             group_id += 1
#
#     print(f"Time: {round(time.time() - start_time, 2)} sec")
#     return tags_n_boxes
#
#
# # =====================================================================
# # PART 5: Integrated Orchestrator Function
# # =====================================================================
#
# def get_auto_counts(image_path, mode="normal", min_black_percent=5, strict_thresh=0.85):
#     """
#     Integrates extraction, low-ink filtering, duplicate removal,
#     and fast template matching into a single execution step.
#
#     Parameters:
#         image_path (str/Path): Path to the input image file.
#         mode (str): Extraction strictness; can be "strict", "normal", or "loose".
#         min_black_percent (float): Min ink-ratio threshold to keep candidates.
#         strict_thresh (float): Minimum confidence threshold for template matching.
#
#     Returns:
#         dict: A dictionary mapping group IDs to lists of bounding box coordinates (x, y, w, h).
#     """
#     image_path = Path(image_path)
#     if not image_path.exists():
#         print(f"ERROR: File not found: {image_path}")
#         return {}
#
#     # Step 1: Detect raw candidate symbols via DBSCAN pipeline
#     print(f"Extracting candidates from: {image_path.name}")
#     symbols, dbg = extract_symbols(str(image_path), mode=mode)
#     if not symbols:
#         print("No candidates detected.")
#         return {}
#
#     img_gray = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
#     if img_gray is None:
#         print("Error loading image for cropping.")
#         return {}
#
#     # Step 2: Use a temporary folder for crop-level processing, keeping the disk clean
#     with tempfile.TemporaryDirectory() as temp_dir:
#         temp_path = Path(temp_dir)
#         saved_paths = []
#
#         # Crop all found candidates out and save them locally
#         for j, s in enumerate(symbols):
#             fname = f"sym_{j:04d}_c{s['cluster_id']}.png"
#             crop_path = temp_path / fname
#             save_crop(img_gray, s["bbox"], PAD_FRAC, str(crop_path))
#             saved_paths.append(str(crop_path))
#
#         # Step 3: Run ink density validation
#         print("Filtering low-ink blank candidates...")
#         valid_paths = filter_by_black_pixel_ratio(
#             saved_paths,
#             min_black_percent=min_black_percent,
#             delete_files=True
#         )
#
#         if not valid_paths:
#             print("No valid template structures remained after blank filter.")
#             return {}
#
#         # Step 4: Visual deduplication of kept crops
#         print("Running visual duplicate analysis...")
#         unique_paths, _ = remove_duplicate_symbols(
#             valid_paths,
#             delete_files=True
#         )
#
#         if not unique_paths:
#             print("No unique templates remained after visual deduplication.")
#             return {}
#
#         # Step 5: Match the unique templates onto the main image
#         print(f"Starting template matching on {len(unique_paths)} unique templates...")
#         tags_n_boxes = detect_symbols_ultra_fast(
#             main_img_path=str(image_path),
#             template_paths=unique_paths,
#             strict_thresh=strict_thresh
#         )
#
#     return tags_n_boxes


import os
import sys
import json
import time
import tempfile
import shutil
from pathlib import Path
from collections import Counter
import numpy as np

# Verify dependencies
try:
    import cv2
except ImportError:
    print("ERROR: opencv-python required.")
    sys.exit(1)
try:
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import DBSCAN
    from sklearn.decomposition import PCA
    from sklearn.neighbors import NearestNeighbors
except ImportError:
    print("ERROR: scikit-learn required.")
    sys.exit(1)

PATCH_SIZE = 64
PAD_FRAC = 0.15
REF_HEIGHT = 18.0


# =====================================================================
# PART 1: Helper Functions for Scale, Binarization, and Extraction
# =====================================================================

def adaptive_binarize(gray):
    """Adaptive thresholding with Otsu fallback. Handles uneven lighting/scans."""
    binary_adaptive = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 21, 10
    )
    white_ratio = cv2.countNonZero(binary_adaptive) / gray.size

    if 0.05 < white_ratio < 0.90:
        return binary_adaptive

    _, binary_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    white_ratio_otsu = cv2.countNonZero(binary_otsu) / gray.size

    if 0.05 < white_ratio_otsu < 0.90:
        return binary_otsu

    if abs(white_ratio - 0.3) < abs(white_ratio_otsu - 0.3):
        return binary_adaptive
    return binary_otsu


def estimate_scale(binary):
    """
    Robust scale estimation for both full pages and crops.
    Filters out dense background grids/dots to prevent scale underestimation.
    """
    num, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num <= 1:
        return 1.0

    hs = stats[1:, 3]
    ws = stats[1:, 2]
    areas = stats[1:, 4]

    # Filter out tiny background noise/alignment grid dots (e.g., < 8x8 px)
    # to avoid skewing the median and percentile scale calculations.
    valid_mask = (hs >= 8) & (ws >= 8) & (areas >= 15)
    valid_hs = hs[valid_mask]

    # Fallback to unfiltered if too few components remain
    if len(valid_hs) < 3:
        valid_hs = hs[hs > 3]

    if len(valid_hs) == 0:
        return 1.0

    if len(valid_hs) < 3:
        max_h = max(valid_hs)
        scale = max_h / 50.0
        return max(0.3, min(scale, 5.0))

    # Multiple scale estimates
    h_p25 = np.percentile(valid_hs, 25)
    h_med = np.median(valid_hs)

    scale_h = h_p25 / 18.0
    scale_med = h_med / 40.0

    # Check if this is a sparse crop (few CCs relative to image size)
    img_area = binary.shape[0] * binary.shape[1]
    cc_density = (num - 1) / (img_area / 10000)
    if cc_density < 2 and img_area < 50000:
        scale_crop = 0.5
    else:
        scale_crop = scale_h

    scale = np.median([scale_h, scale_med, scale_crop])
    return max(0.2, min(scale, 10.0))


def remove_line_artifacts(binary, scale):
    """
    Conservative line removal.
    Only removes very long thin structures that are clearly wires/pipes.
    Uses aspect ratio + fill ratio to distinguish lines from symbols.
    """
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
    remove_mask = np.zeros_like(binary)

    for i in range(1, num_labels):
        w = stats[i, cv2.CC_STAT_WIDTH]
        h = stats[i, cv2.CC_STAT_HEIGHT]
        area = stats[i, cv2.CC_STAT_AREA]

        if area == 0:
            continue

        short, long = min(w, h), max(w, h)
        fill = area / (w * h)
        aspect = long / (short + 1)

        if aspect > 15 and fill < 0.15 and long > 100 * scale:
            remove_mask[labels == i] = 255

    cleaned = binary.copy()
    cleaned[remove_mask > 0] = 0
    return cleaned


def is_likely_text(roi_binary, scale):
    """
    Geometric text filter.
    Identifies small, solid, near-square shapes with consistent stroke width
    that are likely text characters rather than symbols.
    """
    h, w = roi_binary.shape[:2]
    if h == 0 or w == 0:
        return False

    area = cv2.countNonZero(roi_binary)
    if area == 0:
        return False

    short, long = min(w, h), max(w, h)
    fill = area / (w * h)
    aspect = long / (short + 1)

    if short > 20 * scale:
        return False
    if fill < 0.80:
        return False
    if aspect > 2.5 or aspect < 0.4:
        return False

    dt = cv2.distanceTransform(roi_binary, cv2.DIST_L2, 5)
    if dt.max() > 0:
        mean_thickness = np.mean(dt[dt > 0])
        std_thickness = np.std(dt[dt > 0])
        if mean_thickness > 0:
            cv_thickness = std_thickness / mean_thickness
            if cv_thickness > 0.5:
                return False
    return True


def extract_robust_features(roi_binary):
    """
    Rotation-invariant features using Centroid-Distance Signature.
    """
    h, w = roi_binary.shape[:2]
    if h == 0 or w == 0:
        return None

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    cleaned = cv2.morphologyEx(roi_binary, cv2.MORPH_CLOSE, kernel, iterations=1)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel, iterations=1)

    scale = PATCH_SIZE / max(w, h)
    rw, rh = max(1, int(w * scale)), max(1, int(h * scale))
    resized = cv2.resize(cleaned, (rw, rh), interpolation=cv2.INTER_AREA)

    canvas = np.zeros((PATCH_SIZE, PATCH_SIZE), dtype=np.uint8)
    ox, oy = (PATCH_SIZE - rw) // 2, (PATCH_SIZE - rh) // 2
    canvas[oy:oy + rh, ox:ox + rw] = resized

    features = []
    contours, _ = cv2.findContours(canvas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return np.zeros(24, dtype=np.float64)

    cnt = max(contours, key=cv2.contourArea)
    if len(cnt) < 5:
        return np.zeros(24, dtype=np.float64)

    moments = cv2.moments(cnt)
    if moments["m00"] <= 0:
        return np.zeros(24, dtype=np.float64)

    cx_c = moments["m10"] / moments["m00"]
    cy_c = moments["m01"] / moments["m00"]

    dists_to_centroid = np.sqrt((cnt[:, 0, 0] - cx_c) ** 2 + (cnt[:, 0, 1] - cy_c) ** 2)
    dists_to_centroid = np.sort(dists_to_centroid)

    if len(dists_to_centroid) >= 20:
        indices = np.linspace(0, len(dists_to_centroid) - 1, 20, dtype=int)
        sampled_dists = dists_to_centroid[indices]
    else:
        sampled_dists = np.zeros(20)
        sampled_dists[:len(dists_to_centroid)] = dists_to_centroid

    max_d = sampled_dists[-1] if sampled_dists[-1] > 0 else 1.0
    normalized_sig = sampled_dists / max_d
    features.extend(normalized_sig.tolist())

    roi_area = cv2.countNonZero(canvas)
    perim = cv2.arcLength(cnt, True)
    x, y, w, h = cv2.boundingRect(cnt)
    short, long = min(w, h), max(w, h)

    circularity = 4 * np.pi * roi_area / (perim ** 2) if perim > 0 else 0
    extent = roi_area / (w * h) if w * h > 0 else 0

    hull = cv2.convexHull(cnt)
    hull_area = cv2.contourArea(hull)
    solidity = roi_area / hull_area if hull_area > 0 else 0
    aspect = long / short if short > 0 else 1

    features.extend([circularity, extent, solidity, aspect])
    return np.array(features, dtype=np.float64)


def merge_nearby_symbols(binary, candidates, scale):
    """Merge nearby detections that are parts of the same multi-stroke symbol."""
    if not candidates:
        return []

    sizes = [max(c["bbox"][2], c["bbox"][3]) for c in candidates]
    median_size = np.median(sizes) if sizes else 50
    merge_dist = max(3, int(median_size * 0.5))

    n = len(candidates)
    centers = []
    for c in candidates:
        x, y, w, h = c["bbox"]
        centers.append((x + w / 2, y + h / 2))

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

    indices = sorted(range(n), key=lambda i: centers[i][0])
    for ii in range(n):
        i = indices[ii]
        cx1, cy1 = centers[i]
        for jj in range(ii + 1, n):
            j = indices[jj]
            cx2, cy2 = centers[j]
            if cx2 - cx1 > merge_dist:
                break
            if abs(cy2 - cy1) <= merge_dist:
                union(i, j)

    groups = {}
    for i in range(n):
        root = find(i)
        if root not in groups:
            groups[root] = []
        groups[root].append(i)

    merged = []
    for root, members in groups.items():
        xs = [candidates[i]["bbox"][0] for i in members]
        ys = [candidates[i]["bbox"][1] for i in members]
        xe = [candidates[i]["bbox"][0] + candidates[i]["bbox"][2] for i in members]
        ye = [candidates[i]["bbox"][1] + candidates[i]["bbox"][3] for i in members]
        x, y = min(xs), min(ys)
        w, h = max(xe) - x, max(ye) - y
        max_area = max(candidates[i]["area"] for i in members)
        merged.append({"bbox": (x, y, w, h), "area": max_area, "n_merged": len(members)})

    return merged


def extract_symbols(image_path, mode="normal", eps=None, min_samples=2):
    """Main extraction pipeline with parameters parsed programmatically."""
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return [], {}

    img_h, img_w = img.shape
    img_area = img_h * img_w

    mode_params = {
        "strict": {"short_lo": 25, "short_hi": 120, "extent_min": 0.35, "fill_lo": 0.25, "fill_hi": 0.85,
                   "solidity_min": 0.50, "aspect_max": 4},
        "normal": {"short_lo": 18, "short_hi": 150, "extent_min": 0.25, "fill_lo": 0.15, "fill_hi": 0.92,
                   "solidity_min": 0.35, "aspect_max": 6},
        "loose": {"short_lo": 12, "short_hi": 250, "extent_min": 0.15, "fill_lo": 0.08, "fill_hi": 0.97,
                  "solidity_min": 0.25, "aspect_max": 8},
    }
    params = mode_params.get(mode, mode_params["normal"])

    binary = adaptive_binarize(img)
    scale = estimate_scale(binary)
    binary_clean = remove_line_artifacts(binary, scale)

    thick = max(2, int(3 * scale))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (thick, thick))
    binary_closed = cv2.morphologyEx(binary_clean, cv2.MORPH_CLOSE, kernel)

    contours, hierarchy = cv2.findContours(binary_closed, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if not contours or hierarchy is None:
        return [], {"scale": round(scale, 2)}

    hier = hierarchy[0]
    n = len(contours)

    short_lo = max(params["short_lo"] * scale, 10)
    short_hi = min(params["short_hi"] * scale, 400)
    long_hi = min(300 * scale, 600)
    area_max = max(img_area * 0.03, (150 * scale) ** 2)

    parent_candidates = []
    leaf_candidates = []

    for i in range(n):
        area = cv2.contourArea(contours[i])
        if area <= 0:
            continue

        x, y, w, h = cv2.boundingRect(contours[i])
        short, long = min(w, h), max(w, h)

        if short < short_lo or short > short_hi or long > long_hi or area > area_max:
            continue

        extent = area / (w * h) if w * h > 0 else 0
        if extent < params["extent_min"]:
            continue

        asp = long / short if short > 0 else 999
        if asp > params["aspect_max"]:
            continue

        hull = cv2.convexHull(contours[i])
        hull_area = cv2.contourArea(hull)
        solidity = area / hull_area if hull_area > 0 else 0
        if solidity < params["solidity_min"]:
            continue

        entry = {"idx": i, "bbox": (x, y, w, h), "area": area, "is_parent": hier[i][2] != -1}

        if hier[i][2] != -1:
            child_idx = hier[i][2]
            child_area = 0
            has_grandchild = False
            while child_idx != -1:
                child_area += cv2.contourArea(contours[child_idx])
                if hier[child_idx][2] != -1:
                    has_grandchild = True
                child_idx = hier[child_idx][0]
            fill = 1.0 - (child_area / area) if area > 0 else 0

            if fill > params["fill_hi"]:
                continue
            if fill < params["fill_lo"] and not has_grandchild:
                continue

            entry["fill"] = fill
            parent_candidates.append(entry)
        else:
            if extent > 0.3 and solidity > 0.5:
                entry["fill"] = 1.0
                leaf_candidates.append(entry)

    all_candidates = parent_candidates + leaf_candidates

    if not all_candidates:
        return [], {"scale": round(scale, 2), "n_parents": len(parent_candidates),
                    "n_leaves": len(leaf_candidates)}

    merged = merge_nearby_symbols(binary_closed, all_candidates, scale)

    merged.sort(key=lambda c: c["area"], reverse=True)
    kept = []
    for c in merged:
        cx, cy, cw, ch = c["bbox"]
        overlap = False
        for k in kept:
            kx, ky, kw, kh = k["bbox"]
            ix1, iy1 = max(cx, kx), max(cy, ky)
            ix2, iy2 = min(cx + cw, kx + kw), min(cy + ch, ky + kh)
            if ix1 < ix2 and iy1 < iy2:
                inter = (ix2 - ix1) * (iy2 - iy1)
                union = cw * ch + kw * kh - inter
                if inter / union > 0.4:
                    overlap = True
                    break
        if not overlap:
            kept.append(c)

    text_filtered = []
    aggression = 1.0
    if len(kept) > 500:
        aggression = 1.5
    elif len(kept) > 200:
        aggression = 1.2

    for cand in kept:
        x, y, w, h = cand["bbox"]
        roi = binary_closed[y:y + h, x:x + w]
        if is_likely_text(roi, scale * aggression):
            continue
        text_filtered.append(cand)
    kept = text_filtered

    if not kept:
        return [], {"scale": round(scale, 2), "n_after_text_filter": 0}

    features_list = []
    valid_cands = []
    for cand in kept:
        x, y, w, h = cand["bbox"]
        roi = binary_closed[y:y + h, x:x + w]
        feat = extract_robust_features(roi)
        if feat is not None:
            features_list.append(feat)
            valid_cands.append(cand)

    if not valid_cands:
        return [], {"scale": round(scale, 2), "n_candidates": len(kept)}

    eps_initial = None
    cluster_counts = None

    if len(valid_cands) < max(10, min_samples * 3):
        symbols = []
        for i, cand in enumerate(valid_cands):
            symbols.append({
                "bbox": cand["bbox"],
                "cluster_id": i,
                "cluster_size": 1,
            })
        n_clusters = len(valid_cands)
        n_noise = 0
    else:
        X_all = np.array(features_list)
        feat_scaler_all = StandardScaler()
        X_all_scaled = feat_scaler_all.fit_transform(X_all)

        n_comp = min(8, X_all_scaled.shape[1], X_all_scaled.shape[0])
        if n_comp >= 2:
            pca_all = PCA(n_components=n_comp)
            X_all_pca = pca_all.fit_transform(X_all_scaled)
        else:
            X_all_pca = X_all_scaled

        if eps is not None:
            eps_initial = eps
        else:
            nn_neighbors = min(5, len(X_all_pca))
            nn = NearestNeighbors(n_neighbors=nn_neighbors)
            nn.fit(X_all_pca)
            distances, _ = nn.kneighbors(X_all_pca)
            k_dist = np.sort(distances[:, -1])
            if len(k_dist) > 10:
                diffs = np.diff(k_dist)
                threshold = np.median(diffs) * 2
                elbow_idx = np.argmax(diffs > threshold) if max(diffs) > threshold else len(k_dist) // 3
                eps_initial = max(0.8, min(k_dist[elbow_idx], 3.0))
            else:
                eps_initial = 1.0

        db_all = DBSCAN(eps=eps_initial, min_samples=min_samples)
        cl_all = db_all.fit_predict(X_all_pca)
        cluster_counts = Counter(cl_all)

        symbols = []
        for i, cand in enumerate(valid_cands):
            cid = int(cl_all[i])
            csize = int(cluster_counts[cid])
            if csize >= min_samples:
                symbols.append({
                    "bbox": cand["bbox"],
                    "cluster_id": cid,
                    "cluster_size": csize,
                })

        n_clusters = len(set(cl_all) - {-1})
        n_noise = sum(1 for i in range(len(valid_cands)) if cluster_counts[cl_all[i]] < min_samples)

    debug = {
        "scale": round(scale, 2),
        "mode": mode,
        "n_parents": len(parent_candidates),
        "n_leaves": len(leaf_candidates),
        "n_merged": len(merged),
        "n_after_text_filter": len(kept),
        "eps": round(eps_initial, 3) if eps_initial is not None else "sparse",
        "n_clusters": n_clusters,
        "n_noise": n_noise,
        "cluster_sizes": {str(k): int(v) for k, v in cluster_counts.items() if
                          v >= min_samples} if cluster_counts is not None else {},
    }
    return symbols, debug


def save_crop(img, bbox, pad_frac, out_path):
    h, w = img.shape[:2]
    x, y, bw, bh = bbox
    px, py = int(bw * pad_frac), int(bh * pad_frac)
    x1, y1 = max(0, x - px), max(0, y - py)
    x2, y2 = min(w, x + bw + px), min(h, y + bh + py)
    cv2.imwrite(out_path, img[y1:y2, x1:x2])


# =====================================================================
# PART 2: Ink-Ratio Verification Logic
# =====================================================================

def crop_to_ink(tpl_img):
    """Crops a template grayscale image to its bounding box of non-white pixels."""
    _, thresh = cv2.threshold(tpl_img, 245, 255, cv2.THRESH_BINARY_INV)
    coords = cv2.findNonZero(thresh)
    if coords is None:
        return tpl_img
    x, y, w, h = cv2.boundingRect(coords)
    margin = 2
    min_x, min_y = max(0, x - margin), max(0, y - margin)
    max_x, max_y = min(tpl_img.shape[1], x + w + margin), min(tpl_img.shape[0], y + h + margin)
    return tpl_img[min_y:max_y, min_x:max_x]


def filter_by_black_pixel_ratio(template_paths, min_black_percent=15, delete_files=False):
    """Filters out template crops that have insufficient dark pixel ratios (low ink)."""
    valid_templates = []
    for path in template_paths:
        try:
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue

            img_cropped = crop_to_ink(img)
            if img_cropped.size == 0:
                if delete_files:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                continue

            total_pixels = img_cropped.size
            black_pixels = np.sum(img_cropped < 240)
            black_percent = (black_pixels / total_pixels) * 100

            if black_percent >= min_black_percent:
                valid_templates.append(path)
            else:
                print(f"🗑️ Filtered blank template: {path} (Ink ratio: {black_percent:.2f}%)")
                if delete_files:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
        except Exception as e:
            print(f"Error processing {path}: {e}")

    return valid_templates


# =====================================================================
# PART 3: Duplicate Symbol Removal Helpers
# =====================================================================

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
    """Despeckle, crop to ink, binarize, resize to a canonical square mask."""
    _, binary_full = cv2.threshold(img_gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    if not np.any(binary_full):
        return None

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
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)

    aspect = w / float(h)
    fill = ink_area / float(w * h)
    return mask, ink_area, aspect, fill


def _shape_similarity(mask_a, mask_b, max_shift=3):
    """Shift-tolerant shape comparison of two equal-size binary masks."""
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

            if iou + cov > best_iou + best_cov:
                best_iou, best_cov = iou, cov
                if best_iou > 0.95 and best_cov > 0.98:
                    return best_iou, best_cov
    return best_iou, best_cov


def remove_duplicate_symbols(template_paths,
                             iou_thresh=0.90,
                             coverage_thresh=0.90,
                             aspect_tol=0.30,
                             fill_tol=0.55,
                             delete_files=False,
                             size=64):
    """Remove visually duplicate symbols from extracted crops."""
    entries = []
    for path in template_paths:
        img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        feat = _canonical_mask(img, size=size)
        if feat is None:
            continue
        mask, ink_area, aspect, fill = feat
        small = cv2.resize(mask, (16, 16), interpolation=cv2.INTER_AREA)
        h16 = (small > 127).astype(np.uint8).flatten()
        entries.append((path, mask, ink_area, aspect, fill, h16))

    entries.sort(key=lambda e: e[2], reverse=True)

    kept = []
    duplicate_map = {}

    for i, (path, mask, ink, asp, fill, h16) in enumerate(entries):
        match_idx = None
        for k in kept:
            kpath, kmask, kink, kasp, kfill, kh16 = entries[k]

            if abs(np.log(max(asp, 1e-6) / max(kasp, 1e-6))) > aspect_tol:
                continue
            denom = max(fill, kfill, 1e-6)
            if abs(fill - kfill) / denom > fill_tol:
                continue
            if np.count_nonzero(h16 != kh16) > 110:
                continue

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
    print(f"    [Dedup: {len(template_paths)} crops -> {len(unique_paths)} unique "
          f"({removed} duplicates removed)]")
    return unique_paths, duplicate_map


# =====================================================================
# PART 4: Template Matching, NMS & Verification Logic
# =====================================================================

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
    Compares ink density against the template."""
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
                              strict_thresh=0.85, main_scale=1.0):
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
    if os.path.exists(OUTPUT_DIR_RUN):
        shutil.rmtree(OUTPUT_DIR_RUN)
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

                # Structural + ink-density validation against the template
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
            out_path = os.path.join(OUTPUT_DIR_RUN, f"Group_{group_id}_{tpl_name}.png")
            cv2.imwrite(out_path, tpl_img)
            group_id += 1

    print(f"Time: {round(time.time() - start_time, 2)} sec")
    return tags_n_boxes


# =====================================================================
# PART 5: Integrated Orchestrator Function
# =====================================================================

def get_auto_counts(image_path, mode="normal", min_black_percent=5, strict_thresh=0.80):
    """
    Integrates extraction, low-ink filtering, duplicate removal,
    and fast template matching into a single execution step.
    """
    image_path = Path(image_path)
    if not image_path.exists():
        print(f"ERROR: File not found: {image_path}")
        return {}

    # Step 1: Detect raw candidate symbols via DBSCAN pipeline
    print(f"Extracting candidates from: {image_path.name}")
    symbols, dbg = extract_symbols(str(image_path), mode=mode)
    if not symbols:
        print("No candidates detected.")
        return {}

    img_gray = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if img_gray is None:
        print("Error loading image for cropping.")
        return {}

    # Step 2: Use a temporary folder for crop-level processing
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        saved_paths = []

        # Crop all found candidates out and save them locally
        for j, s in enumerate(symbols):
            fname = f"sym_{j:04d}_c{s['cluster_id']}.png"
            crop_path = temp_path / fname
            save_crop(img_gray, s["bbox"], PAD_FRAC, str(crop_path))
            saved_paths.append(str(crop_path))

        # Step 3: Run ink density validation
        print("Filtering low-ink blank candidates...")
        valid_paths = filter_by_black_pixel_ratio(
            saved_paths,
            min_black_percent=min_black_percent,
            delete_files=True
        )

        if not valid_paths:
            print("No valid template structures remained after blank filter.")
            return {}

        # Step 4: Visual deduplication of kept crops
        print("Running visual duplicate analysis...")
        unique_paths, _ = remove_duplicate_symbols(
            valid_paths,
            delete_files=True
        )

        if not unique_paths:
            print("No unique templates remained after visual deduplication.")
            return {}

        # Step 5: Match the unique templates onto the main image
        print(f"Starting template matching on {len(unique_paths)} unique templates...")
        tags_n_boxes = detect_symbols_ultra_fast(
            main_img_path=str(image_path),
            template_paths=unique_paths,
            strict_thresh=strict_thresh
        )

    return tags_n_boxes


# Usage Example:
# if __name__ == "__main__":
    # Replace with your actual image path
    # image_path = "image.png"

    # if os.path.exists(image_path):
    #     results = get_auto_counts(image_path)
    #     print("Detection results:", results)
    # else:
    #     print(f"Please save your image as '{image_path}' or update the path in the script to run.")