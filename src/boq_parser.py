"""Parse BOQ Excel files into structured line items using Gemini LLM."""

import json
import openpyxl
from google import genai


SYSTEM_PROMPT = """You are an HVAC procurement expert. You are given rows from a Bill of Quantities (BOQ) Excel spreadsheet. Your job is to extract structured line items for valves, strainers, bellows, gauges, and other HVAC piping accessories.

BOQ formats vary. Common patterns:
- A parent row has the full description (valve type, material, rating, operation, size thresholds)
- Child rows list individual sizes and quantities
- Sometimes description and size are in the same cell
- "RO" in quantity means "Rate Only" — the client still wants a rate quoted for these items

For each group of related rows, extract:
1. The full product description from the parent row
2. Each size and quantity from child rows

Important:
- Preserve the EXACT original description text — do not summarize or modify it
- Parse sizes to a consistent format like "250 mm", "50 mm", "3/4 inch" etc.
- For numeric quantities, use the number. For "RO" quantities, use the string "RO"
- Skip items where qty is completely empty/blank
- If a size is embedded in the parent description (e.g. "ball valve 25mm dia") but there are no child rows with sizes, create a single item with that size
- If no size is mentioned at all, use the string "NA" for size
- If a brand/make is specified in the BOQ, include it
- Group related items together under their parent description"""

USER_PROMPT_TEMPLATE = """Extract structured line items from this BOQ data. The data comes from sheet "{sheet_name}".

Here are the rows (format: [column_letter: value]):
{rows_text}

Return a JSON array of line items. Each item should have:
- "description": the full product description from the parent/header row
- "brand_hint": brand name if specified in the BOQ, otherwise null
- "items": array of {{"size": "...", "qty": number_or_"RO"}}

Include ALL items — both numeric quantities and "RO" (Rate Only). Only skip items with completely blank/empty quantities.

Return ONLY valid JSON, no markdown code blocks or other text."""


def read_boq_excel(filepath: str) -> list[dict]:
    """Read a BOQ Excel file and return raw row data per sheet."""
    wb = openpyxl.load_workbook(filepath, data_only=True)
    sheets_data = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = []
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=False):
            row_data = {}
            for cell in row:
                if cell.value is not None:
                    row_data[cell.column_letter] = cell.value
            if row_data:
                rows.append(row_data)

        if rows:
            sheets_data.append({
                "sheet_name": sheet_name,
                "rows": rows,
            })

    return sheets_data


def format_rows_for_llm(rows: list[dict], max_rows: int = 200) -> str:
    """Format row data as text for the LLM prompt."""
    lines = []
    for row in rows[:max_rows]:
        parts = [f"{k}: {v}" for k, v in row.items()]
        lines.append("[" + ", ".join(parts) + "]")
    return "\n".join(lines)


def parse_boq_with_llm(client: genai.Client, sheets_data: list[dict]) -> list[dict]:
    """Use Gemini to extract structured line items from BOQ sheets."""
    all_items = []

    for sheet in sheets_data:
        sheet_name = sheet["sheet_name"]
        rows = sheet["rows"]

        # Skip sheets that are clearly not BOQ data
        if len(rows) < 3:
            continue

        # Check if sheet has valve/piping related content
        sheet_text = " ".join(
            str(v) for row in rows[:20] for v in row.values()
        ).lower()
        has_relevant = any(
            kw in sheet_text
            for kw in ["valve", "strainer", "bellow", "gauge", "nrv", "non-return",
                        "butterfly", "ball", "check", "control", "balancing",
                        "supplying", "installing", "commissioning"]
        )
        if not has_relevant:
            continue

        rows_text = format_rows_for_llm(rows)

        prompt = USER_PROMPT_TEMPLATE.format(
            sheet_name=sheet_name,
            rows_text=rows_text,
        )

        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
            config=genai.types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,
            ),
        )

        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text.rsplit("```", 1)[0]
        text = text.strip()

        try:
            items = json.loads(text)
            if isinstance(items, list):
                for item in items:
                    item["source_sheet"] = sheet_name
                all_items.extend(items)
            else:
                print(f"  Warning: LLM returned non-list for sheet '{sheet_name}'")
        except json.JSONDecodeError as e:
            print(f"  Warning: Failed to parse LLM response for sheet '{sheet_name}': {e}")
            print(f"  Response: {text[:200]}...")

    return all_items


def parse_boq(client: genai.Client, filepath: str) -> list[dict]:
    """Main entry point: parse a BOQ Excel file into structured line items."""
    print(f"Parsing BOQ: {filepath}")
    sheets_data = read_boq_excel(filepath)
    print(f"  Found {len(sheets_data)} sheets")

    items = parse_boq_with_llm(client, sheets_data)
    total_sizes = sum(len(item.get("items", [])) for item in items)
    print(f"  Extracted {len(items)} line items with {total_sizes} size/qty pairs")

    return items
