import os
import sys
import json
from pathlib import Path
from collections import Counter
import numpy as np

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
    Uses multiple heuristics and handles sparse/cropped images.
    """
    num, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if num <= 1:
        return 1.0

    hs = stats[1:, 3]
    ws = stats[1:, 2]
    areas = stats[1:, 4]

    if len(hs) < 3:
        # Very few CCs — likely a cropped single symbol
        # Use the largest CC as reference (assume ~50px at reference scale)
        max_h = max(hs)
        scale = max_h / 50.0
        return max(0.3, min(scale, 5.0))

    # Multiple scale estimates
    h_p25 = np.percentile(hs[hs > 3], 25) if np.any(hs > 3) else np.median(hs)
    h_med = np.median(hs)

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
    # Find connected components in the binary
    num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)

    # Create a mask of components to remove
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

        # Only remove if ALL of these conditions are met:
        # 1. Very elongated (aspect ratio > 15)
        # 2. Very low fill ratio (< 0.15) — thin line
        # 3. Long enough to be a wire (> 100px)
        if aspect > 15 and fill < 0.15 and long > 100 * scale:
            remove_mask[labels == i] = 255

    # Remove the identified line structures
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

    # Must be small enough to be text
    if short > 20 * scale:
        return False

    # Must be nearly solid
    if fill < 0.80:
        return False

    # Must be near-square (text chars are roughly square)
    if aspect > 2.5 or aspect < 0.4:
        return False

    # Check stroke consistency — text has uniform stroke width
    dt = cv2.distanceTransform(roi_binary, cv2.DIST_L2, 5)
    if dt.max() > 0:
        mean_thickness = np.mean(dt[dt > 0])
        std_thickness = np.std(dt[dt > 0])
        if mean_thickness > 0:
            cv_thickness = std_thickness / mean_thickness
            # High CV means varying stroke width = likely a symbol
            if cv_thickness > 0.5:
                return False

    # Passed all checks — likely text
    return True


def extract_robust_features(roi_binary):
    """
    Rotation-invariant features using Centroid-Distance Signature.

    Instead of sampling contour points from an arbitrary start (which breaks
    rotation invariance), we compute distances from every boundary point to
    the shape's center of mass, sort them, and normalize.

    This is fully invariant to rotation, translation, starting point, and scale.
    """
    h, w = roi_binary.shape[:2]
    if h == 0 or w == 0:
        return None

    # Morphological cleanup
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    cleaned = cv2.morphologyEx(roi_binary, cv2.MORPH_CLOSE, kernel, iterations=1)
    cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel, iterations=1)

    # Resize to fixed patch
    scale = PATCH_SIZE / max(w, h)
    rw, rh = max(1, int(w * scale)), max(1, int(h * scale))
    resized = cv2.resize(cleaned, (rw, rh), interpolation=cv2.INTER_AREA)

    canvas = np.zeros((PATCH_SIZE, PATCH_SIZE), dtype=np.uint8)
    ox, oy = (PATCH_SIZE - rw) // 2, (PATCH_SIZE - rh) // 2
    canvas[oy:oy + rh, ox:ox + rw] = resized

    features = []

    # --- Centroid-Distance Signature ---
    contours, _ = cv2.findContours(canvas, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return np.zeros(24, dtype=np.float64)  # Fixed size: 20 centroid + 4 geometric

    cnt = max(contours, key=cv2.contourArea)

    if len(cnt) < 5:
        return np.zeros(24, dtype=np.float64)

    # Compute centroid
    moments = cv2.moments(cnt)
    if moments["m00"] <= 0:
        return np.zeros(24, dtype=np.float64)

    cx_c = moments["m10"] / moments["m00"]
    cy_c = moments["m01"] / moments["m00"]

    # Distance from EVERY boundary pixel to centroid
    dists_to_centroid = np.sqrt((cnt[:, 0, 0] - cx_c) ** 2 + (cnt[:, 0, 1] - cy_c) ** 2)

    # SORTING makes the arbitrary starting point irrelevant (rotation invariant)
    dists_to_centroid = np.sort(dists_to_centroid)

    # Resample to fixed size (20 features) using linear interpolation
    if len(dists_to_centroid) >= 20:
        indices = np.linspace(0, len(dists_to_centroid) - 1, 20, dtype=int)
        sampled_dists = dists_to_centroid[indices]
    else:
        # Pad if too few points
        sampled_dists = np.zeros(20)
        sampled_dists[:len(dists_to_centroid)] = dists_to_centroid

    # Normalize by maximum distance (scale invariant)
    max_d = sampled_dists[-1] if sampled_dists[-1] > 0 else 1.0
    normalized_sig = sampled_dists / max_d
    features.extend(normalized_sig.tolist())

    # --- Geometric features (rotation-invariant) ---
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
    """
    Main extraction with parameters parsed programmatically.
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return [], {}

    img_h, img_w = img.shape
    img_area = img_h * img_w

    # Mode-dependent parameters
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

    # FIX 4: DBSCAN with stability for sparse drawings
    if len(valid_cands) < max(10, min_samples * 3):
        # Too few candidates for clustering — output all as-is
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


