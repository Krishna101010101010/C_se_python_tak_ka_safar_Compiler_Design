"""Lightweight C preprocessor: comments, #include, #define, and #ifdef/#ifndef."""

from __future__ import annotations

import re


def _strip_comments(source: str) -> str:
    """Remove // and /* ... */ comments while preserving string/char literals and line numbers."""
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        # String or char literal
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = source[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    i += 1
                    out.append(source[i])
                elif c == quote:
                    i += 1
                    break
                i += 1
            continue
        # Single-line comment
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            continue
        # Multi-line comment
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            i += 2
            while i + 1 < n and not (source[i] == "*" and source[i + 1] == "/"):
                if source[i] == "\n":
                    out.append("\n")
                i += 1
            i += 2  # skip */
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _expand_macros(line: str, macros: dict[str, str]) -> str:
    """Expand object-like macros outside string and char literals."""
    if not macros:
        return line
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch in ('"', "'"):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = line[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    i += 1
                    out.append(line[i])
                elif c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (line[j].isalnum() or line[j] == "_"):
                j += 1
            ident = line[i:j]
            out.append(macros.get(ident, ident))
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def preprocess(source: str) -> str:
    """Preprocess C source code, handling comments, #include, #define, and #ifdef."""
    # Join line continuations
    source = source.replace("\\\r\n", "").replace("\\\n", "")
    stripped = _strip_comments(source)

    macros: dict[str, str] = {}
    cond_stack: list[bool] = []
    result_lines: list[str] = []

    for raw_line in stripped.splitlines():
        s = raw_line.strip()
        if s.startswith("#"):
            directive = s[1:].strip()
            if directive.startswith("ifdef "):
                name = directive[6:].strip()
                parent_active = all(cond_stack)
                cond_stack.append(parent_active and (name in macros))
            elif directive.startswith("ifndef "):
                name = directive[7:].strip()
                parent_active = all(cond_stack)
                cond_stack.append(parent_active and (name not in macros))
            elif directive == "else":
                if cond_stack:
                    parent_active = all(cond_stack[:-1])
                    cond_stack[-1] = parent_active and (not cond_stack[-1])
            elif directive == "endif":
                if cond_stack:
                    cond_stack.pop()
            elif all(cond_stack):
                if directive.startswith("define "):
                    rest = directive[7:].strip()
                    m = re.match(r"^([A-Za-z_]\w*)(?:\s+(.*))?$", rest)
                    if m:
                        name, val = m.group(1), (m.group(2) or "1").strip()
                        # Recursively expand already-defined macros in value
                        macros[name] = _expand_macros(val, macros)
                elif directive.startswith("undef "):
                    name = directive[6:].strip()
                    macros.pop(name, None)
            # Preserve line numbers by emitting blank line for directives
            result_lines.append("")
            continue

        if all(cond_stack):
            result_lines.append(_expand_macros(raw_line, macros))
        else:
            result_lines.append("")

    return "\n".join(result_lines)
