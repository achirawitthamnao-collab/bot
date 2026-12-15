# Shared AI response formatting and parsing helpers.
import json
import re

def _extract_code_blocks(text: str) -> list[tuple[str, str]]:
    """Return list of (lang, code) for every fenced code block in text."""
    return re.findall(r"```([a-zA-Z]*)\n([\s\S]*?)```", text)


def _strip_code_blocks(text: str) -> str:
    """Remove all fenced code blocks, collapse excess blank lines."""
    stripped = re.sub(r"```[a-zA-Z]*\n[\s\S]*?```", "", text)
    stripped = re.sub(r"\n{3,}", "\n\n", stripped).strip()
    return stripped



def _smart_split(text: str, limit: int = 1900) -> list[str]:
    """Split a Discord reply at safe boundaries, never cutting inside a code block."""
    if len(text) <= limit:
        return [text]

    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break

        # Try to find a safe cut point within `limit` characters
        window = text[:limit]

        # Count ``` fences in the window — if odd we're inside a code block
        fence_count = window.count("```")

        if fence_count % 2 == 0:
            # We're outside a code block — cut at the last newline
            cut = window.rfind("\n")
            if cut == -1:
                cut = limit
        else:
            # We're inside a code block — find the closing ``` before the limit
            # and cut right after it so the block stays intact
            closing = window.rfind("```", 3)  # skip the opening fence
            if closing != -1:
                cut = closing + 3  # include the closing ```
                # consume trailing newline if present
                if cut < len(text) and text[cut] == "\n":
                    cut += 1
            else:
                # closing fence not in window — shrink until we find it beyond limit
                closing_beyond = text.find("```", limit)
                if closing_beyond != -1:
                    cut = closing_beyond + 3
                    if cut < len(text) and text[cut] == "\n":
                        cut += 1
                else:
                    cut = limit  # give up, cut hard

        chunks.append(text[:cut])
        text = text[cut:]

    return chunks


def _extract_json_php(raw: str) -> dict:
    """Try multiple strategies to extract a JSON object from the AI response."""
    # 1. strip markdown fences
    cleaned = (
        re.sub(r"```[a-z]*", "", raw, flags=re.IGNORECASE).strip().rstrip("`").strip()
    )
    # 2. try direct parse
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    # 3. find the first {...} block
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    # 4. nothing worked
    raise ValueError("cannot parse JSON from AI response")


def _fence_lang_for(category: str) -> str:
    """Pick a Discord code-fence language based on the topic category."""
    c = category.lower()
    if "css" in c:
        return "css"
    if "javascript" in c or " js" in c:
        return "js"
    if "html" in c and "php" not in c:
        return "html"
    return "php"


