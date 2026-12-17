"""Automatically detect and cleanly crop every individual subplot and legend strip
from CCWZ-2025-NBER-w31416.pdf (main Figures 2, 4, 6, 7-11 and Appendix Figures B.1-E.3).

Features:
  - Extracts native high-res embedded figures (2400-5054 px wide) without downscale loss.
  - Isolates bottom shared legend box strictly at the first white gap immediately above
    the legend frame (never pulling Row-2 x-axis labels into the legend).
  - Handles 2x2 no-title plots (Fig 2, 4, C.1) by placing Row-1 x-axis labels cleanly
    on Row 1 (right above Row 2's top axes frame).
  - Handles wide overhanging Row-1 titles in 5x4 IRFs (Fig 7, 8, 9, 11) by splitting
    Row-1 title band and plot-box body independently at their true zero-ink gaps and
    centering each complete title above its plot box.
  - Produces contact sheets in scratch/subplot_contacts/ for 100% visual QA.
"""
from __future__ import annotations

import io
import json
import pathlib
import fitz
import numpy as np
from PIL import Image, ImageDraw

WP_PDF = pathlib.Path(r"E:\cloud-eagle\cross-border-data-flows-reading\build\papers\core\CCWZ-2025-NBER-w31416.pdf")
FIG_DIR = pathlib.Path(r"E:\cloud-eagle\cross-border-data-flows-reading\tutorial\figures")
SUB_DIR = FIG_DIR / "subplots"
SUB_DIR.mkdir(parents=True, exist_ok=True)
CONTACT_DIR = pathlib.Path(r"C:\Users\david\.gemini\antigravity\brain\7e4eb9b1-911c-47e8-9338-cb0239afa03e\scratch\subplot_contacts")
CONTACT_DIR.mkdir(parents=True, exist_ok=True)


def non_white_mask(arr: np.ndarray, thresh: int = 242) -> np.ndarray:
    return np.any(arr < thresh, axis=2)


