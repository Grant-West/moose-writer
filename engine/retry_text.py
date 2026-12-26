"""Trim a MOOSE error message to what a user would paste back."""
import re

def clean(e):
    e = e.split("Stack frames")[0]
    e = re.sub(r"\x1b\[[0-9;]*m", "", e)
    e = re.sub(r"/\S*?/input\.i", "input.i", e)
    lines = [l.rstrip() for l in e.splitlines() if l.strip() and not l.startswith(("---", "[pse-"))]
    return "\n".join(lines)[:1200]
