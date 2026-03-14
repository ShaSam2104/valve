"""Decompose BOQ descriptions into structured search parameters using Gemini LLM."""

import json
from google import genai


SYSTEM_PROMPT = """You are an HVAC product catalog expert. Given a procurement description from a BOQ (Bill of Quantities), decompose it into structured search parameters that can be used to query a product database.

The product database has these fields:
- type_family: e.g. "Butterfly Valve", "Ball Valve", "Y Strainer", "NRV", "Control Valve", "Balancing Valve"
- brand: e.g. "Advance", "Kirloskar", "Kitz", "Sant Valves", "Belimo", "Zoloto", "Giacomini"
- rating: e.g. "PN10", "PN16", "PN20", "CLASS150"
- size_mm: numeric size in millimeters
- short_desc / long_desc: product descriptions containing material info, operation type, etc.

Important HVAC context:
- "CI" = Cast Iron, "DI" = Ductile Iron, "SS" = Stainless Steel, "SGI" = Spheroidal Graphite Iron
- "lever operated" vs "gear operated" — often lever for small sizes, gear for large sizes
- "slim seal" / "integrally moulded" = EPDM liner type
- "replaceable liner" = different product variant
- "B/F" = Butterfly, "NRV" = Non-Return Valve
- PN10, PN16, PN20 are pressure ratings
- "wafer type" vs "flanged type" vs "lug type" = connection types
- "motorized" / "modulating actuator" = electrically actuated valves"""

USER_PROMPT_TEMPLATE = """Decompose this BOQ description into structured search parameters for a product catalog query.

Description: "{description}"
{brand_hint_text}
The items needed are at these sizes (in mm): {sizes}

Return a JSON object with:
- "product_groups": array of product groups. Usually one, but can be multiple if the description specifies different products for different size ranges (e.g., "lever up to 150mm, gear for 200mm and above").

Each product group should have:
- "type_keywords": array of keywords to match against type_family (e.g., ["Butterfly Valve", "Butterfly"])
- "description_keywords": array of keywords to search in product descriptions (e.g., ["CI", "wafer", "lever", "EPDM", "slim seal"])
- "rating": normalized rating string (e.g., "PN10") or null
- "brand": specific brand name or null
- "size_condition": one of "all", "lte:150" (sizes ≤ 150mm), "gte:200" (sizes ≥ 200mm), or a specific range
- "operation_type": "lever", "gear", "motorized", or null

Return ONLY valid JSON, no markdown code blocks or other text."""


def parse_query(client: genai.Client, description: str, sizes: list[str], brand_hint: str | None = None) -> list[dict]:
    """Decompose a BOQ description into structured search parameter groups."""
    brand_hint_text = f"Brand hint from BOQ: {brand_hint}" if brand_hint else "No specific brand mentioned in BOQ."
    clean_sizes = [s for s in sizes if s and s != "NA"]
    sizes_text = ", ".join(clean_sizes) if clean_sizes else "various"

    prompt = USER_PROMPT_TEMPLATE.format(
        description=description,
        brand_hint_text=brand_hint_text,
        sizes=sizes_text,
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=genai.types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.1,
        ),
    )

    text = response.text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text[3:]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    try:
        result = json.loads(text)
        return result.get("product_groups", [result])
    except json.JSONDecodeError as e:
        print(f"  Warning: Failed to parse query decomposition: {e}")
        print(f"  Response: {text[:200]}...")
        return []