def trim_rgb(img: Image.Image, pad: int = 10, thresh: int = 244) -> Image.Image:
    arr = np.asarray(img)
    mask = non_white_mask(arr, thresh=thresh)
    ys, xs = np.where(mask)
    if len(ys) == 0 or len(xs) == 0:
        return img
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(arr.shape[0], int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(arr.shape[1], int(xs.max()) + pad + 1)
    return img.crop((x0, y0, x1, y1))


def find_min_ink_cut(ink_1d: np.ndarray, center: int, half_win: int, prefer_high: bool = False) -> tuple[int, int]:
    """Find midpoint of best zero-ink (or min-ink) run near `center`."""
    n = len(ink_1d)
    lo = max(1, center - half_win)
    hi = min(n - 2, center + half_win)
    seg = ink_1d[lo : hi + 1]
    min_val = int(seg.min())

    runs = []
    in_run = False
    start = 0
    for i, val in enumerate(seg):
        if val <= min_val:
            if not in_run:
                start = i
                in_run = True
        else:
            if in_run:
                runs.append((lo + start, lo + i - 1))
                in_run = False
    if in_run:
        runs.append((lo + start, lo + len(seg) - 1))

    if prefer_high:
        # Choose the bottom-most/right-most valid run (width >= 2 if any)
        valid = [ab for ab in runs if ab[1] - ab[0] + 1 >= 2] or runs
        best = max(valid, key=lambda ab: ab[1])
        return (best[0] + best[1]) // 2, min_val

    best = max(runs, key=lambda ab: (ab[1] - ab[0] + 1, -abs((ab[0] + ab[1]) // 2 - center)))
    return (best[0] + best[1]) // 2, min_val


def detect_bottom_legend_split(arr: np.ndarray) -> int:
    """Scan upward from bottom ink to find the FIRST clear white gap right above the framed legend box."""
    H, W = arr.shape[:2]
    mask = non_white_mask(arr, thresh=242)
    row_ink = mask.sum(axis=1)
    ys = np.where(row_ink > 0)[0]
    y_bot = int(ys.max())

    # Legend box height is typically 2.0% to 7.2% of total image height.
    # Start scanning upward from y_bot - 1.5%H until we hit the first pure-white gap (>=3px).
    y_start = max(0, y_bot - int(H * 0.015))
    y_limit = max(0, y_bot - int(H * 0.095))
    y = y_start
    while y >= y_limit:
        if row_ink[y] <= 2:
            gap_bot = y
            while y >= y_limit and row_ink[y] <= 2:
                y -= 1
            gap_top = y + 1
            if gap_bot - gap_top + 1 >= 3:
                return (gap_top + gap_bot) // 2
        y -= 1
    # Fallback: minimum ink in [y_limit, y_start]
    cut, _ = find_min_ink_cut(row_ink, (y_limit + y_start) // 2, (y_start - y_limit) // 2, prefer_high=True)
    return cut


def detect_row_box_tops(gmask: np.ndarray, nrows: int) -> list[int]:
    """Detect y-coordinates of the top horizontal axis frame for each row of subplots."""
    GH, GW = gmask.shape
    row_ink = gmask.sum(axis=1)
    # Horizontal axis frames have very high ink density across multiple subplots (> 45% of GW)
    strong = np.where(row_ink > GW * 0.42)[0]
    # Cluster contiguous y rows into horizontal lines
    lines = []
    if len(strong):
        s = prev = int(strong[0])
        for v in strong[1:]:
            v = int(v)
            if v <= prev + 3:
                prev = v
            else:
                lines.append((s + prev) // 2)
                s = prev = v
        lines.append((s + prev) // 2)
    # Each subplot row has 2 main horizontal axis lines (top & bottom); take top of each row
    # Group lines into nrows bins
    tops = []
    for r in range(nrows):
        lo = int(GH * (r / nrows - 0.08))
        hi = int(GH * ((r + 0.55) / nrows))
        cand = [y for y in lines if lo <= y <= hi]
        tops.append(min(cand) if cand else int(GH * r / nrows))
    return tops


def split_row1_overhang_titles(
    row_arr: np.ndarray,
    ncols: int,
    global_x_cuts: list[int],
) -> list[Image.Image]:
    """For 5x4 IRF Row 1 where wide titles (Y_H, Y_F) overhang into neighboring gutters,
    split the title band and plot-box body independently at their true zero-ink gaps,
    then cleanly composite each complete title centered above its plot box."""
    RH, RW = row_arr.shape[:2]
    rmask = non_white_mask(row_arr, thresh=242)
    row_ink = rmask.sum(axis=1)

    # Locate top border of Row-1 plot boxes (strong horizontal line > 45% width)
    box_rows = np.where(row_ink > RW * 0.45)[0]
    y_box_top = int(box_rows[0])

    # Split slightly above y_box_top so title text is separated from the plot frame.
    # Note: on Fig 9 Col 4 (Consumption, C), "x10^-3" sits inside the title-height band at x ~ 0.79W,
    # to the RIGHT of the 74px white gap after "Y_F" (at x ~ 0.77W), so splitting title_band at its
    # true zero-ink gaps keeps "Y_F" with Col 3 and "x10^-3 + Consumption, C" with Col 4!
    y_split = max(4, y_box_top - 4)
    title_arr = row_arr[:y_split, :, :]
    body_arr = row_arr[y_split:, :, :]

    # 1. Body vertical cuts (strictly on plot boxes & y-labels, zero title overhang!)
    body_col_ink = non_white_mask(body_arr, thresh=242).sum(axis=0)
    body_x_cuts = [0]
    for c in range(1, ncols):
        cx, _ = find_min_ink_cut(body_col_ink, global_x_cuts[c], half_win=int(RW * 0.04))
        body_x_cuts.append(cx)
    body_x_cuts.append(RW)

    # 2. Title vertical cuts: search for zero-ink gaps near expected inter-title positions
    # For 4 cols: expected inter-title gaps near 0.23W, 0.505W, 0.775W
    title_col_ink = non_white_mask(title_arr, thresh=242).sum(axis=0)
    expected_title_fracs = [0.23, 0.505, 0.775] if ncols == 4 else [c / ncols for c in range(1, ncols)]
    title_x_cuts = [0]
    for frac in expected_title_fracs:
        tx, _ = find_min_ink_cut(title_col_ink, int(RW * frac), half_win=int(RW * 0.045))
        title_x_cuts.append(tx)
    title_x_cuts.append(RW)

    cells: list[Image.Image] = []
    for c in range(ncols):
        t_crop = trim_rgb(Image.fromarray(title_arr[:, title_x_cuts[c] : title_x_cuts[c + 1], :]), pad=3, thresh=244)
        b_crop = trim_rgb(Image.fromarray(body_arr[:, body_x_cuts[c] : body_x_cuts[c + 1], :]), pad=3, thresh=244)

        # Find horizontal center of plot box inside b_crop (excluding left y-label)
        b_mask = non_white_mask(np.asarray(b_crop), thresh=242)
        b_top_line = np.where(b_mask[:25, :].sum(axis=1) > b_crop.width * 0.45)[0]
        if len(b_top_line) > 0:
            xs_box = np.where(b_mask[b_top_line[0], :])[0]
            box_center_x = int((xs_box.min() + xs_box.max()) // 2)
        else:
            box_center_x = b_crop.width // 2

        # Determine canvas width so title never clips on left or right
        # Align title center to box_center_x
        t_left_in_b = box_center_x - t_crop.width // 2
        shift_b = max(0, -t_left_in_b)
        t_x = t_left_in_b + shift_b
        b_x = shift_b
        total_w = max(b_x + b_crop.width, t_x + t_crop.width)
        gap_tb = 3
        total_h = t_crop.height + gap_tb + b_crop.height

        canvas = Image.new("RGB", (total_w, total_h), (255, 255, 255))
        canvas.paste(t_crop, (t_x, 0))
        canvas.paste(b_crop, (b_x, t_crop.height + gap_tb))
        canvas = trim_rgb(canvas, pad=10, thresh=244)
        cells.append(canvas)

    return cells


def split_grid_image(
    pil_img: Image.Image,
    nrows: int,
    ncols: int,
    has_legend: bool,
    no_top_titles: bool = False,
    overhang_row1: bool = False,
) -> tuple[list[Image.Image], Image.Image | None, list[dict]]:
    img = trim_rgb(pil_img, pad=6, thresh=244)
    arr = np.asarray(img)

    legend_img = None
    if has_legend:
        y_leg = detect_bottom_legend_split(arr)
        grid_arr = arr[:y_leg, :, :]
        legend_img = trim_rgb(Image.fromarray(arr[y_leg:, :, :]), pad=8, thresh=244)
    else:
        grid_arr = arr

    grid_pil = trim_rgb(Image.fromarray(grid_arr), pad=4, thresh=244)
    garr = np.asarray(grid_pil)
    GH, GW = garr.shape[:2]
    gmask = non_white_mask(garr, thresh=242)
    row_ink = gmask.sum(axis=1)

    # 1. Global column cuts
    global_col_ink = gmask.sum(axis=0)
    global_x_cuts = [0]
    for c in range(1, ncols):
        expected_x = int(round(GW * c / ncols))
        cut_x, _ = find_min_ink_cut(global_col_ink, expected_x, half_win=int(GW * 0.065))
        global_x_cuts.append(cut_x)
    global_x_cuts.append(GW)

    # 2. Horizontal row cuts
    if no_top_titles and nrows == 2:
        # Row 1 bottom frame is around 0.43*GH, Row 1 x-label ends around 0.49*GH,
        # and Row 2 top frame is around 0.50-0.55*GH. Detect Row 2 top frame strictly in [0.495*GH, 0.58*GH]!
        row_ink_all = gmask.sum(axis=1)
        strong_r2 = np.where(row_ink_all[int(GH * 0.495) : int(GH * 0.58)] > GW * 0.42)[0]
        assert len(strong_r2) > 0, "Could not detect Row 2 top frame"
        y_row2_top = int(GH * 0.495) + int(strong_r2[0])
        # Cut right above Row 2 top frame (within 10px above y_row2_top, excluding left y-label strip)
        col_interior = np.zeros_like(gmask)
        for c in range(ncols):
            xa, xb = global_x_cuts[c], global_x_cuts[c + 1]
            cw = xb - xa
            col_interior[:, xa + int(cw * 0.14) : xb - int(cw * 0.02)] = True
        interior_row_ink = (gmask & col_interior).sum(axis=1)
        cut_y, _ = find_min_ink_cut(interior_row_ink, y_row2_top - 8, half_win=6, prefer_high=True)
        y_cuts = [0, cut_y, GH]
    else:
        y_cuts = [0]
        for r in range(1, nrows):
            expected_y = int(round(GH * r / nrows))
            cut_y, _ = find_min_ink_cut(row_ink, expected_y, half_win=int(GH * 0.085))
            y_cuts.append(cut_y)
        y_cuts.append(GH)

    subplots: list[Image.Image] = []
    meta: list[dict] = []
    for r in range(nrows):
        ya, yb = y_cuts[r], y_cuts[r + 1]
        if r == 0 and overhang_row1:
            row_cells = split_row1_overhang_titles(garr[ya:yb, :, :], ncols, global_x_cuts)
            for c, cell in enumerate(row_cells):
                if cell.width > 1100:
                    nh = int(round(cell.height * (1100 / cell.width)))
                    cell = cell.resize((1100, nh), Image.Resampling.LANCZOS)
                subplots.append(cell)
                meta.append({"row": r + 1, "col": c + 1, "w": cell.width, "h": cell.height})
            continue

        row_mask = gmask[ya:yb, :]
        row_col_ink = row_mask.sum(axis=0)
        x_cuts = [0]
        for c in range(1, ncols):
            cx, _ = find_min_ink_cut(row_col_ink, global_x_cuts[c], half_win=int(GW * 0.035))
            x_cuts.append(cx)
        x_cuts.append(GW)

        for c in range(ncols):
            xa, xb = x_cuts[c], x_cuts[c + 1]
            cell_arr = garr[ya:yb, xa:xb, :].copy()
            if no_top_titles and r == 0 and c == 1:
                # Clear bottom-left corner where Row 2 Col 2's y-label/top-tick pokes up (Fig 4 #04, Fig C.1 #04)
                ch, cw = cell_arr.shape[:2]
                cell_arr[int(ch * 0.90) :, : int(cw * 0.13), :] = 255
            elif no_top_titles and r == 1 and c == 1:
                # Include top 55px of left y-label/tick strip so "(U*-U_c^*)" and "0.07" never clip
                cw = xb - xa
                extra = min(55, ya)
                if extra > 0:
                    top_strip = np.full((extra, cw, 3), 255, dtype=np.uint8)
                    lw = int(cw * 0.13)
                    top_strip[:, :lw, :] = garr[ya - extra : ya, xa : xa + lw, :]
                    cell_arr = np.vstack([top_strip, cell_arr])
            cell = trim_rgb(Image.fromarray(cell_arr), pad=10, thresh=244)
            if cell.width > 1100:
                nh = int(round(cell.height * (1100 / cell.width)))
                cell = cell.resize((1100, nh), Image.Resampling.LANCZOS)
            subplots.append(cell)
            meta.append({"row": r + 1, "col": c + 1, "w": cell.width, "h": cell.height})

    if legend_img is not None and legend_img.width > 2000:
        nh = int(round(legend_img.height * (2000 / legend_img.width)))
        legend_img = legend_img.resize((2000, nh), Image.Resampling.LANCZOS)

    return subplots, legend_img, meta


def make_contact_sheet(
    title: str,
    subplots: list[Image.Image],
    legend: Image.Image | None,
    ncols: int,
    out_path: pathlib.Path,
) -> None:
    cell_w = 420
    cell_h = 300
    pad = 16
    nrows = (len(subplots) + ncols - 1) // ncols
    leg_h = 85 if legend is not None else 0
    W = ncols * (cell_w + pad) + pad
    H = 44 + nrows * (cell_h + pad) + pad + leg_h
    canvas = Image.new("RGB", (W, H), (242, 244, 248))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 12), f"{title} ({len(subplots)} subplots)", fill=(110, 27, 87))

    for idx, sp_img in enumerate(subplots):
        r, c = divmod(idx, ncols)
        x0 = pad + c * (cell_w + pad)
        y0 = 44 + r * (cell_h + pad)
        scale = min((cell_w - 8) / sp_img.width, (cell_h - 28) / sp_img.height)
        nw, nh = max(1, int(sp_img.width * scale)), max(1, int(sp_img.height * scale))
        thumb = sp_img.resize((nw, nh), Image.Resampling.LANCZOS)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], fill=(255, 255, 255), outline=(180, 35, 24), width=2)
        draw.text((x0 + 6, y0 + 3), f"#{idx+1:02d} ({sp_img.width}x{sp_img.height})", fill=(30, 78, 140))
        px = x0 + (cell_w - nw) // 2
        py = y0 + 22 + ((cell_h - 24) - nh) // 2
        canvas.paste(thumb, (px, py))
        draw.rectangle([px - 1, py - 1, px + nw, py + nh], outline=(0, 150, 100), width=1)

    if legend is not None:
        ly = 44 + nrows * (cell_h + pad) + 6
        scale = min((W - 2 * pad) / legend.width, (leg_h - 14) / legend.height)
        nw, nh = max(1, int(legend.width * scale)), max(1, int(legend.height * scale))
        lthumb = legend.resize((nw, nh), Image.Resampling.LANCZOS)
        lx = (W - nw) // 2
        canvas.paste(lthumb, (lx, ly))
        draw.rectangle([lx - 1, ly - 1, lx + nw, ly + nh], outline=(110, 27, 87), width=2)

    canvas.save(out_path, format="PNG", optimize=True)


def extract_page_images(doc: fitz.Document, pdf_pg: int) -> list[Image.Image]:
    page = doc[pdf_pg - 1]
    entries = []
    for img in page.get_images(full=True):
        xref = img[0]
        rects = page.get_image_rects(xref)
        info = doc.extract_image(xref)
        for r in rects:
            entries.append((r.y0, r.x0, info))
    entries.sort()
    return [Image.open(io.BytesIO(e[2]["image"])).convert("RGB") for e in entries]


def main() -> None:
    doc = fitz.open(WP_PDF)

    # (prefix, pdf_pg, [(nrows, ncols, has_legend, no_top_titles, overhang_row1), ...], title)
    specs = [
        ("fig02", 19, [(2, 2, True, True, False)], "Figure 2 (WP p.17)"),
        ("fig04", 24, [(2, 2, True, True, False)], "Figure 4 (WP p.22)"),
        ("fig06", 26, [(2, 2, False, False, False)], "Figure 6 (WP p.24)"),
        ("fig07", 28, [(5, 4, True, False, True)], "Figure 7 (WP p.26)"),
        ("fig08", 30, [(5, 4, True, False, True)], "Figure 8 (WP p.28)"),
        ("fig09", 31, [(5, 4, True, False, True)], "Figure 9 (WP p.29)"),
        ("fig10", 32, [(4, 4, True, False, False)], "Figure 10 (WP p.30)"),
        ("fig11", 34, [(5, 4, True, False, True)], "Figure 11 (WP p.32)"),
        ("figB1", 43, [(2, 3, False, False, False), (2, 3, True, False, False)], "Figure B.1 (WP p.A-5)"),
        ("figB2", 44, [(2, 3, False, False, False), (2, 3, True, False, False)], "Figure B.2 (WP p.A-6)"),
        ("figC1", 46, [(2, 2, True, True, False)], "Figure C.1 (WP p.A-8)"),
        ("figD1", 47, [(1, 2, True, False, False)], "Figure D.1 (WP p.A-9)"),
        ("figE1", 48, [(4, 4, True, False, False)], "Figure E.1 (WP p.A-10)"),
        ("figE2", 49, [(4, 4, True, False, False)], "Figure E.2 (WP p.A-11)"),
        ("figE3", 50, [(4, 4, True, False, False)], "Figure E.3 (WP p.A-12)"),
    ]

    manifest = {}
    total_subplots = 0
    total_legends = 0

    for prefix, pdf_pg, img_grids, title in specs:
        raw_imgs = extract_page_images(doc, pdf_pg)
        assert len(raw_imgs) == len(img_grids), f"{prefix}: expected {len(img_grids)} images, got {len(raw_imgs)}"

        all_subs: list[Image.Image] = []
        all_meta: list[dict] = []
        final_legend: Image.Image | None = None
        ncols_contact = img_grids[0][1]

        if prefix in ("figB1", "figB2"):
            t0 = trim_rgb(raw_imgs[0], pad=12)
            t1 = trim_rgb(raw_imgs[1], pad=12)
            maxw = max(t0.width, t1.width)
            comb = Image.new("RGB", (maxw, t0.height + t1.height + 16), (255, 255, 255))
            comb.paste(t0, ((maxw - t0.width) // 2, 0))
            comb.paste(t1, ((maxw - t1.width) // 2, t0.height + 16))
            if comb.width > 2000:
                nh = int(round(comb.height * (2000 / comb.width)))
                comb = comb.resize((2000, nh), Image.Resampling.LANCZOS)
            comb.save(FIG_DIR / f"wp_{prefix}.png", format="PNG", optimize=True)

        row_offset = 0
        for raw_img, (nr, nc, has_leg, no_top, ov_r1) in zip(raw_imgs, img_grids):
            subs, leg, meta = split_grid_image(
                raw_img, nr, nc, has_leg, no_top_titles=no_top, overhang_row1=ov_r1
            )
            for m in meta:
                m["row"] += row_offset
            all_subs.extend(subs)
            all_meta.extend(meta)
            if leg is not None:
                final_legend = leg
            row_offset += nr

        saved_files = []
        for idx, (sp_img, m) in enumerate(zip(all_subs, all_meta), 1):
            fname = f"{prefix}_{idx:02d}.png"
            sp_img.save(SUB_DIR / fname, format="PNG", optimize=True)
            m["file"] = f"subplots/{fname}"
            saved_files.append(m)
            total_subplots += 1

        leg_file = None
        if final_legend is not None:
            leg_name = f"{prefix}_legend.png"
            final_legend.save(SUB_DIR / leg_name, format="PNG", optimize=True)
            leg_file = f"subplots/{leg_name}"
            total_legends += 1

        cs_path = CONTACT_DIR / f"contact_{prefix}.png"
        make_contact_sheet(title, all_subs, final_legend, ncols_contact, cs_path)

        manifest[prefix] = {
            "title": title,
            "pdf_page": pdf_pg,
            "count": len(all_subs),
            "legend": leg_file,
            "subplots": saved_files,
            "contact_sheet": str(cs_path),
        }
        print(
            f"[OK] {prefix:6s} | p.{pdf_pg:2d} | {len(all_subs):2d} subplots | "
            f"legend={'yes' if leg_file else 'no ':3s} | contact={cs_path.name}"
        )

    doc.close()
    (CONTACT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=" * 72)
    print(f"TOTAL SLICED: {total_subplots} subplots + {total_legends} legend strips")
    print("=" * 72)


if __name__ == "__main__":
    main()