def draw_debug(img_bgr, symbols):
    rng = np.random.RandomState(42)
    colors = {}
    for s in symbols:
        cid = s["cluster_id"]
        if cid not in colors:
            colors[cid] = tuple(int(v) for v in rng.randint(50, 255, 3))
    for s in symbols:
        x, y, w, h = s["bbox"]
        color = colors.get(s["cluster_id"], (128, 128, 128))
        cv2.rectangle(img_bgr, (x, y), (x + w, y + h), color, 2)
        cv2.putText(img_bgr, f"C{s['cluster_id']}({s['cluster_size']})",
                    (x, y - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1)
    return img_bgr


def process_single_image(input_image, output_folder, mode="normal", eps=None, min_samples=2, debug=True):
    """
    Extracts, filters, clusters and saves symbols from a single drawing image.
    Outputs cropped symbol png files, a JSON manifest, and an optional debug overlay image.
    """
    input_path = Path(input_image)
    if not input_path.exists():
        print(f"ERROR: File not found: {input_path}")
        return 0

    out_dir = Path(output_folder)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Extracting symbols from {input_path.name} (mode={mode})...", flush=True)
    symbols, dbg = extract_symbols(
        str(input_path), mode=mode, eps=eps, min_samples=min_samples,
    )

    print(f"  scale={dbg.get('scale', '?')}  parents={dbg.get('n_parents', '?')}  "
          f"leaves={dbg.get('n_leaves', '?')}  text_filt={dbg.get('n_after_text_filter', '?')}  "
          f"eps={dbg.get('eps', '?')}  clusters={dbg.get('n_clusters', '?')}  "
          f"noise={dbg.get('n_noise', '?')}")

    for k, v in sorted(dbg.get('cluster_sizes', {}).items(), key=lambda x: -x[1])[:10]:
        print(f"    C{k}: {v}")

    sym_dir = out_dir / "symbols"
    sym_dir.mkdir(parents=True, exist_ok=True)

    img_gray = cv2.imread(str(input_path), cv2.IMREAD_GRAYSCALE)
    if img_gray is None:
        print(f"ERROR: Could not open or parse image at {input_path}")
        return 0

    n_saved = len(symbols)
    for j, s in enumerate(symbols):
        fname = f"sym_{j:04d}_c{s['cluster_id']}.png"
        save_crop(img_gray, s["bbox"], PAD_FRAC, str(sym_dir / fname))

    if debug:
        img_bgr = cv2.imread(str(input_path))
        if img_bgr is not None:
            cv2.imwrite(str(out_dir / "debug.png"), draw_debug(img_bgr, symbols))

    with open(out_dir / "manifest.json", "w") as f:
        json.dump({
            "debug": dbg,
            "symbols": [
                {
                    "bbox": s["bbox"],
                    "cluster_id": s["cluster_id"],
                    "cluster_size": s["cluster_size"]
                }
                for s in symbols
            ]
        }, f, indent=2)

    print(f"\n[DONE] {n_saved} symbols extracted to -> {out_dir}")
    return n_saved


if __name__ == "__main__":
    input_image = "test_page.png"
    output_folder = "./extracted_symbols"

    # Run the processing pipeline if the example image exists
    if Path(input_image).exists():
        process_single_image(input_image, output_folder, mode="normal", debug=True)
    else:
        print(f"Please place an image named '{input_image}' in the directory to execute the pipeline.")
