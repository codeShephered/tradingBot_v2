# =============================================================================
# modules/rule_parser.py — Rule.txt Parser
# Reads support/resistance levels and returns structured data
# =============================================================================

import re
import config
from modules.logger_module import log


def parse_rules() -> dict:
    """
    Parse Rule.txt and return:
    {
        "NIFTY":     {"support": [24250, 24180, 24100], "resistance": [24390, 24450, 24530]},
        "BANKNIFTY": {"support": [56400, 56250, 56080], "resistance": [56720, 56900, 57060]},
    }
    """
    rules = {}

    try:
        with open(config.RULE_FILE, "r") as f:
            raw = f.read()
    except FileNotFoundError:
        log("error", f"Rule.txt not found at {config.RULE_FILE}",
            "Cannot parse trading rules — system will not enter trades.")
        return rules

    # Split into instrument blocks
    # Detect blocks like "NIFTY SPOT:" or "BANK NIFTY SPOT:"
    blocks = re.split(r'\n(?=[A-Z\s]+SPOT\s*:)', raw.strip())

    for block in blocks:
        if not block.strip():
            continue

        # Determine instrument key
        header = block.split("\n")[0].upper()
        if "BANK NIFTY" in header or "BANKNIFTY" in header:
            key = "BANKNIFTY"
        elif "NIFTY" in header:
            key = "NIFTY"
        else:
            continue

        # Extract support levels
        s_match = re.search(r'support level\s*:\s*([\d\s,\.]+)', block, re.IGNORECASE)
        # Extract resistance levels
        r_match = re.search(r'resistance level\s*:\s*([\d\s,\.]+)', block, re.IGNORECASE)

        def parse_levels(match_obj) -> list[float]:
            if not match_obj:
                return []
            raw_vals = match_obj.group(1)
            vals = [float(v.strip()) for v in raw_vals.split(",") if v.strip()]
            return sorted(vals)

        support    = parse_levels(s_match)
        resistance = parse_levels(r_match)

        # Extract Bias: CALL | PUT | BOTH (default BOTH)
        b_match = re.search(r'bias\s*:\s*(\w+)', block, re.IGNORECASE)
        bias = b_match.group(1).upper() if b_match else "BOTH"
        if bias not in ("CALL", "PUT", "BOTH"):
            bias = "BOTH"

        if support and resistance:
            rules[key] = {"support": support, "resistance": resistance, "bias": bias}
            log("info",
                f"[RuleParser] {key} → Support: {support} | Resistance: {resistance} | Bias: {bias}",
                "Rule.txt parsed successfully.")
        else:
            log("warning",
                f"[RuleParser] {key} block incomplete — support={support} resistance={resistance}",
                "Check formatting of Rule.txt")

    if not rules:
        log("error", "[RuleParser] No valid rules found in Rule.txt",
            "Verify Rule.txt format and content.")

    return rules


def nearest_support(spot: float, levels: list[float]) -> float | None:
    """Return the closest support level at or below the spot price."""
    below = [l for l in levels if l <= spot]
    return max(below) if below else None


def nearest_resistance(spot: float, levels: list[float]) -> float | None:
    """Return the closest resistance level above the spot price."""
    above = [l for l in levels if l > spot]
    return min(above) if above else None


def round_to_strike(spot: float, step: int) -> int:
    """Round spot price to nearest option strike step."""
    return int(round(spot / step) * step)
