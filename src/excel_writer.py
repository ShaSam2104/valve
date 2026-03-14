"""Generate output quotation Excel files matching the Main sheet format exactly."""

import copy
import shutil
from datetime import date
from pathlib import Path

import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill

TEMPLATE_PATH = (
    Path(__file__).parent.parent
    / "HVAC QUOTATION (2025-26)V (01-08-25) (2).xlsx"
)

# ── style helpers ──────────────────────────────────────────────────────────────

def _side(style: str | None) -> Side:
    return Side(style=style) if style else Side()


def _border(left=None, right=None, top=None, bottom=None) -> Border:
    return Border(left=_side(left), right=_side(right),
                  top=_side(top), bottom=_side(bottom))


def _save_row_styles(ws, row_num: int) -> dict[int, dict]:
    """Return a mapping col→style-dict for every column in a row."""
    saved = {}
    for cell in ws[row_num]:
        if cell.column > 12:
            break
        b = cell.border
        saved[cell.column] = {
            "font":         copy.copy(cell.font),
            "fill":         copy.copy(cell.fill),
            "alignment":    copy.copy(cell.alignment),
            "number_format": cell.number_format,
            "border_left":   b.left.style  if b.left   else None,
            "border_right":  b.right.style if b.right  else None,
            "border_top":    b.top.style   if b.top    else None,
            "border_bottom": b.bottom.style if b.bottom else None,
        }
    return saved


def _apply_style(cell, style: dict) -> None:
    cell.font         = copy.copy(style["font"])
    cell.fill         = copy.copy(style["fill"])
    cell.alignment    = copy.copy(style["alignment"])
    cell.number_format = style["number_format"]
    cell.border = _border(
        style["border_left"], style["border_right"],
        style["border_top"],  style["border_bottom"],
    )


# ── main entry point ───────────────────────────────────────────────────────────

