"""LLM-based final product selection from candidate list."""

import json
from google import genai

from .retriever import format_candidates_for_llm


SYSTEM_PROMPT = """You are an HVAC product matching expert. Given a BOQ (Bill of Quantities) requirement and a list of candidate products from our catalog, select the BEST matching product.

Consider:
1. Type match: The product type must match what's requested (butterfly valve, ball valve, etc.)
2. Size match: Must match the requested size exactly
3. Rating match: PN10, PN16, etc. must match if specified
4. Material match: CI (Cast Iron), DI (Ductile Iron), SS (Stainless Steel), etc.
5. Operation type: lever, gear, motorized — must match if specified
6. Seal/liner type: EPDM, PTFE, slim seal, replaceable liner, etc.
7. Connection type: wafer, flanged, screwed, etc.

When multiple candidates match, prefer:
- Products with the most complete description
- Products with non-zero MRP (indicates active/stocked items)
- Well-known brands for the product category"""

USER_PROMPT_TEMPLATE = """Select the best matching product for this BOQ requirement:

BOQ Description: "{description}"
Required Size: {size}
Required Quantity: {qty}
{extra_context}

Candidate products from our catalog:
{candidates_text}

Return a JSON object with:
- "item_code": the exact item_code of the best match
- "confidence": "high", "medium", or "low"
- "reason": brief explanation of why this was selected

If NO candidate is a reasonable match, return:
- "item_code": null
- "confidence": "none"
- "reason": explanation of why no match was found

Return ONLY valid JSON, no markdown code blocks or other text."""


def match_product(
    client: genai.Client,
    description: str,
    size: str,
    qty: int,
    candidates: list[dict],
    operation_type: str | None = None,
    rating: str | None = None,
) -> dict | None:
    """Use Gemini to select the best product match from candidates.

    Returns the matched product dict with all catalog fields, or None.
    """
    if not candidates:
        return None

    candidates_text = format_candidates_for_llm(candidates)

    extra_parts = []
    if operation_type:
        extra_parts.append(f"Operation type: {operation_type}")
    if rating:
        extra_parts.append(f"Rating: {rating}")
    extra_context = "\n".join(extra_parts) if extra_parts else ""

    prompt = USER_PROMPT_TEMPLATE.format(
        description=description,
        size=size,
        qty=qty,
        extra_context=extra_context,
        candidates_text=candidates_text,
    )

    response = client.models.generate_content(
        model="gemini-2.5-pro",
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
    except json.JSONDecodeError:
        print(f"    Warning: Failed to parse matcher response for {size}")
        return None

    matched_code = result.get("item_code")
    confidence = result.get("confidence", "unknown")

    if not matched_code or confidence == "none":
        print(f"    No match for {size}: {result.get('reason', 'unknown')}")
        return None

    # Find the matched candidate
    for c in candidates:
        if c["item_code"] == matched_code:
            c["_match_confidence"] = confidence
            c["_match_reason"] = result.get("reason", "")
            return c

    # If exact match failed, try partial match on item_code
    for c in candidates:
        if matched_code in c["item_code"] or c["item_code"] in matched_code:
            c["_match_confidence"] = confidence
            c["_match_reason"] = result.get("reason", "")
            return c

    print(f"    Warning: LLM selected '{matched_code}' but not found in candidates")
    return None
