from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

# Hard depth limit. Anything deeper is rejected before the parser recurses
# far enough to raise RecursionError. 100 is more than any real API payload
# needs; typical bodies are depth 2-3.
MAX_JSON_DEPTH = 100


class SafeJSONParser(JSONParser):
    """
    JSONParser that enforces a nesting depth limit and converts
    RecursionError into a clean ParseError (→ 400).
    """

    def parse(self, stream, media_type=None, parser_context=None):
        # Cheap pre-scan on the raw bytes: count max nesting before decoding.
        # Avoids the cost of a RecursionError entirely.
        try:
            raw = stream.read()
        except Exception:
            raise ParseError("Unable to read request body.")

        depth = 0
        max_seen = 0
        in_string = False
        escape = False
        for byte in raw:
            if escape:
                escape = False
                continue
            if byte == 0x5C:  # backslash
                escape = True
                continue
            if byte == 0x22:  # quote
                in_string = not in_string
                continue
            if in_string:
                continue
            if byte in (0x7B, 0x5B):  # { or [
                depth += 1
                if depth > max_seen:
                    max_seen = depth
            elif byte in (0x7D, 0x5D):  # } or ]
                if depth > 0:
                    depth -= 1

        if max_seen > MAX_JSON_DEPTH:
            raise ParseError(f"JSON nesting too deep (max {MAX_JSON_DEPTH}).")

        # Depth is safe — let DRF's parser handle the rest (validity, encoding).
        stream.seek(0)
        return super().parse(stream, media_type, parser_context)