def write_quotation(
    matched_rows: list[dict],
    output_path: str,
    project_name: str = "",
) -> str:
    """Generate a quotation xlsx that looks exactly like the Main sheet template.

    matched_rows: list of dicts with keys:
        brand, type_family, item_code, size_raw, rating_normalized/rating_raw,
        short_desc, mrp, qty, boq_description
    """
    # ── 1. Copy template → output (header rows 1-15 preserved exactly) ─────────
    shutil.copy(TEMPLATE_PATH, output_path)

    tmpl_wb = openpyxl.load_workbook(TEMPLATE_PATH)
    tmpl_ws = tmpl_wb["Main"]

    # Save the template data-row style (row 16) before we delete it from copy
    data_row_style = _save_row_styles(tmpl_ws, 16)

    # Build footer row styles + values (rows 334-339 in template)
    footer_rows = []
    footer_merges = []
    for r in range(334, 340):
        row_cells = []
        for col in range(1, 13):
            cell = tmpl_ws.cell(row=r, column=col)
            b = cell.border
            row_cells.append({
                "col": col,
                "value": cell.value,
                "font":  copy.copy(cell.font),
                "fill":  copy.copy(cell.fill),
                "alignment": copy.copy(cell.alignment),
                "number_format": cell.number_format,
                "border_left":   b.left.style  if b.left   else None,
                "border_right":  b.right.style if b.right  else None,
                "border_top":    b.top.style   if b.top    else None,
                "border_bottom": b.bottom.style if b.bottom else None,
            })
        footer_rows.append(row_cells)

    for mc in tmpl_ws.merged_cells.ranges:
        if 334 <= mc.min_row <= 339 and mc.max_col <= 12:
            footer_merges.append((mc.min_row - 334, mc.min_col,
                                   mc.max_row - 334, mc.max_col))
    tmpl_wb.close()

    # ── 2. Open the copied file and gut rows 16+ ────────────────────────────────
    wb = openpyxl.load_workbook(output_path)
    ws = wb["Main"]

    # Delete every row from 16 to the end
    last = ws.max_row
    if last >= 16:
        ws.delete_rows(16, last - 15)

    # ── 3. Update header metadata ────────────────────────────────────────────────
    today = date.today().strftime("%d-%m-%Y")
    ws["G2"] = today          # G2:J2 merged — "Date:" value (row 2)
    if project_name:
        ws["C4"] = project_name   # value cell for "Project Name :" label

    # ── 4. Prepare style variants ────────────────────────────────────────────────
    # Group-header row style: matches column-header row (D8D8D8 gray, Arial bold)
    group_fill   = PatternFill(start_color="D8D8D8", end_color="D8D8D8", fill_type="solid")
    group_font   = Font(name="Arial", size=11, bold=True, italic=True)
    group_align  = Alignment(horizontal="left", vertical="top", wrap_text=True)
    group_border = _border("thick", "thick", "thin", "thin")

    # "NOT FOUND" / "NO MATCH" row fill
    missing_fill = PatternFill(start_color="FFE0E0", end_color="FFE0E0", fill_type="solid")

    # ── 5. Write data rows ───────────────────────────────────────────────────────
    current_boq_desc = None
    row_num = 16
    sr = 0

    for item in matched_rows:
        boq_desc = item.get("boq_description", "")

        # Group description separator
        if boq_desc and boq_desc != current_boq_desc:
            current_boq_desc = boq_desc
            ws.merge_cells(f"A{row_num}:L{row_num}")
            cell = ws.cell(row=row_num, column=1, value=boq_desc)
            cell.font      = group_font
            cell.fill      = group_fill
            cell.alignment = group_align
            cell.border    = group_border
            ws.row_dimensions[row_num].height = None  # auto
            row_num += 1

        sr += 1
        is_missing = item.get("item_code", "") in ("NOT FOUND", "NO MATCH")

        # Parse MRP to numeric
        mrp_val = item.get("mrp", "")
        try:
            mrp_numeric = float(str(mrp_val).replace(",", "").strip())
        except (ValueError, TypeError):
            mrp_numeric = None

        qty = item.get("qty", 0)  # "RO" or int, passed through as-is

        # ── write each column ──
        col_values = {
            1:  sr,                                                        # A Sr. No.
            2:  item.get("brand", ""),                                     # B Brand
            3:  item.get("type_family", ""),                               # C Type
            4:  item.get("item_code", ""),                                 # D Item Code
            5:  item.get("size_raw", ""),                                  # E Size
            6:  item.get("rating_normalized") or item.get("rating_raw", ""),  # F Rating
            7:  item.get("short_desc", ""),                                # G Descp.
            8:  mrp_numeric,                                               # H Rate
            9:  None,                                                      # I Disc.% (blank)
            10: None,                                                      # J Disc. Rate (formula)
            11: qty,                                                       # K Qty
            12: None,                                                      # L Amt. (formula)
        }

        for col in range(1, 13):
            c = ws.cell(row=row_num, column=col)
            _apply_style(c, data_row_style[col])

            if is_missing:
                c.fill = missing_fill

            val = col_values[col]

            # Formula columns
            if col == 10:
                i_ref = f"I{row_num}"
                h_ref = f"H{row_num}"
                c.value = f"=ROUND({h_ref}*(100-({i_ref}*100))%,0)"
            elif col == 12:
                j_ref = f"J{row_num}"
                k_ref = f"K{row_num}"
                c.value = f"={k_ref}*{j_ref}"
            else:
                c.value = val

        row_num += 1

    # ── 6. Total row ─────────────────────────────────────────────────────────────
    row_num += 1  # blank gap
    total_row = row_num

    ws.merge_cells(f"A{total_row}:K{total_row}")
    total_label = ws.cell(row=total_row, column=1, value="TOTAL")
    total_label.font      = Font(name="Arial", size=12, bold=True)
    total_label.fill      = group_fill
    total_label.alignment = Alignment(horizontal="right", vertical="top")
    total_label.border    = _border("thick", None, "thin", "thin")

    first_data = 16
    last_data  = total_row - 2
    total_cell = ws.cell(row=total_row, column=12,
                         value=f"=SUM(L{first_data}:L{last_data})")
    total_cell.font         = Font(name="Arial", size=12, bold=True)
    total_cell.fill         = group_fill
    total_cell.alignment    = Alignment(horizontal="right", vertical="top")
    total_cell.border       = _border(None, "thick", "thin", "thin")
    total_cell.number_format = "#,##0.00"

    row_num += 2

    # ── 7. Footer rows (company info from template) ───────────────────────────────
    for r_idx, row_cells in enumerate(footer_rows):
        for cell_data in row_cells:
            c = ws.cell(row=row_num + r_idx, column=cell_data["col"])
            c.value          = cell_data["value"]
            c.font           = copy.copy(cell_data["font"])
            c.fill           = copy.copy(cell_data["fill"])
            c.alignment      = copy.copy(cell_data["alignment"])
            c.number_format  = cell_data["number_format"]
            c.border = _border(
                cell_data["border_left"],  cell_data["border_right"],
                cell_data["border_top"],   cell_data["border_bottom"],
            )

    # Footer merges
    for rel_row, min_col, rel_row_end, max_col in footer_merges:
        abs_start = row_num + rel_row
        abs_end   = row_num + rel_row_end
        if max_col <= 12:
            ws.merge_cells(
                start_row=abs_start, start_column=min_col,
                end_row=abs_end,     end_column=max_col,
            )

    # ── 8. Save ──────────────────────────────────────────────────────────────────
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    print(f"  Output saved: {output_path}")
    return output_path
